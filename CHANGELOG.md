# Changelog

Notable changes to the Open Meridian Python SDK, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. Releases
before 0.37.2 are in the README's upgrade table.

## Unreleased

## [0.38.0] - 2026-12-06

### Changed

- The SDK declares contract 31: its wire bindings, typed operations and data dictionary are contract 31's.
- Contract 31's names: `OrderUpdatedEvent` and five other change events are `*ChangedEvent`, with their `Delivery` arms and handlers (`on_order_changed`); `ReadAccountsForLinking` is `ListAccounts`; `meridian plugin migrate` rewrites a plugin's uses.
- A leg's fill names its package's fill by `package_venue_execution_id` (was `package_execution_id`).
- The book's list results carry `watermark` (was `as_of`).
- Fill idempotency keys are now `fill:<finality level>:<venue execution ID>`, with level 0 where none is stated.

### Removed

- Request fields deprecated since contract 11: a holdings statement's flat `buying_power`, `margin_requirement`, `maintenance_excess` and `currency_assumed`; a holding's `currency_assumed` and `also_counted_in_cash`; `ExternalAccount.venue_account_type`.

## 0.37.2 - 2026-11-28

### Fixed

- Files the SDK keeps for a plugin are written whole: a crash or a lost node leaves the old file or the new one. ([#60](https://github.com/open-meridian/meridian-python/pull/60))
