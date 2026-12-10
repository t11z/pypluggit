"""Exceptions raised by pypluggit."""


class PluggitError(Exception):
    """Base class for all pypluggit errors."""


class PluggitConnectionError(PluggitError):
    """The unit could not be reached or the connection broke."""


class PluggitResponseError(PluggitError):
    """The unit answered with a Modbus exception or unexpected data."""
