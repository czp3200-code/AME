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
- Platform: Linux x86_64, kernel 6.18.64, glibc 2.41
- Dependencies: Python standard library only
- Network/model/embedding: not used
- Test repetitions: 3
- All three runs exited with code 0; each reported `Ran 11 tests` and `OK`.

## Exact tested source blobs

- Reference model `tests/reference/r01_identity_reference.py`: `30672b8723a2e1000d6df759cd0044eff47ed6af`
- Test suite `tests/test_r01_identity_contract.py`: `165f903341a576715b06a9edaa4af5436f665327`

These Git blob SHA-1 values identify the exact source contents tested.

## Covered cases

- Field-state table: unknown subject vs unknown/known; missing qualifier vs explicit null; temporal unknown vs not-applicable; owner-scope hard rejection; partially overlapping time intervals; invalid, reversed, missing-start and non-UTC interval rejection.
- Seed T03: two distinct Trace IDs consolidate to one Memory and one Version in the deterministic reference ledger.
- Seed T06: canonical-equivalent Unicode claim values and object-key order do not create a second Memory.
- Seed T08: unknown subject remains unresolved and does not create a Memory.
- Seed T12: revision keeps memory_id, creates a new version_id, and the immutable Version snapshot cannot be changed through a returned content copy.
- Seed T15: owner_scope and memory_type differences do not merge.

## Limitations

This is a reference-model conformance run, not a test of AME production code. The repository currently has no production identity implementation or SQLite schema. The reference ledger is in-memory and single-process; it does not prove transaction atomicity, persistence, concurrent uniqueness, migration stability, or crash recovery. Those require R10/R12 implementation and integration tests.

The R01 closure checklist YAML was also parsed with PyYAML 6.0.3 using `safe_load`: 12 task entries loaded; R01 remained `OPEN` and `implementation_verified` remained `false`.

The execution environment emitted an unrelated spreadsheet-runtime warmup warning before unittest output; the unittest process still exited 0 on all three runs.
