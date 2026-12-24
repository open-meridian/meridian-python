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

- `CommandRefused.retryable` is true for a refusal beside `UNAVAILABLE` with a retry-after (`NOT_THE_OWNER`, `WRITER_FENCED`, `DATABASE_UNAVAILABLE`, `NOT_ENOUGH_STANDBYS`).
- The dev extra pins mypy, grpc-stubs and types-protobuf.

- **Breaking:** the connectivity `Trader` asks a venue to replace an order in that order's own quantity (`Change.quantity`), no longer the placement's total, and rejects the change `unsupported`, sending nothing, where the order or one before it has filled and the adapter does not declare what its venue counts. An adapter that sends a quantity declares `replace_quantity` (`total`, `leaves` or `none`) to go on replacing such orders, and `quantity_left_out` where it sends none for a price change; `Change.quantity` may be None.
- The connectivity `Trader` reads the venue's order just before it replaces it, and hands it to `Venue.replace`; it sends one replace at a time, the next once the venue has answered the last and the book has been told.

### Fixed

- The connectivity `Trader` no longer asks a venue for more than was ordered when it replaces an order that itself replaced a partly filled one. Releases 0.30.0 to 0.40.0 did, where the adapter states a quantity and the venue works each new order by its own fills: look at placements replaced more than once after a partial fill.
- The connectivity `Trader` tells the book of a replace the venue took in place on an order that had replaced another, and, after a restart, of one the venue's order already shows, without asking for it again where that order was never replaced before.
- The connectivity `Trader`, while it runs, keeps a fill or bust it sent until the book records it or says it never will, and sends it again as it was at each poll, so a fill whose first reply was lost is no longer booked twice, nor one on an order since cancelled missed; meanwhile that order alone waits, named in the Connections page's error, and its end is reported after its fills; an act refused for load past its time raises `CommandRefused` with its reason. ([#85](https://github.com/open-meridian/meridian-python/pull/85))
- The connectivity `Trader` prices a fill after a restart, or after one was taken back, from the fills the book holds, and books each fill once and whole across an accept, a replacement, a partial reversal or a failed read.
- The connectivity `Trader` reports a placement's event until the book answers it, however long the book fails without a reason; one it refuses by its reason ten times before an order's end is dropped and named. A fill or bust never is: however often the book refuses it, its order's end waits and the Connections page names the order with the book's code, so a fill the book refuses for good leaves the placement working in the book.
- The connectivity `Trader` keeps to a trading stop while it is in force: each order known to work under it has a cancel the venue took, or is asked again at each poll and named, and no poll or failed report holds the cancels up.
- The connectivity `Trader` takes a send, quote request, accept or replace whose adapter raises an unexpected error as not answered, names it, and follows what the venue made of it; the error no longer ends the poll.
- The connectivity `Trader` reports a rejected order's end after its fills and reversals, a replaced order's included.
- The connectivity `Trader` restates an order the venue replaced itself with what was already filled and the new order's quantity, or with none where the venue states none, and follows the new order at once, under a trading stop too, whether or not the book holds the old one's fills.
- The connectivity `Trader` takes up an order done for the day after a restart: its later fills are booked and a trading stop cancels it.
- The connectivity `Trader` keeps an order named on the Connections page, with the book's code, while the book holds its outcome unknown because it refused the report that resolves it, a process started since included.
- The connectivity `Trader` reports an RFQ quote and its outcome as first asked until the book answers, so a lost reply no longer stops its order's fills being reported.
- The connectivity `Trader` asks again at each poll for a cancel the venue did not answer, and names it; an order that three answered polls show still working after the venue took its cancel is named, with the time waited, and not asked for again.
- The connectivity `Trader` keeps a placement, and names it, while the venue's accounts cannot be read; it rejected it as unsupported.
- The connectivity `Trader` never sends a queued placement whose venue order the book names, as an accept's is once a fill of it is taken back.
- The connectivity `Trader` no longer sends a placement whose cancel it has read or heard by the time it sends, as one asked for while trading was paused or stopped: it reports it cancelled; one whose replace alone was asked for is rejected `unsupported`, to be placed again.
- The connectivity `Trader` sends no replace once it has heard a later change, or once one asked for after it was refused, and accepts no quote while a change is open; the Connections page names what is left open.
- The connectivity `Trader` names, with "ask again", a replace never sent that the book closed with another, one passed over for a cancel the venue refused included; a cancel or a replace of an order the book has no acknowledgement of; after a restart, a replace open when it started and not sent since, and an order the venue lists at another quantity or limit than the book has; and a change of an order filled for less than its placement. A cancel the book closed with another request's refusal is not sent and not named: ask for it again.
- The connectivity `Trader` goes on polling where a raw record of a rejection cannot be kept.
- The connectivity `Trader` sends nothing while it starts: its first poll sends what was queued or asked for, a stop's cancels first, once it has read each placement and replace again. A cancel asked for while it started is no longer passed over.
- The connectivity `Trader` sends the time in force a placement was last replaced with, not its first, and reports a replace taken only where the venue's order shows a quantity or limit it changed; one of the time in force alone, unanswered, is named.
- The connectivity `Trader` sends no replace on a listing older than what it holds, while the book has not answered a fill of the order, or, for a price change too, where the venue's orders come to neither the book's total nor the one asked for; nor, where a quantity can be left out, before a listing has shown the last replace.
- The connectivity `Trader` reports a replace whose reply was lost where the order has filled since, and names an order filled for less than its placement.
- The connectivity `Trader` names an order whose replace the venue refused where its quantity or limit is not what the book holds, until the two agree, and keeps the order's limit on a replace of the quantity alone where the placement states none.
- The connectivity `Trader` keeps a replacement's report the book refuses waiting when a later change is refused, and takes up an accepted fill the book lists on its order's record alone.
- The connectivity `Trader` asks again for a cancel, the desk's or a stop's, of an order that filled whole and was then cut, whether or not the book had answered the fill; and no longer for one the book closed before the desk asked for something else.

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
