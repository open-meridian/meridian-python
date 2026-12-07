"""A role class in a module of its own, which own_handler's Elsewhere
derives from."""

from meridian.roles import operations


class Base(operations.Role):
    pass
