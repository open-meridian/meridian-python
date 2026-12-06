# Changelog

Notable changes to the Open Meridian Python SDK, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. Releases
before 0.37.2 are in the README's upgrade table.

## Unreleased

### Changed

- Fill idempotency keys are now `fill:<finality level>:<venue execution ID>`, with level 0 where none is stated.

## 0.37.2 - 2026-11-28

### Fixed

- Files the SDK keeps for a plugin are written whole: a crash or a lost node leaves the old file or the new one. ([#60](https://github.com/open-meridian/meridian-python/pull/60))
