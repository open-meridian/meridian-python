"""A Delivery heard: `heard.message`'s arm is renamed."""

from typing import Any


def placed(heard: Any) -> Any:
    return heard.message.placement_changed
