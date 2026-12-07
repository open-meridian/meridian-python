"""A Delivery the step can see -- a parameter annotated as the SDK's, a name
assigned one: its arms are renamed."""

from meridian.plugin.v1 import operations_pb2 as ops


def arm(delivery: ops.Delivery) -> ops.OrderUpdatedEvent:
    if delivery.HasField("order_updated"):
        return delivery.order_updated
    return ops.OrderUpdatedEvent()


def made(event: ops.BookingUpdatedEvent, given: object) -> ops.Delivery:
    delivery = ops.Delivery()
    delivery.booking_updated.CopyFrom(event)
    held: ops.Delivery = given  # type: ignore[assignment]
    delivery.locate_updated.CopyFrom(held.locate_updated)
    return delivery
