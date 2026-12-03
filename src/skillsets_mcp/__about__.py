"""Version information for skillsets-mcp."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

__title__ = "skillsets_mcp"
__description__ = "Serve named sets of agent skills (skillsets) over the Model Context Protocol."
__author__ = "Jan.Reimes"
__email__ = "jan.reimes@head-acoustics.com"
__license__ = "MIT"
__copyright__ = "Copyright 2026, Jan.Reimes"

try:
    __version__ = version("skillsets-mcp")
except PackageNotFoundError:  # pragma: no cover - installed packages always have metadata
    __version__ = "0.0.0"  # Fallback for development mode
