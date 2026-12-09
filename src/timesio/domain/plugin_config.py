"""Config-defined enable/list of trusted in-tree extension modules.

Operators declare modules by **catalog key** (never by filesystem path). Loading
resolves keys through :mod:`timesio.extensions.catalog` — untrusted path import
and marketplace loaders stay deferred.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.errors import DomainError


class PluginConfigError(DomainError):
    """Invalid plugin config file, unknown catalog key, or bad shape."""


class PluginModuleSpec(BaseModel):
    """One config row: enable an in-tree catalog module by key."""

    model_config = ConfigDict(frozen=True)

    key: str = Field(min_length=1, max_length=64)
    enabled: bool = True

    @field_validator("key")
    @classmethod
    def _normalize_key(cls, value: str) -> str:
        text = value.strip().lower()
        if not text:
            raise ValueError("module key must be non-empty")
        if "/" in text or "\\" in text or ".." in text:
            raise ValueError("module key must be a catalog id, not a path")
        return text


class PluginConfig(BaseModel):
    """Pydantic boundary for config-defined in-tree extension enablement."""

    model_config = ConfigDict(frozen=True)

    modules: tuple[PluginModuleSpec, ...] = ()

    def enabled_keys(self) -> tuple[str, ...]:
        """Stable unique keys with ``enabled=True`` (first occurrence wins)."""
        seen: set[str] = set()
        ordered: list[str] = []
        for spec in self.modules:
            if not spec.enabled or spec.key in seen:
                continue
            seen.add(spec.key)
            ordered.append(spec.key)
        return tuple(ordered)

    def merge(self, other: PluginConfig) -> PluginConfig:
        """Combine specs; later entries override same-key enable flags."""
        by_key: dict[str, PluginModuleSpec] = {m.key: m for m in self.modules}
        for spec in other.modules:
            by_key[spec.key] = spec
        return PluginConfig(modules=tuple(by_key.values()))


def plugin_config_from_keys(keys: Iterable[str], *, enabled: bool = True) -> PluginConfig:
    """Build a config from a comma-list / sequence of catalog keys."""
    specs: list[PluginModuleSpec] = []
    seen: set[str] = set()
    for raw in keys:
        key = raw.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        specs.append(PluginModuleSpec(key=key, enabled=enabled))
    return PluginConfig(modules=tuple(specs))


def parse_plugin_modules_csv(value: str) -> PluginConfig:
    """Parse ``PLUGIN_MODULES`` env / settings CSV (``echo`` or ``echo,other``)."""
    parts = [part for part in value.split(",") if part.strip()]
    return plugin_config_from_keys(parts)


def _coerce_module_rows(raw: Any) -> list[PluginModuleSpec]:
    if raw is None:
        return []
    if isinstance(raw, Mapping) and "modules" in raw and len(raw) == 1:
        return _coerce_module_rows(raw["modules"])
    if isinstance(raw, str):
        return list(parse_plugin_modules_csv(raw).modules)
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes, bytearray)):
        specs: list[PluginModuleSpec] = []
        for item in raw:
            if isinstance(item, str):
                specs.append(PluginModuleSpec(key=item, enabled=True))
            elif isinstance(item, Mapping):
                specs.append(PluginModuleSpec.model_validate(item))
            else:
                raise PluginConfigError(
                    f"plugin module entry must be str or mapping, got {type(item)!r}"
                )
        return specs
    raise PluginConfigError(f"plugin modules must be a list or CSV string, got {type(raw)!r}")


def plugin_config_from_mapping(data: Mapping[str, Any]) -> PluginConfig:
    """Validate a decoded TOML/YAML/JSON mapping into :class:`PluginConfig`."""
    if "modules" not in data and "plugins" in data:
        # Allow ``[plugins] modules = […]`` style nesting.
        nested = data["plugins"]
        if isinstance(nested, Mapping):
            return plugin_config_from_mapping(dict(nested))
    modules = _coerce_module_rows(data.get("modules", ()))
    return PluginConfig(modules=tuple(modules))


def load_plugin_config_file(path: str | Path) -> PluginConfig:
    """Load plugin enable/list from a TOML file (``.toml``).

    YAML (``.yaml`` / ``.yml``) is accepted when PyYAML is installed; otherwise
    raise :class:`PluginConfigError`. Untrusted path **import** of extension
    code is never performed here — only config parsing.
    """
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise PluginConfigError(f"plugin config file not found: {file_path}")
    suffix = file_path.suffix.lower()
    text = file_path.read_bytes()
    if suffix == ".toml":
        try:
            data = tomllib.loads(text.decode("utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise PluginConfigError(f"invalid plugin TOML: {file_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise PluginConfigError(f"plugin TOML root must be a table: {file_path}")
        return plugin_config_from_mapping(data)
    if suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped]
        except ImportError as exc:  # pragma: no cover - optional extra
            raise PluginConfigError(
                "YAML plugin config requires PyYAML; use TOML or install pyyaml"
            ) from exc
        loaded = yaml.safe_load(text)
        if loaded is None:
            return PluginConfig()
        if not isinstance(loaded, dict):
            raise PluginConfigError(f"plugin YAML root must be a mapping: {file_path}")
        return plugin_config_from_mapping(loaded)
    raise PluginConfigError(
        f"unsupported plugin config format {suffix!r} (use .toml or .yaml): {file_path}"
    )


def resolve_plugin_config(
    *,
    path: str | Path | None = None,
    modules_csv: str = "",
) -> PluginConfig:
    """Merge optional file config with CSV/env keys (CSV overrides same keys)."""
    config = PluginConfig()
    if path is not None and str(path).strip():
        config = config.merge(load_plugin_config_file(path))
    csv = modules_csv.strip()
    if csv:
        config = config.merge(parse_plugin_modules_csv(csv))
    return config


__all__ = [
    "PluginConfig",
    "PluginConfigError",
    "PluginModuleSpec",
    "load_plugin_config_file",
    "parse_plugin_modules_csv",
    "plugin_config_from_keys",
    "plugin_config_from_mapping",
    "resolve_plugin_config",
]
