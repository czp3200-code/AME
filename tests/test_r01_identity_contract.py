import unittest
from reference.r01_identity_reference import (
    Match, ReferenceLedger, compare_identity, compare_qualifier,
    compare_subject, compare_temporal, _MISSING
)


def identity(**overrides):
    value = {
        "owner_scope": "local-owner-1",
        "memory_type": "Fact",
        "subject_ref": "entity:alice",
        "predicate": "works_at",
        "qualifiers": {"location": "LA"},
        "temporal_scope": {"state": "interval", "start": "2026-01-01T00:00:00Z", "end": None},
        "predicate_temporal_mode": "interval",
    }
    value.update(overrides)
    return value


class FieldStateDecisionTests(unittest.TestCase):
    def test_unknown_subject_never_matches_even_unknown_unknown(self):
        unknown = {"state": "unknown"}
        self.assertIs(compare_subject(unknown, unknown), Match.UNRESOLVED)
        self.assertIs(compare_subject(unknown, "entity:alice"), Match.UNRESOLVED)

    def test_missing_qualifier_is_not_explicit_null(self):
        self.assertIs(compare_qualifier(_MISSING, _MISSING), Match.UNRESOLVED)
        self.assertIs(compare_qualifier(_MISSING, None), Match.UNRESOLVED)
        self.assertIs(compare_qualifier(None, None), Match.MATCH)

    def test_unknown_temporal_is_not_not_applicable(self):
        unknown = {"state": "unknown"}
        na = {"state": "not_applicable"}
        self.assertIs(compare_temporal(unknown, unknown), Match.UNRESOLVED)
        self.assertIs(compare_temporal(unknown, na), Match.UNRESOLVED)
        self.assertIs(compare_temporal(na, na, "interval"), Match.UNRESOLVED)
        self.assertIs(compare_temporal(na, na, "not_applicable"), Match.MATCH)

    def test_owner_scope_mismatch_is_hard_no_match(self):
        left = identity()
        right = identity(owner_scope="local-owner-2",
                         subject_ref={"state": "unknown"})
        self.assertIs(compare_identity(left, right, ("location",)), Match.NO_MATCH)

    def test_partial_overlapping_time_ranges_are_unresolved(self):
        a = {"state": "interval", "start": "2026-01-01T00:00:00Z", "end": "2026-06-01T00:00:00Z"}
        b = {"state": "interval", "start": "2026-05-01T00:00:00Z", "end": "2026-12-01T00:00:00Z"}
        self.assertIs(compare_temporal(a, b), Match.UNRESOLVED)

    def test_invalid_or_non_utc_temporal_interval_is_unresolved(self):
        missing_start = {"state": "interval", "end": None}
        reversed_interval = {"state": "interval", "start": "2026-06-01T00:00:00Z",
                             "end": "2026-01-01T00:00:00Z"}
        offset_not_utc = {"state": "interval", "start": "2026-01-01T00:00:00+08:00",
                          "end": None}
        self.assertIs(compare_temporal(missing_start, missing_start), Match.UNRESOLVED)
        self.assertIs(compare_temporal(reversed_interval, reversed_interval), Match.UNRESOLVED)
        self.assertIs(compare_temporal(offset_not_utc, offset_not_utc), Match.UNRESOLVED)


class HighRiskSeedTests(unittest.TestCase):
    def test_t03_different_traces_same_claim_reuse_one_memory_version(self):
        ledger = ReferenceLedger(("location",))
        status1, memory1 = ledger.consolidate("trace-1", identity(), {"employer": "Acme"})
        status2, memory2 = ledger.consolidate("trace-2", identity(), {"employer": "Acme"})
        self.assertEqual(status1, "CREATED")
        self.assertEqual(status2, "DUPLICATE")
        self.assertIs(memory1, memory2)
        self.assertEqual(memory1.trace_ids, {"trace-1", "trace-2"})
        self.assertEqual(len(memory1.versions), 1)

    def test_t06_canonical_claim_not_raw_wording_determines_duplicate(self):
        ledger = ReferenceLedger(("location",))
        # The extractor supplies the same structured claim; key order and
        # Unicode canonical-equivalent strings must not create a new identity.
        first_claim = {"predicate": "works_at", "value": "Café"}
        second_claim = {"value": "Café", "predicate": "works_at"}
        _, first = ledger.consolidate("trace-1", identity(), first_claim)
        status, second = ledger.consolidate("trace-2", identity(), second_claim)
        self.assertEqual(status, "DUPLICATE")
        self.assertIs(first, second)

    def test_t08_unknown_subject_stays_pending_and_creates_no_memory(self):
        ledger = ReferenceLedger(("location",))
        unknown = {"state": "unknown"}
        status, memory = ledger.consolidate("trace-1", identity(subject_ref=unknown), {"employer": "Acme"})
        self.assertEqual(status, "IDENTITY_UNRESOLVED")
        self.assertIsNone(memory)
        self.assertEqual(len(ledger.memories), 0)
        self.assertEqual(ledger.pending[0][1], "IDENTITY_UNRESOLVED")

    def test_t12_revision_keeps_memory_id_and_old_version_immutable(self):
        ledger = ReferenceLedger(("location",))
        _, memory = ledger.consolidate("trace-1", identity(), {"employer": "Acme"})
        old = memory.versions[0]
        old_snapshot = old.content
        new = ledger.revise(memory, {"employer": "Contoso"})
        exposed_copy = old.content
        exposed_copy["employer"] = "tampered"
        self.assertEqual(memory.memory_id, "memory-1")
        self.assertNotEqual(old.version_id, new.version_id)
        self.assertEqual(old.content, old_snapshot)
        self.assertEqual(len(memory.versions), 2)

    def test_t15_owner_or_type_mismatch_never_merges(self):
        ledger = ReferenceLedger(("location",))
        _, first = ledger.consolidate("trace-1", identity(), {"employer": "Acme"})
        status, second = ledger.consolidate("trace-2", identity(owner_scope="other-owner"), {"employer": "Acme"})
        self.assertEqual(status, "CREATED")
        self.assertIsNot(first, second)
        status, third = ledger.consolidate("trace-3", identity(memory_type="Preference"), {"employer": "Acme"})
        self.assertEqual(status, "CREATED")
        self.assertEqual(len(ledger.memories), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
