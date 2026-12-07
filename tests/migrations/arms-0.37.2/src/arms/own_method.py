"""The plugin's own methods named like a Delivery's arms, defined and called
(the sample desks' book): the hearing's handlers follow their arms, and the
book's methods and their calls keep their names."""

from typing import Any

from meridian import Heard
from meridian.roles import reporting


class Book:
    async def order_updated(self, heard: Any) -> None:
        self.last = heard

    async def booking_updated(self, heard: Any) -> None:
        await self.order_updated(heard)


class Hearing(reporting.Role):
    def __init__(self) -> None:
        self.book = Book()

    async def on_order_updated(self, heard: Heard[Any]) -> None:
        await self.book.order_updated(heard)

    async def on_booking_updated(self, heard: Heard[Any]) -> None:
        await super().on_booking_updated(heard)
        await self.book.booking_updated(heard)
