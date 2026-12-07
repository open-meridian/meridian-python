"""A Delivery the step can see -- a parameter annotated as the SDK's, a name
assigned one: its arms are renamed."""

from meridian.plugin.v1 import operations_pb2 as ops


def arm(delivery: ops.Delivery) -> ops.OrderChangedEvent:
    if delivery.HasField("order_changed"):
        return delivery.order_changed
    return ops.OrderChangedEvent()


def made(event: ops.BookingChangedEvent, given: object) -> ops.Delivery:
    delivery = ops.Delivery()
    delivery.booking_changed.CopyFrom(event)
    held: ops.Delivery = given  # type: ignore[assignment]
    delivery.locate_changed.CopyFrom(held.locate_changed)
    return delivery
