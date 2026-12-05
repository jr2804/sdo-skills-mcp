"""Discover and merge a hierarchy of TOML configuration files."""

from .discovery import Hierarchy
from .errors import HierarchyError
from .loading import ConfigFile, Duplicate, MergedConfig, SingleEntry, TableEntry, load

__all__ = [
    "ConfigFile",
    "Duplicate",
    "Hierarchy",
    "HierarchyError",
    "MergedConfig",
    "SingleEntry",
    "TableEntry",
    "load",
]
