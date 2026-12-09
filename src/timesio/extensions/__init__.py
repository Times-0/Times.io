"""Trusted in-tree extension modules (explicit startup registration only).

Add new modules as Python packages/modules under this tree, then either:

* pass them into :func:`timesio.domain.extensions.build_default_module_registry`
  via the ``modules=`` mapping, or
* declare their **catalog key** in plugin config / ``PLUGIN_MODULES``

Never scan the filesystem or import user paths.
"""

from timesio.domain.extensions import (
    BuiltinCardJitsuFireMatchRulesModule,
    BuiltinCardJitsuMatchRulesModule,
    BuiltinCardJitsuWaterMatchRulesModule,
    BuiltinChatCommandsModule,
    BuiltinFindFourMatchRulesModule,
    BuiltinMancalaMatchRulesModule,
    BuiltinMatchRulesModule,
    BuiltinModToolsModule,
    BuiltinSledMatchRulesModule,
    BuiltinTreasureHuntMatchRulesModule,
    ExtensionError,
    ExtensionManifest,
    ExtensionModule,
    IsolatedMatchRules,
    ModuleRegistry,
    build_default_module_registry,
)
from timesio.extensions.catalog import (
    IN_TREE_MODULE_FACTORIES,
    create_in_tree_module,
    known_in_tree_module_keys,
    modules_from_plugin_config,
)
from timesio.extensions.example_echo import EchoChatCommandModule

__all__ = [
    "BuiltinCardJitsuFireMatchRulesModule",
    "BuiltinCardJitsuMatchRulesModule",
    "BuiltinCardJitsuWaterMatchRulesModule",
    "BuiltinChatCommandsModule",
    "BuiltinFindFourMatchRulesModule",
    "BuiltinMancalaMatchRulesModule",
    "BuiltinMatchRulesModule",
    "BuiltinModToolsModule",
    "BuiltinSledMatchRulesModule",
    "BuiltinTreasureHuntMatchRulesModule",
    "EchoChatCommandModule",
    "ExtensionError",
    "ExtensionManifest",
    "ExtensionModule",
    "IN_TREE_MODULE_FACTORIES",
    "IsolatedMatchRules",
    "ModuleRegistry",
    "build_default_module_registry",
    "create_in_tree_module",
    "known_in_tree_module_keys",
    "modules_from_plugin_config",
]
