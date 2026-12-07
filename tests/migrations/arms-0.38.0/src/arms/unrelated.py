"""An arm's name on what is no Delivery: a vendor's row, the plugin's own
object. Never rewritten; the row's is named for a person."""

from typing import Any


class Seen:
    def __init__(self, row: Any) -> None:
        self.order_updated = row.order_updated
        self.at = row.placement_updated.at
