"""R01 contract reference model; NOT AME production implementation."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
import json
import unicodedata
from datetime import datetime, timezone


class Match(Enum):
    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"
    UNRESOLVED = "UNRESOLVED"


def _canonical(value: Any) -> str:
    def norm(v):
        if isinstance(v, str):
            return unicodedata.normalize("NFC", v)
        if isinstance(v, list):
            return [norm(x) for x in v]
        if isinstance(v, dict):
            return {unicodedata.normalize("NFC", k): norm(val)
                    for k, val in v.items()}
        return v
    return json.dumps(norm(value), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def compare_known(a, b):
    if a is None or b is None:
        return Match.UNRESOLVED
    return Match.MATCH if _canonical(a) == _canonical(b) else Match.NO_MATCH


def compare_subject(a, b):
    # Unknown is not an entity value; even unknown/unknown is unresolved.
    if a is None or b is None or a == {"state": "unknown"} or b == {"state": "unknown"}:
        return Match.UNRESOLVED
    return compare_known(a, b)


def compare_qualifier(a, b):
    # Missing is represented by absence (sentinel below), explicit null by None.
    MISSING = _MISSING
    if a is MISSING or b is MISSING:
        return Match.UNRESOLVED
    if isinstance(a, dict) and a.get("state") == "unknown":
        return Match.UNRESOLVED
    if isinstance(b, dict) and b.get("state") == "unknown":
        return Match.UNRESOLVED
    return Match.MATCH if _canonical(a) == _canonical(b) else Match.NO_MATCH


_MISSING = object()


def compare_temporal(a, b, predicate_temporal_mode=None):
    # states: {"state":"unknown"}, {"state":"not_applicable"},
    # {"state":"interval","start":...,"end":...}
    if not isinstance(a, dict) or not isinstance(b, dict):
        return Match.UNRESOLVED
    sa, sb = a.get("state"), b.get("state")
    if sa == "unknown" or sb == "unknown":
        return Match.UNRESOLVED
    if sa == "not_applicable" or sb == "not_applicable":
        if sa == sb == "not_applicable":
            return (Match.MATCH if predicate_temporal_mode == "not_applicable"
                    else Match.UNRESOLVED)
        return Match.NO_MATCH if {sa, sb} == {"not_applicable", "interval"} else Match.UNRESOLVED
    if sa != "interval" or sb != "interval":
        return Match.UNRESOLVED

    def parse_utc(value):
        if not isinstance(value, str) or not value.endswith("Z"):
            return None
        try:
            parsed = datetime.fromisoformat(value[:-1] + "+00:00")
        except ValueError:
            return None
        if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
            return None
        return parsed.astimezone(timezone.utc)

    a_start, b_start = parse_utc(a.get("start")), parse_utc(b.get("start"))
    a_end = None if a.get("end") is None else parse_utc(a.get("end"))
    b_end = None if b.get("end") is None else parse_utc(b.get("end"))
    if a_start is None or b_start is None:
        return Match.UNRESOLVED
    if (a.get("end") is not None and a_end is None) or (b.get("end") is not None and b_end is None):
        return Match.UNRESOLVED
    if (a_end is not None and a_end <= a_start) or (b_end is not None and b_end <= b_start):
        return Match.UNRESOLVED
    if a_start == b_start and a_end == b_end:
        return Match.MATCH
    # Half-open intervals [start, end); None end means +infinity.
    if a_end is not None and b_start >= a_end:
        return Match.NO_MATCH
    if b_end is not None and a_start >= b_end:
        return Match.NO_MATCH
    return Match.UNRESOLVED


def compare_identity(left, right, qualifier_keys):
    # Hard tenant/owner isolation is checked first.
    owner = compare_known(left.get("owner_scope"), right.get("owner_scope"))
    if owner is not Match.MATCH:
        return owner
    for key in ("memory_type", "predicate"):
        result = compare_known(left.get(key), right.get(key))
        if result is not Match.MATCH:
            return result
    subject = compare_subject(left.get("subject_ref"), right.get("subject_ref"))
    if subject is not Match.MATCH:
        return subject
    for key in qualifier_keys:
        result = compare_qualifier(left.get("qualifiers", {}).get(key, _MISSING),
                                  right.get("qualifiers", {}).get(key, _MISSING))
        if result is not Match.MATCH:
            return result
    temporal = compare_temporal(left.get("temporal_scope"), right.get("temporal_scope"),
                                left.get("predicate_temporal_mode"))
    if temporal is not Match.MATCH:
        return temporal
    if left.get("predicate_temporal_mode") != right.get("predicate_temporal_mode"):
        return Match.UNRESOLVED
    return Match.MATCH


@dataclass(frozen=True)
class Version:
    version_id: str
    canonical_content: str

    @property
    def content(self):
        # Return a fresh value; callers cannot mutate the stored version.
        return json.loads(self.canonical_content)


@dataclass
class Memory:
    memory_id: str
    identity: dict
    versions: list = field(default_factory=list)
    trace_ids: set = field(default_factory=set)


class ReferenceLedger:
    """Tiny deterministic oracle for contract examples; no persistence/concurrency."""
    def __init__(self, qualifier_keys=()):
        self.qualifier_keys = tuple(qualifier_keys)
        self.memories = []
        self.pending = []

    def consolidate(self, trace_id, identity, claim):
        # A candidate must be complete enough to identify before it can create
        # a formal Memory. Self-comparison detects unknown/missing dimensions.
        if compare_identity(identity, identity, self.qualifier_keys) is Match.UNRESOLVED:
            self.pending.append((trace_id, "IDENTITY_UNRESOLVED"))
            return "IDENTITY_UNRESOLVED", None
        matches = []
        unresolved = False
        for memory in self.memories:
            result = compare_identity(memory.identity, identity, self.qualifier_keys)
            if result is Match.MATCH:
                matches.append(memory)
            elif result is Match.UNRESOLVED:
                unresolved = True
        if len(matches) > 1:
            self.pending.append((trace_id, "IDENTITY_UNRESOLVED"))
            return "IDENTITY_UNRESOLVED", None
        if matches:
            memory = matches[0]
            if memory.versions[-1].canonical_content == _canonical(claim):
                memory.trace_ids.add(trace_id)
                return "DUPLICATE", memory
            return "REVISION_REQUIRES_AUTHORIZATION", memory
        if unresolved:
            self.pending.append((trace_id, "IDENTITY_UNRESOLVED"))
            return "IDENTITY_UNRESOLVED", None
        memory = Memory(f"memory-{len(self.memories)+1}", identity)
        memory.versions.append(Version(f"version-{len(memory.versions)+1}", _canonical(claim)))
        memory.trace_ids.add(trace_id)
        self.memories.append(memory)
        return "CREATED", memory

    def revise(self, memory, new_content):
        # Append a new immutable value; never mutate the old Version.
        version = Version(f"version-{len(memory.versions)+1}", _canonical(new_content))
        memory.versions.append(version)
        return version
