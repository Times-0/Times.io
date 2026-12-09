"""Trusted in-tree extension modules (explicit startup registration only).

Add new modules as Python packages/modules under this tree, then pass them
into :func:`timesio.domain.extensions.build_default_module_registry` via the
``modules=`` mapping — never by scanning the filesystem or importing user paths.
"""

from timesio.domain.extensions import (
    BuiltinCardJitsuMatchRulesModule,
    BuiltinChatCommandsModule,
    BuiltinFindFourMatchRulesModule,
    BuiltinMancalaMatchRulesModule,
    BuiltinMatchRulesModule,
    BuiltinModToolsModule,
    ExtensionError,
    ExtensionManifest,
    ExtensionModule,
    ModuleRegistry,
    build_default_module_registry,
)
from timesio.extensions.example_echo import EchoChatCommandModule

__all__ = [
    "BuiltinCardJitsuMatchRulesModule",
    "BuiltinChatCommandsModule",
    "BuiltinFindFourMatchRulesModule",
    "BuiltinMancalaMatchRulesModule",
    "BuiltinMatchRulesModule",
    "BuiltinModToolsModule",
    "EchoChatCommandModule",
    "ExtensionError",
    "ExtensionManifest",
    "ExtensionModule",
    "ModuleRegistry",
    "build_default_module_registry",
]
