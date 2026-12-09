"""Allowlisted in-tree extension modules keyed for config enable/list.

Config refers to these keys only. There is **no** filesystem discovery and **no**
import of operator-supplied paths — marketplace / untrusted loaders stay deferred.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from timesio.domain.extensions import ExtensionModule
from timesio.domain.plugin_config import PluginConfig, PluginConfigError
from timesio.extensions.example_echo import EchoChatCommandModule

InTreeModuleFactory = Callable[[], ExtensionModule]

# Catalog keys are stable operator-facing ids (``PLUGIN_MODULES=echo``).
IN_TREE_MODULE_FACTORIES: Mapping[str, InTreeModuleFactory] = {
    "echo": EchoChatCommandModule,
}


def known_in_tree_module_keys() -> tuple[str, ...]:
    return tuple(sorted(IN_TREE_MODULE_FACTORIES))


def create_in_tree_module(key: str) -> ExtensionModule:
    """Instantiate one allowlisted module; unknown keys raise."""
    normalized = key.strip().lower()
    factory = IN_TREE_MODULE_FACTORIES.get(normalized)
    if factory is None:
        known = ", ".join(known_in_tree_module_keys()) or "(none)"
        raise PluginConfigError(f"unknown in-tree plugin module key {normalized!r}; known: {known}")
    return factory()


def modules_from_plugin_config(config: PluginConfig) -> dict[str, ExtensionModule]:
    """Materialize enabled catalog modules for :func:`build_default_module_registry`."""
    modules: dict[str, ExtensionModule] = {}
    for key in config.enabled_keys():
        modules[key] = create_in_tree_module(key)
    return modules


__all__ = [
    "IN_TREE_MODULE_FACTORIES",
    "InTreeModuleFactory",
    "create_in_tree_module",
    "known_in_tree_module_keys",
    "modules_from_plugin_config",
]
