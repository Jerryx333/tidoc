"""Shared HTTP headers for outbound Tidoc requests."""

from .. import __version__

USER_AGENT = f"tidoc/{__version__}"
