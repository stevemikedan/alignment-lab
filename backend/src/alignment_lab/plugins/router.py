"""Plugin management REST API."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.db.models import Plugin
from alignment_lab.db.session import get_db
from alignment_lab.plugins import loader

router = APIRouter()


@router.get("/")
async def list_plugins(db: AsyncSession = Depends(get_db)):
    """List all plugins: both DB-registered and entry-point discovered."""
    # Get DB registered plugins
    result = await db.execute(select(Plugin).order_by(Plugin.name))
    db_plugins = list(result.scalars().all())

    # Discover available plugins from entry points
    try:
        discovered = loader.discover_plugins()
    except Exception:
        discovered = []

    # Get currently loaded plugins
    loaded = loader.get_loaded_plugins()

    return {
        "registered": [
            {
                "id": str(p.id),
                "name": p.name,
                "version": p.version,
                "entry_point": p.entry_point,
                "is_active": p.is_active,
                "loaded": p.name in loaded,
            }
            for p in db_plugins
        ],
        "discovered": [
            {
                "name": m.name,
                "version": m.version,
                "description": m.description,
                "author": m.author,
                "domains": m.domains,
                "scorer_types": m.scorer_types,
            }
            for m in discovered
        ],
        "loaded_count": len(loaded),
    }


@router.post("/{plugin_name}/activate")
async def activate_plugin(plugin_name: str):
    """Activate a plugin by name."""
    plugin = loader.load_plugin(plugin_name)
    if plugin:
        meta = plugin.get_metadata()
        return {"status": "activated", "name": meta.name, "version": meta.version}
    return {"status": "error", "message": f"Plugin '{plugin_name}' not found or failed to load"}


@router.post("/{plugin_name}/deactivate")
async def deactivate_plugin(plugin_name: str):
    """Deactivate a loaded plugin."""
    if loader.unload_plugin(plugin_name):
        return {"status": "deactivated", "name": plugin_name}
    return {"status": "error", "message": f"Plugin '{plugin_name}' not loaded"}


@router.get("/registry")
async def get_registry():
    """Get the current plugin registry state (scorers, templates, hooks)."""
    registry = loader.get_registry()
    return {
        "scorers": list(registry.scorers.keys()),
        "scenario_templates": len(registry.scenario_templates),
        "hooks": {k: len(v) for k, v in registry.hooks.items()},
    }
