"""Plugin base classes for Alignment Lab extensibility."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class PluginMetadata:
    name: str
    version: str
    description: str = ""
    author: str = ""
    domains: list[str] = field(default_factory=list)  # Which eval domains this plugin supports
    scorer_types: list[str] = field(default_factory=list)  # Custom scorer names this registers
    scenario_templates: list[str] = field(default_factory=list)  # Template scenario names


class AlignmentLabPlugin(ABC):
    """Base class for all Alignment Lab plugins.

    Plugins are discovered via Python entry points in the group 'alignment_lab.plugins'.
    Each plugin must implement get_metadata() and activate().

    Example pyproject.toml:
        [project.entry-points."alignment_lab.plugins"]
        my_plugin = "my_package:MyPlugin"
    """

    @abstractmethod
    def get_metadata(self) -> PluginMetadata:
        """Return plugin metadata."""
        ...

    @abstractmethod
    def activate(self, registry: "PluginRegistry") -> None:
        """Activate the plugin, registering scorers, scenarios, etc."""
        ...

    def deactivate(self) -> None:
        """Optional cleanup when plugin is disabled."""
        pass


class ScorerPlugin(AlignmentLabPlugin):
    """Convenience base class for plugins that provide custom scorers."""

    @abstractmethod
    def get_scorers(self) -> dict:
        """Return a dict of {scorer_name: Scorer instance}."""
        ...

    def activate(self, registry: "PluginRegistry") -> None:
        from alignment_lab.scoring.base import Scorer
        for name, scorer in self.get_scorers().items():
            registry.register_scorer(name, scorer)


class ScenarioPlugin(AlignmentLabPlugin):
    """Convenience base class for plugins that provide scenario templates."""

    @abstractmethod
    def get_scenario_templates(self) -> list[dict]:
        """Return a list of scenario template dicts (parseable YAML content)."""
        ...

    def activate(self, registry: "PluginRegistry") -> None:
        for template in self.get_scenario_templates():
            registry.register_scenario_template(template)


class PluginRegistry:
    """Central registry where plugins register their contributions."""

    def __init__(self):
        self.scorers: dict[str, object] = {}
        self.scenario_templates: list[dict] = []
        self.hooks: dict[str, list[callable]] = {}

    def register_scorer(self, name: str, scorer: object) -> None:
        self.scorers[name] = scorer

    def register_scenario_template(self, template: dict) -> None:
        self.scenario_templates.append(template)

    def register_hook(self, event: str, callback: callable) -> None:
        if event not in self.hooks:
            self.hooks[event] = []
        self.hooks[event].append(callback)
