"""Inspect a Git tree for names that travel poorly across filesystems."""

from .core import TreefitError, inspect

__version__ = "0.2.0rc2"
__all__ = ["TreefitError", "inspect"]
