"""The error hierarchy of skillsets-mcp."""


class SkillsetsError(Exception):
    """Base class for errors the CLI reports as ``error: ...``."""


class ConfigError(SkillsetsError):
    """A configuration file is missing, unreadable or malformed."""


class CatalogError(SkillsetsError):
    """The configured sources cannot produce the requested skills."""


class SyncError(SkillsetsError):
    """A git source could not be fetched."""
