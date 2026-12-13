# R01 Reference-Model Test Run

Date: 2026-12-14  
Scope: deterministic R01 contract reference model only  
Production integration: NOT TESTED

## Command

```bash
python -m unittest discover -s tests -p "test_r01_identity_contract.py" -v
```

## Environment

- Python: 3.13.5
- Platform: Linux x86_64, kernel 6.18.0-64-generic
- Dependencies: Python standard library only
- Network/model/embedding: not used
- Test repetitions: 3

## Results

Each of the 3 consecutive runs exited with code 0 and reported:

```text
Ran 10 tests
OK
```

Covered cases:
- Field-state table: unknown subject vs unknown/known; missing qualifier vs explicit null; temporal unknown vs not-applicable; owner-scope hard rejection; partially overlapping time intervals.
- Seed T03: two distinct Trace IDs consolidate to one Memory and one Version in the deterministic reference ledger.
- Seed T06: canonical-equivalent Unicode claim values and object-key order do not create a second Memory.
- Seed T08: unknown subject remains unresolved and does not create a Memory.
- Seed T12: revision keeps memory_id, creates a new version_id, and leaves old version content unchanged.
- Seed T15: owner_scope and memory_type differences do not merge.

## Limitations

This is a reference-model conformance run, not a test of AME production code. The repository currently has no production identity implementation or SQLite schema. The reference ledger is in-memory and single-process; it does not prove transaction atomicity, persistence, concurrent uniqueness, migration stability, or crash recovery. Those require R10/R12 implementation and integration tests.

The execution environment emitted an unrelated spreadsheet-runtime warmup warning before unittest output; the unittest process still exited 0 on all three runs.
