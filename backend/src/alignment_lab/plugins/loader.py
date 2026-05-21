"""Plugin discovery and loading via Python entry points."""
import logging
from importlib.metadata import entry_points

from alignment_lab.plugins.base import AlignmentLabPlugin, PluginMetadata, PluginRegistry

logger = logging.getLogger(__name__)

# Singleton instances
_registry: PluginRegistry | None = None
_loaded_plugins: dict[str, AlignmentLabPlugin] = {}


def get_registry() -> PluginRegistry:
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry


def discover_plugins() -> list[PluginMetadata]:
    """Discover all available plugins from entry points without activating them."""
    discovered = []
    eps = entry_points()
    plugin_eps = eps.get("alignment_lab.plugins", []) if isinstance(eps, dict) else eps.select(group="alignment_lab.plugins")

    for ep in plugin_eps:
        try:
            plugin_cls = ep.load()
            if isinstance(plugin_cls, type) and issubclass(plugin_cls, AlignmentLabPlugin):
                instance = plugin_cls()
                meta = instance.get_metadata()
                discovered.append(meta)
            else:
                logger.warning(f"Plugin entry point {ep.name} is not an AlignmentLabPlugin subclass")
        except Exception as e:
            logger.warning(f"Failed to load plugin {ep.name}: {e}")

    return discovered


def load_plugin(name: str) -> AlignmentLabPlugin | None:
    """Load and activate a specific plugin by entry point name."""
    if name in _loaded_plugins:
        return _loaded_plugins[name]

    eps = entry_points()
    plugin_eps = eps.get("alignment_lab.plugins", []) if isinstance(eps, dict) else eps.select(group="alignment_lab.plugins")

    for ep in plugin_eps:
        if ep.name == name:
            try:
                plugin_cls = ep.load()
                instance = plugin_cls()
                registry = get_registry()
                instance.activate(registry)
                _loaded_plugins[name] = instance
                logger.info(f"Loaded plugin: {name}")
                return instance
            except Exception as e:
                logger.exception(f"Failed to activate plugin {name}: {e}")
                return None

    logger.warning(f"Plugin {name} not found in entry points")
    return None


def unload_plugin(name: str) -> bool:
    """Deactivate and unload a plugin."""
    plugin = _loaded_plugins.pop(name, None)
    if plugin:
        try:
            plugin.deactivate()
        except Exception as e:
            logger.warning(f"Error deactivating plugin {name}: {e}")
        return True
    return False


def load_all_plugins() -> int:
    """Discover and activate all available plugins. Returns count loaded."""
    count = 0
    eps = entry_points()
    plugin_eps = eps.get("alignment_lab.plugins", []) if isinstance(eps, dict) else eps.select(group="alignment_lab.plugins")

    for ep in plugin_eps:
        if load_plugin(ep.name):
            count += 1

    return count


def get_loaded_plugins() -> dict[str, PluginMetadata]:
    """Get metadata for all currently loaded plugins."""
    return {name: plugin.get_metadata() for name, plugin in _loaded_plugins.items()}


def apply_plugin_scorers() -> None:
    """Register all plugin-provided scorers with the CompositeScorer."""
    from alignment_lab.scoring.base import CompositeScorer

    registry = get_registry()
    if registry.scorers:
        # Create a default CompositeScorer and add plugin scorers
        composite = CompositeScorer()
        for name, scorer in registry.scorers.items():
            composite.register_scorer(name, scorer)
