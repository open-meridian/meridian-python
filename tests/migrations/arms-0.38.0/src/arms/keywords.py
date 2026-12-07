"""The SDK's Delivery(...) keywords are renamed; another call's keyword so
named is the plugin's own, or a vendor's, and named for a person."""

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.plugin.v1.operations_pb2 import Delivery


def deliveries(event: ops.OrderChangedEvent) -> list[ops.Delivery]:
    return [
        ops.Delivery(order_changed=event),
        Delivery(locate_changed=ops.LocateChangedEvent()),
    ]


def own(order_updated: bool = False) -> bool:
    return order_updated


SEEN = own(order_updated=True)
