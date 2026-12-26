# Changelog

Notable changes to the Open Meridian Python SDK, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. Releases
before 0.37.2 are in the README's upgrade table.

## Unreleased

### Added

- `client.refusal_wait`: an act or a read refused `UNAVAILABLE` with a retry-after is asked again after it, with the same key, within its deadline; a refusal with none is raised at once, and a reason this SDK does not name is acted on by its status and retry-after.
- `client.unanswered`: a list read's unanswered reason by its name, or kept as its number where this SDK does not name it.
- `helpers.reports.Resend`: a report refused for now is held, counted and sent again at the next pass, rather than raised into the loop.
- The suites carry contract 32's cases; `suites.Recorder` keeps the ask a sidecar sends after a missing instrument, a venue catalogue, a sync status or the external accounts is reported, and the data testing helpers map or name each new data case for a pairs or event-contract venue.

### Changed

- Realized profit (`pnl` version 2) is not evaluated by the reference computations (`meridian.analytics.reference`): each instrument is listed as not evaluated with the reason `IMPLEMENTATION_UNAVAILABLE` and the detail "realized since the account opened", and no realized figure is answered. Unrealized profit is unchanged. Do not rely on a realized figure a component answers: it leaves out the closed lots of positions no longer open.
- `CommandRefused.retryable` is true for a refusal beside `UNAVAILABLE` with a retry-after (`NOT_THE_OWNER`, `WRITER_FENCED`, `DATABASE_UNAVAILABLE`, `NOT_ENOUGH_STANDBYS`).

## 0.40.1 - 2026-12-24

Fixes to the connectivity `Trader`, cut from 0.40.0, with no contract change. A fault below names the releases it was found in, where that was checked. A plugin that uses the `Trader` should move to this one.

### Changed

- **Breaking:** the `Trader` asks a venue to replace an order in that order's own quantity (`Change.quantity`, which may be None), no longer the placement's total. An adapter that sends a quantity declares `replace_quantity`: `total` (the order's own total), `leaves` (what is left to fill) or `none`; and `quantity_left_out` where it sends none for a price change. With `none`, a replace that changes the quantity is rejected. With nothing declared, a replace is rejected once the order or one before it has filled; with `leaves`, once the order has filled. Neither applies to a replace that changes no quantity where the adapter declares `quantity_left_out`. A wrong declaration can order more or less than was asked: check it at the venue first. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- `Trader.start` sends nothing to the venue. The first poll sends what was queued or asked for, a trading stop's cancels first, after it has read each placement and replace again; `run` polls at once. ([#87](https://github.com/open-meridian/meridian-python/pull/87))
- The `Trader` reads the venue's order just before it replaces it, gives it to `Venue.replace`, and sends one replace at a time. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- A placement can end cancelled or rejected with no call to the venue; `Venue.keep` is called with the name `unsent` for a cancelled one. ([#87](https://github.com/open-meridian/meridian-python/pull/87))
- An act refused for load past its time raises `CommandRefused` with its reason; it raised a `CallFailed`. ([#85](https://github.com/open-meridian/meridian-python/pull/85))

### Fixed

- **More than was ordered (0.30.0 to 0.40.0).** A replace of an order that had itself replaced a partly filled one asked the venue for the placement's total, where the adapter states a quantity and the venue counts each new order's own fills. Look at placements replaced more than once after a partial fill. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- **Sent though no longer asked for (0.30.0 to 0.40.0).** A placement held while trading was paused or stopped was sent when trading resumed, though its cancel had been asked for; a replace was sent after a later change or a refusal; a start sent what it had read before a later cancel. The `Trader` now looks at what is still asked for as the last thing before a send, a replace or a quote's acceptance. A cancelled placement is reported cancelled, unsent; one whose replace alone was asked for is rejected `unsupported`, to be placed again. ([#87](https://github.com/open-meridian/meridian-python/pull/87))
- **Fills booked twice, missed or priced wrongly (0.40.0; earlier releases not checked).** A fill whose first reply from the book was lost could be booked twice, one on an order since cancelled missed, and a fill after a restart priced from the wrong figures. While it runs, the `Trader` keeps each fill or bust it sent and sends it again unchanged until the book records it or refuses it for good. That order alone waits, named on the Connections page with the book's code, and its end is reported after its fills. ([#85](https://github.com/open-meridian/meridian-python/pull/85), [#86](https://github.com/open-meridian/meridian-python/pull/86))
- **A trading stop that missed an order (0.40.0; earlier releases not checked).** A stop's cancels could wait behind a poll or a failed report, and miss an order done for the day after a restart, one the venue had replaced itself, or one that filled and was then cut. Each order known to work under a stop is now asked for its cancel at each poll until the venue takes it, and named meanwhile. One that three listings show still working after the venue took its cancel is named on the Connections page, and not asked again: cancel it at the venue if it should not work. ([#86](https://github.com/open-meridian/meridian-python/pull/86), [#88](https://github.com/open-meridian/meridian-python/pull/88))
- A replace is reported taken only where the venue's order shows a quantity or limit it changed, and carries the time in force last replaced with, not the placement's first. ([#87](https://github.com/open-meridian/meridian-python/pull/87))
- A replace waits, or is rejected `unsupported`, while the venue's listing is older than what the `Trader` holds, while the book has not answered a fill of the order, or where the venue's orders come to neither the book's total nor the one asked for. ([#87](https://github.com/open-meridian/meridian-python/pull/87))
- A send, quote request, accept or replace whose adapter raises an unexpected error is taken as not answered, named, and followed at the venue; the poll goes on. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- A placement is kept, and named, while the venue's accounts cannot be read; it was rejected `unsupported`. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- An RFQ quote and its outcome are reported until the book answers, so a lost reply no longer stops its order's fills being reported. ([#86](https://github.com/open-meridian/meridian-python/pull/86))
- The Connections page names a cancel or replace that was not sent or not answered (but for the lost cancel under Known faults), and each order the venue lists at another quantity or limit than the book has, with "ask again" where asking again clears it. ([#87](https://github.com/open-meridian/meridian-python/pull/87))

### Known faults

- **A cancel can be lost, or sent once more.** The book closes the last change open with a refusal, whichever request the venue refused. A cancel can then read refused, never be sent and not be named: the order works on. A cancel the book has closed, with nothing asked for since, can be sent once more. So can one the venue refused before a restart, and it can end an order the desk has since replaced. Where an order still works after a cancel that reads refused or was not sent, ask for the cancel again; after a restart, compare the venue's orders with the book's.
- **A replace the venue took can read refused after a restart.** It takes a venue that makes a new order of a replace, a restart before the book was told, and a partial fill since. The book keeps the earlier limit and the venue works the new one. The Connections page names the order with both: go by the venue's figures, and leave the order working or cancel it. No fill is lost or booked twice by it.
- **A fill can be booked twice after a restart.** A new process whose read of the book lacks fills already recorded can book them again; once the order is cancelled the excess stays. And an order of its own that ended with fills, whose acknowledgement the book refused for good, can be taken after a restart for one placed outside, and its fills booked again on no placement. After a restart, compare each working placement's fills in the book with the venue's.
- A fill the book refuses for good leaves its placement working in the book, with its open quantity committed. The Connections page names it with the book's code. Nothing a person does in the book ends it. Do not enter the fill by hand: the `Trader` counts only what it reported.
- An order that works on after the venue took its cancel, under a stop too, is named and not asked again (above).
- Narrower cases are in the pull requests, as each stood when it merged: "Not covered" in [#86](https://github.com/open-meridian/meridian-python/pull/86), "What stays" in [#87](https://github.com/open-meridian/meridian-python/pull/87) and [#88](https://github.com/open-meridian/meridian-python/pull/88).

## 0.40.0 - 2026-12-13

### Added

- The connectivity `Trader` states `execution_id_source` on every fill and bust, and keeps a placement's first source, logging once where a later fill's would differ; `helpers.packages.report_fill` states the first source the book holds for the placement, else the venue's unless given `execution_id_source`. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- A `CallFailed` raised for an act carries the key it was sent under (`idempotency_key`), so a caller asking again sends the same act. ([#82](https://github.com/open-meridian/meridian-python/pull/82))

### Changed

- An act sent with no idempotency key is given one, 128 random bits, carried by every re-send of that act; an act whose outcome is not known, or whose reply is lost at the transport, is sent again under it while it has time left. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- The connectivity `Trader` reads a placement's fills whole from the book, every page, when it resumes or adopts one and just before each fill or bust it derives; a fill whose reply was lost is read from the book and sent again as the same request; after a restart a bust takes back the fill the book holds. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- `filled_in_book` counts a correction or a finality move as the book does; `moment` keeps a stated time's nanoseconds. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- The suites' connectivity `Rig` pages ListOrders as the book does, each order carrying its executions. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- **Breaking:** the connectivity `Trader` derives a fill's venue execution ID from the fill alone (`d1:` and a SHA-256), no longer from its order and cumulative filled quantity; a fill booked under its earlier ID is not reported again. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- **Breaking:** the `Trader` keys a bust `fill:0:<fill>:busted` (was `bust:<fill>`). ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- The connectivity `Trader` sends a fill whose outcome is not known again, as it was, before it derives another; a fill or bust the book refuses is logged and derived again from the book, no longer stopping the poll. ([#82](https://github.com/open-meridian/meridian-python/pull/82))

### Fixed

- An act still answered with a bare gRPC UNKNOWN past its time raises a `CallFailed` ("timeout") carrying its key, no longer the gRPC error, so the connectivity `Trader`'s poll goes on. ([#82](https://github.com/open-meridian/meridian-python/pull/82))
- After a restart, the connectivity `Trader` no longer reports again the later fills of a placement an accept created for a venue order filled before it. ([#82](https://github.com/open-meridian/meridian-python/pull/82))

## 0.39.0 - 2026-12-08

### Added

- Trading's Accounts table shows a pause or a stop in force on an account, and `read_trading` answers each account's `trading_instruction`. ([#77](https://github.com/open-meridian/meridian-python/pull/77))
- The connectivity `Trader` takes `listed_symbols(ticker, venue)`, answering `ListedSymbol(symbol, venue)` rows: where a record holds no symbol under the venue's source, the one row equal to its ticker on its listing venue is resolved onto the record, and the record's symbol is sent. A plugin that holds only the connectivity role records none. ([#79](https://github.com/open-meridian/meridian-python/pull/79))

### Changed

- **Breaking:** the connectivity `Trader` and the listings `Feed` read a ticker only for a record whose asset class is in `ticker_asset_classes`, equity by default; for ETFs, name `ops.ASSET_CLASS_EQUITY` and `ops.ASSET_CLASS_FUND`. ([#77](https://github.com/open-meridian/meridian-python/pull/77))
- Trading shows the last error beside "Orders last read", not in a row of its own. ([#77](https://github.com/open-meridian/meridian-python/pull/77))
- **Breaking:** the connectivity `Trader` sends a placement only under the symbol its record holds under the venue's source, valid at the send; another source's symbol, or a ticker as it is, is not sent, and the refusal says why. ([#79](https://github.com/open-meridian/meridian-python/pull/79))
- **Breaking:** `connectivity.symbol_of(record, source, at_ns)` takes the time, and answers the one symbol under the source valid then. ([#79](https://github.com/open-meridian/meridian-python/pull/79))
- **Breaking:** the listings `Feed` no longer records a symbol under its own source from another source's. ([#79](https://github.com/open-meridian/meridian-python/pull/79))
- The `Trader` notes the symbol sent beside every send, so a working order keeps it after its record's symbol changes. ([#79](https://github.com/open-meridian/meridian-python/pull/79))

### Deprecated

- The `Trader`'s `symbol_of_ticker` is accepted and no longer called; the log says so once. ([#79](https://github.com/open-meridian/meridian-python/pull/79))

### Fixed

- Trading shows the error when a poll cannot read an account's orders. ([#77](https://github.com/open-meridian/meridian-python/pull/77))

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
