"""Handler names on the plugin's own classes: the role class's handlers and
its own calls of them are renamed; a class of no base keeps its own; a
class whose base the step cannot see, and a call on another object, are
named for a person."""

from typing import Any

from meridian.receive import Heard
from meridian.roles import operations

from .base import Base


class Follower:
    async def on_order_updated(self, heard: Any) -> None:
        self.last = heard

    async def on_booking_updated(self, heard: Any) -> None:
        await self.on_order_updated(heard)


class Reconciler(operations.Role):
    def __init__(self) -> None:
        self.held = Follower()

    async def on_order_changed(self, heard: Heard[Any]) -> None:
        await self.held.on_order_updated(heard)

    async def on_booking_changed(self, heard: Heard[Any]) -> None:
        await self.on_order_changed(heard)


class Watcher(Reconciler):
    async def on_custodial_position_changed(self, heard: Heard[Any]) -> None:
        await super().on_custodial_position_changed(heard)


class Elsewhere(Base):
    async def on_order_updated(self, heard: Heard[Any]) -> None:
        await super().on_order_updated(heard)


async def drive(follower: Follower, heard: Any) -> None:
    await follower.on_booking_updated(heard)
