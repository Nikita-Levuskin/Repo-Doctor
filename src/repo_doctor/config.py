"""Configuration loading and validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from repo_doctor.models import RepoDoctorConfig

CONFIG_FILENAMES = (".repo-doctor.yaml", ".repo-doctor.yml", ".repo-doctor.json")


class ConfigError(ValueError):
    """A human-readable configuration error."""


def discover_config(root: Path) -> Path | None:
    """Find one conventional Repo Doctor configuration in a repository root."""

    # Discovery is confined to conventional names directly under the chosen root.
    # Reject ambiguity rather than let filename order silently select a policy.
    candidates = [root / name for name in CONFIG_FILENAMES if (root / name).is_file()]
    if len(candidates) > 1:
        names = ", ".join(path.name for path in candidates)
        raise ConfigError(f"Multiple configuration files found: {names}")
    return candidates[0] if candidates else None


def load_config(path: Path | None, *, root: Path | None = None) -> RepoDoctorConfig:
    """Load explicit or discovered YAML/JSON configuration, otherwise use defaults."""

    # An explicit path takes precedence and may be outside the audited repository.
    # With neither an explicit nor discovered file, construct fresh model defaults.
    if path is None:
        path = discover_config(root) if root is not None else None
        if path is None:
            return RepoDoctorConfig()
    if not path.is_file():
        raise ConfigError(f"Configuration file does not exist: {path}")
    try:
        raw: Any
        with path.open("r", encoding="utf-8") as stream:
            # Select the parser by extension; do not guess a different format on failure.
            # safe_load avoids constructing arbitrary Python objects from YAML tags.
            if path.suffix.lower() == ".json":
                raw = json.load(stream)
            elif path.suffix.lower() in {".yaml", ".yml"}:
                raw = yaml.safe_load(stream)
            else:
                raise ConfigError("Configuration extension must be .yaml, .yml or .json")
        # Empty YAML and JSON null both select the default object representation.
        # Reject other non-object roots before asking the model to validate fields.
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise ConfigError("Configuration root must be an object")
        # Models own field constraints and the ban on unknown configuration keys.
        # Rule IDs are checked against the registry by scanning or config validation.
        # Type coercion remains possible; global strict validation is not enabled here.
        return RepoDoctorConfig.model_validate(raw)
    except (OSError, json.JSONDecodeError, yaml.YAMLError, ValidationError) as exc:
        # Give command and GUI callers one error category while retaining its cause.
        # Validation details may contain input fragments, so configs must not hold secrets.
        raise ConfigError(f"Invalid configuration: {exc}") from exc
