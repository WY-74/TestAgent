class SystemInitError(Exception):
    """The system failed to initialize."""


class ModelInitError(Exception):
    """Failed to initialize the model."""


class AgentInitError(Exception):
    """Failed to initialize the agent."""


class RunTimeError(Exception):
    """An error occurred during runtime."""


class YamlLoadError(Exception):
    """Failed to load YAML file."""


class YamlCasesFormatError(Exception):
    """YAML cases format is incorrect."""
