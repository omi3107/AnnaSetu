"""Load versioned config files (rules, weights, model IDs, thresholds).

Each file is `<name>.json` with a top-level object holding a non-empty string
`version` plus the config fields. Changing a rule is a data edit: bump the
version and every decision that uses it can record which version applied.
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType
from typing import Any

_NAME = re.compile(r"[a-z0-9_]+")


class ConfigError(Exception):
    """Base class for config loading failures."""


class ConfigNotFoundError(ConfigError):
    """The config file does not exist."""


class ConfigFormatError(ConfigError):
    """The config file exists but is not valid versioned config."""


@dataclass(frozen=True)
class VersionedConfig:
    name: str
    version: str
    data: Mapping[str, Any]


def load_config(name: str, *, config_dir: Path | None = None) -> VersionedConfig:
    """Read `<name>.json` from `config_dir` (default: this package's folder)."""
    if not _NAME.fullmatch(name):
        raise ConfigError(f"Invalid config name {name!r}: use lowercase letters, digits, _")

    base = config_dir if config_dir is not None else Path(str(files(__package__)))
    path = base / f"{name}.json"

    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigNotFoundError(f"Config file not found: {path}") from None

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        raise ConfigFormatError(f"{path}: invalid JSON ({e})") from None

    if not isinstance(raw, dict):
        raise ConfigFormatError(f"{path}: top level must be a JSON object")

    version = raw.pop("version", None)
    if not isinstance(version, str) or not version.strip():
        raise ConfigFormatError(f"{path}: 'version' must be a non-empty string")

    return VersionedConfig(name=name, version=version, data=MappingProxyType(raw))
