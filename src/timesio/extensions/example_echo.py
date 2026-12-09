"""Example trusted in-tree chat-command extension (``!echo``).

This module is **not** loaded by default. Wire it explicitly at startup::

    from timesio.domain.extensions import build_default_module_registry
    from timesio.extensions.example_echo import EchoChatCommandModule

    registry = build_default_module_registry(
        commands=chat.commands,
        modules={"echo": EchoChatCommandModule()},
        freeze=True,
    )
"""

from __future__ import annotations

from dataclasses import dataclass

from timesio.domain.commands import ChatCommandContext, ChatCommandResult
from timesio.domain.extensions import ExtensionManifest, ModuleRegistry
from timesio.enums import ChatCommandStatus, ExtensionKind, ExtensionSource


@dataclass(slots=True)
class EchoChatCommandModule:
    """Trusted demo module: registers ``!echo`` onto the chat command registry."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.chat.command.echo",
            kind=ExtensionKind.CHAT_COMMAND,
            title="Echo chat command",
            version=1,
            description="Replies with the arguments after !echo (in-tree example).",
            source=ExtensionSource.IN_TREE,
            entry_key="echo",
        )

    def register(self, registry: ModuleRegistry) -> None:
        async def echo_command(ctx: ChatCommandContext) -> ChatCommandResult:
            text = " ".join(ctx.args).strip()
            reply = text if text else "(empty)"
            return ChatCommandResult(
                status=ChatCommandStatus.OK,
                name="echo",
                reply=reply,
            )

        registry.register_chat_command(
            "echo",
            echo_command,
            manifest=self.manifest,
        )


__all__ = ["EchoChatCommandModule"]
