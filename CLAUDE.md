# meridian-python

The Python SDK for building Meridian plugins.

## Placement

The SDK is a client for the sidecar and nothing else. The sidecar implements the
operations; this calls them over loopback. Access control, provenance stamping,
correlation and the bus live on the other side of that socket, and anything
added here has to be a convenience rather than a decision. A decision made here
is a decision made once per plugin, and wrong in a different way each time.

Plugins live in their own repositories, so this one stays thin. A connector or a
dashboard belongs beside its own vendor's code, not here.

What it does hold, from 0.30.0, is each role's common logic for the typed
operations (sdk-contract/the-sdk-carries-each-roles-common-logic, ruled
2026-10-13): what every plugin of a role must do the same to fulfil them --
the data role's wants and its kinds' feeds, connectivity's placements sent
once, outcomes, fills into the book, cancels and replaces -- written and
tested once here, generic over the venue, under `meridian.roles`. Transport
stays out: a venue's API client, its conversion, a stream's session and
socket, and FIX are the plugin's, so a plugin can change how it reaches its
venue without touching what it does, and nothing is copied between plugins.

The SDK wraps the envelope machinery in dataclasses so a plugin author does not
handle metadata by hand. Payloads stay generated message types: typed,
role-specific operations are generated from the function matrix above this
layer, and hand-writing them is the v1 failure decisions/007 names.

## Rules with teeth

**Stateless compute, owned storage.** A plugin's process holds nothing it
cannot lose: no local database, no file it expects to still be there. It seeds
from the kernel on start and can be killed and replaced at any moment without
losing anything. A plugin at the edge may also own the storage the deployment
grants its instance, for its raw external records, mounted at the path
`MERIDIAN_STORAGE_DIR` names, and rebuild from it; no plugin's storage is a
channel to another (decisions/028).

**A plugin never mints reference data.** When an instrument does not resolve,
the plugin publishes the fact that a resolution missed and moves on to the next
row. It does not block, does not retry in a loop, and could not create the
instrument if it wanted to. Something with the authority to mint subscribes and
reacts.

**A quantity is a `Decimal`, and money is a `Money`.** On the wire, an integer
with its own scale (decisions/023). Never a float, at any layer, including the
adapter that reads a third-party API. Convert at the boundary, on the way in,
once, to the platform's convention; a venue's float is `Decimal(repr(value))`.

**Credentials come from the environment.** Never a literal, never a fixture,
never a committed configuration file outside sandbox placeholders.

**Resolution is dated.** Ask what an identifier meant on a date. An undated
lookup is a bug waiting for the day an identifier gets reassigned.

## Code structure

Standing rules (2026-11-20), each a check in `make check-structure`, which runs
in the pre-push gate and in CI and is red on a planted violation
(`make check-structure-selftest`). CONTRIBUTING.md states each in full.

- **S3 generated is generated:** `make check-vendored` (bindings, bounds and
  the contract's JSON are the schema's) and `make check-interims` (the
  register). Never hand-edit a generated file; regenerate it.
- **S4 interims name their end:** every stop-gap carries
  `INTERIM(vNN): reason`; `make check-interims` fails on one due at
  `roadmap_version` (tools/code-structure.toml). Moving a marker's version
  needs the product owner's word and a `Baseline-Change:` trailer naming the
  marker; `make check-baselines` fails a move without one.
- **S5 pins are immutable:** `make check-pins`. Another repository by a
  release or a full SHA, never a branch or a sibling checkout; an exception
  goes in tools/pins-allowlist.txt with its marker.
- **S10 licences by layer:** `make check-licences`. Nothing here carries GPL
  or AGPL code; NOTICE ships.
- **S1 layering:** `make check-layers`. Imports follow
  tools/import-layers.toml; FIX and a venue's session stay out (R8).
- **S2 file size:** `make check-size`. Per change: a listed file grows only
  with `Size-Exception: <path>: <reason>`; a new file over 1,500 lines, or
  one crossing it, is split.
- **S7 a fix names its test:** `make check-failing-first`. A `fix-` branch
  carries `Failing-First: <file>::<test name>`.
- **S11 no silent loss:** `make check-write-paths`. In `write_paths`, a
  non-blocking send carries `# S11: counted <where>; re-sent by <who>`.
- **S12 one clock:** `make check-one-clock`. Time sites outside the
  sidecar's Now are counted per file in tools/clock-baseline.tsv.
- A baseline or allowlist changes only in a commit with a `Baseline-Change:`
  trailer saying why (`make check-baselines`); baselines only go down.

## Conventions

Type hints everywhere, checked. Formatting and lint are enforced by the gates,
so do not argue with the formatter. Prefer a dataclass over a dict for anything
that crosses a function boundary more than once.

Async where the work is I/O bound, which for a connector is nearly all of it.

## Verification

    make pre-push

The fast gate (accepted 2026-11-07, superseding ruling 1075's full local
gate): lint, and the stages the changed paths select (`PRE_PUSH_MAP`). CI on
the pull request runs everything else; a failing job is reproduced with
`make ci-stage STAGE=<job>` before pushing again. `make ci-local` runs every
gate, for when CI is down.

Conformance runs against the fixtures in the design repo, at its main, so this SDK and the
Rust kernel assert against the same pinned bytes rather than against each other.
Plugin tests run against the aggregator's sandbox, whose data is deterministic,
so they are real integration tests rather than mocks.

## Review

Every pull request gets the same passes, in the same order, whether a person or
an agent wrote it. Uniformity is the point: a review that varies by author is a
review whose absence is invisible.

Mechanical checks do not belong in a review. Formatting, link targets, the
derivation chain, codegen staleness and the task ledger are enforced by
`make ci-local`. Attention spent on something a gate could catch is a missing
gate, and the fix is to write the gate.

Run the passes in order. Report at the first pass that finds an Important
finding; later passes still run, but the finding does not wait.

1. **Correctness.** Does it do what the spec says, and does it fail safely when
   it does not? State that survives a restart when it should not, or does not
   when it should. Error paths that swallow rather than surface. Concurrency
   assumptions that hold only under test timing. Arithmetic on money that is not
   exact decimal.
2. **Security.** Credentials in the diff, in a log line, in a fixture or in a
   compose file. Anything widening what an agent session may do without a human
   in the loop. New outbound network calls. Changes to `.claude/settings.json`,
   to hooks or to permissions are read line by line, every time.
3. **Contract compliance.** Does the change respect the derivation direction? A
   build-stage pull request touching a workflow, the matrix, the topic registry
   or a proto is a finding on its own, whether or not the change is a good one.
   The route is a contract-revision task, not an edit.
4. **Spec and plan alignment.** Does the diff match the plan it was approved
   against, and does that plan trace to a spec and an intent? A diff that
   quietly grew beyond its plan is a finding even when every added line is
   sound, because the scope was never reviewed.

**Important** findings are ship-blocking: data loss, a security exposure, a
wrong result, a broken contract, or scope that was never approved. State the
concrete failure, meaning the inputs, the state, and what goes wrong. A finding
without a failure scenario is a Nit wearing a costume.

**Nit** is everything else. Cap Nits at five and drop the weakest past that. A
review returning thirty Nits trains its reader to skim.

Excluded from review entirely: generated files, vendored dependencies, and
anything a CI gate already enforces.

**Always post a result, including when every pass is clean.** Say which
passes ran and that nothing was found. Silence is indistinguishable from
never having run, and a review nobody can tell apart from an absent one is
the failure the review gate in this repo exists to catch. There is no diff
small enough to be worth staying quiet about.

People decide whether a finding merges or escalates, and whether the spec solves
the problem it claims to. Those stay with a named person.

> Canonical text: `meridian-design/REVIEW.md`. This copy exists because the
> reviewer runs in this repository and cannot read a private one. Drift between
> the two is a bug, not a variation.
