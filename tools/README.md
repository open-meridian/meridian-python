# tools

`ci_mirror_check.py` is the canonical copy from `meridian-design/tools/`. It is
duplicated rather than shared because a gate that depends on a sibling checkout
cannot run on a fresh clone. Drift between copies is a bug; the canonical
version wins.

`check_contract.py` is this repository's own: it holds the files the SDK takes
from meridian-schema, vendored and generated, to the schema at `SCHEMA_REV`, and
`SCHEMA_VERSION` to the bundle's contract number (`make check-contract`).
