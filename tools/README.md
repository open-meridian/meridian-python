# tools

`ci_mirror_check.py` is the canonical copy from `meridian-design/tools/`. It is
duplicated rather than shared because a gate that depends on a sibling checkout
cannot run on a fresh clone. Drift between copies is a bug; the canonical
version wins.

`check_contract.py` is this repository's own: it holds the files the SDK takes
from meridian-schema, vendored and generated, to the schema at `SCHEMA_REV`, and
`SCHEMA_VERSION` to the bundle's contract number (`make check-contract`).

`contract_coverage.py` is this repository's own: it writes `contract-coverage.json`
at the root from the SDK's source (the subjects its adapters run, the helpers it
carries and `NOT_HELD`'s reasons), which a coverage gate reads in place of that
source, and holds the committed file to a fresh generation
(`make check-contract-coverage`).

`code_structure.py`, `check_layers.py` and `check_one_clock.py` are the
code-structure rules' checks (CONTRIBUTING.md, "Code structure"), each with a
self-test that plants a violation; `make check-structure` runs them all.
