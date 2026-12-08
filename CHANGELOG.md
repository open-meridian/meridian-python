# Changelog

Notable changes to the Open Meridian Python SDK, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. Releases
before 0.37.2 are in the README's upgrade table.

## Unreleased

### Added

- Trading's Accounts table shows each account's trading instruction (Active, Pause or Stop), and `read_trading` answers it as `instruction`. ([#77](https://github.com/open-meridian/meridian-python/pull/77))

### Changed

- **Breaking:** the connectivity `Trader` and the listings `Feed` read a ticker only for a record of an asset class named in `ticker_asset_classes`, equity unless the plugin names more; a plugin naming funds by ticker adds `ops.ASSET_CLASS_FUND`. ([#77](https://github.com/open-meridian/meridian-python/pull/77))
- Trading shows the last error beside "Orders last read", not in a row of its own. ([#77](https://github.com/open-meridian/meridian-python/pull/77))
- When `symbol_of_ticker` spells no symbol, the refusal says so; the hook's name and error go to the log. ([#77](https://github.com/open-meridian/meridian-python/pull/77))

### Fixed

- A poll that could not read an account's orders keeps that error on Trading. ([#77](https://github.com/open-meridian/meridian-python/pull/77))

## 0.38.2 - 2026-12-08

### Added

- The connectivity `Trader` and the listings `Feed` take `ticker_venues`: a record holding no `symbol` is named by its `ticker` under the first of those venues it holds one under. The `Trader` also takes `symbol_of_ticker`, which spells that ticker for the broker. ([#73](https://github.com/open-meridian/meridian-python/pull/73))

## 0.38.1 - 2026-12-07

### Fixed

- `meridian plugin migrate`'s step to 0.38.0 renames a `Delivery` arm or a handler only where the SDK's is meant: a plugin's own `order_updated` or `on_order_updated` method and its calls keep their names, and a place it cannot tell apart is left by hand. ([#72](https://github.com/open-meridian/meridian-python/pull/72))

## 0.38.0 - 2026-12-06

### Changed

- **Breaking:** the SDK declares contract 31 and runs only on a core of contract 31, which refuses a plugin built for an older contract at registration. ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- `OrderUpdatedEvent` and five other change events are `*ChangedEvent`, with their `Delivery` arms and handlers (`on_order_changed`). ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- `ReadAccountsForLinking` and `ReadAccountsForPlacement` are `ListAccounts`. ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- Four more rows and the fields naming a record by its ID are renamed (`pair_instrument_ids`); the README's upgrade table lists them, and `meridian plugin migrate` rewrites them. ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- A leg's fill names its package's fill by `package_venue_execution_id` (was `package_execution_id`). ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- The book's list results carry `watermark` (was `as_of`); `meridian plugin migrate` does not rewrite it. ([#70](https://github.com/open-meridian/meridian-python/pull/70))
- `helpers.packages.report_fill` and the connectivity `Trader` key a fill `fill:<finality level>:<venue execution ID>`, level 0 where none is stated. ([#70](https://github.com/open-meridian/meridian-python/pull/70))

### Removed

- Deprecated request fields: a holdings statement's flat `buying_power`, `margin_requirement`, `maintenance_excess` and `currency_assumed`; a holding's `currency_assumed` and `also_counted_in_cash`; `ExternalAccount.venue_account_type`. ([#70](https://github.com/open-meridian/meridian-python/pull/70))

## 0.37.2 - 2026-11-28

### Fixed

- Files the SDK keeps for a plugin are written whole: a crash or a lost node leaves the old file or the new one. ([#60](https://github.com/open-meridian/meridian-python/pull/60))
