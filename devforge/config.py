"""Load and validate JSON configuration with environment overrides."""

from __future__ import annotations

import copy
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a configuration file or override is invalid."""


def _validate_default_value(value: Any, *, path: str) -> None:
    """Validate one value in the defaults schema."""
    if isinstance(value, Mapping):
        _validate_defaults(value, prefix=path)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _validate_default_value(item, path=f"{path}[{index}]")
    elif value is not None and type(value) not in (bool, int, float, str):
        raise ConfigError(f"{path} has an unsupported default value")


def _validate_defaults(
    defaults: Mapping[str, Any], *, prefix: str = "defaults"
) -> None:
    """Ensure the schema uses unambiguous, JSON-compatible values."""
    seen: set[str] = set()
    for key, value in defaults.items():
        if not isinstance(key, str):
            raise ConfigError(f"{prefix} keys must be strings")
        normalized = key.casefold()
        if normalized in seen:
            raise ConfigError(f"{prefix} contains keys that differ only by case")
        seen.add(normalized)
        _validate_default_value(value, path=f"{prefix}.{key}")


def _type_matches(value: Any, expected: Any) -> bool:
    """Check a value against the type represented by a default value."""
    if expected is None:
        return True
    if isinstance(expected, bool):
        return isinstance(value, bool)
    if isinstance(expected, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(expected, float):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if isinstance(expected, str):
        return isinstance(value, str)
    if isinstance(expected, list):
        if not isinstance(value, list):
            return False
        if expected:
            sample = expected[0]
            return all(_type_matches(item, sample) for item in value)
        return True
    return isinstance(value, type(expected))


def _merge_mapping(
    defaults: Mapping[str, Any],
    overrides: Mapping[str, Any],
    *,
    source: str,
    prefix: str = "",
) -> dict[str, Any]:
    """Merge known keys, recursively validating values against defaults."""
    merged = copy.deepcopy(dict(defaults))
    for key, value in overrides.items():
        if not isinstance(key, str):
            raise ConfigError(f"{source}: configuration keys must be strings")
        location = f"{prefix}.{key}" if prefix else key
        if key not in defaults:
            raise ConfigError(f"{source}: unknown configuration key {location!r}")

        expected = defaults[key]
        if isinstance(expected, Mapping):
            if not isinstance(value, Mapping):
                raise ConfigError(f"{source}: {location!r} must be an object")
            merged[key] = _merge_mapping(
                expected, value, source=source, prefix=location
            )
        else:
            if not _type_matches(value, expected):
                expected_name = type(expected).__name__
                raise ConfigError(
                    f"{source}: {location!r} must be {expected_name}, "
                    f"not {type(value).__name__}"
                )
            if (
                isinstance(expected, float)
                and isinstance(value, int)
                and not isinstance(value, bool)
            ):
                value = float(value)
            merged[key] = copy.deepcopy(value)
    return merged


def _environment_overrides(
    defaults: Mapping[str, Any],
    *,
    prefix: str,
    environ: Mapping[str, str],
) -> dict[str, Any]:
    """Convert PREFIX__SECTION__KEY variables into nested overrides."""
    marker = f"{prefix}__"
    result: dict[str, Any] = {}

    for variable, raw_value in environ.items():
        if not variable.startswith(marker):
            continue
        parts = variable[len(marker) :].split("__")
        if any(not part for part in parts):
            raise ConfigError(f"environment variable {variable!r} has an empty key")

        current_defaults: Mapping[str, Any] = defaults
        current_result = result
        for position, part in enumerate(parts):
            matching_key = next(
                (
                    key
                    for key in current_defaults
                    if key.casefold() == part.casefold()
                ),
                None,
            )
            if matching_key is None:
                dotted = ".".join(parts[: position + 1])
                raise ConfigError(
                    f"environment variable {variable!r} targets unknown key {dotted!r}"
                )

            is_last = position == len(parts) - 1
            if is_last:
                if isinstance(current_result.get(matching_key), dict):
                    raise ConfigError(
                        f"environment variables conflict at key {matching_key!r}"
                    )
                try:
                    parsed_value = json.loads(raw_value)
                except json.JSONDecodeError:
                    parsed_value = raw_value
                current_result[matching_key] = parsed_value
                continue

            existing_override = current_result.get(matching_key)
            if (
                matching_key in current_result
                and not isinstance(existing_override, dict)
            ):
                raise ConfigError(
                    f"environment variables conflict at key {matching_key!r}"
                )
            nested_defaults = current_defaults[matching_key]
            if not isinstance(nested_defaults, Mapping):
                dotted = ".".join(parts[: position + 1])
                raise ConfigError(
                    f"environment variable {variable!r} traverses non-object key {dotted!r}"
                )
            current_defaults = nested_defaults
            current_result = current_result.setdefault(matching_key, {})

    return result


def load_config(
    path: str | os.PathLike[str],
    *,
    defaults: Mapping[str, Any],
    env_prefix: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Load JSON configuration, validate it, then apply environment overrides.

    Values are merged in this order: ``defaults < JSON file < environment``.
    The defaults define the allowed keys and expected value types. Nested
    objects are merged recursively; unknown keys and type mismatches raise
    :class:`ConfigError` rather than being silently ignored.

    Environment variables use double underscores for nesting, for example
    ``APP__DATABASE__PORT=5432``. Values are parsed as JSON scalars when
    possible, so ``true``, ``null`` and numbers retain their types. Pass
    ``environ`` to provide a test mapping; otherwise ``os.environ`` is used.
    The supplied defaults are never mutated.
    """
    if not isinstance(defaults, Mapping):
        raise ConfigError("defaults must be a mapping")
    _validate_defaults(defaults)
    if env_prefix is not None and (
        not isinstance(env_prefix, str) or not env_prefix.strip()
    ):
        raise ConfigError("env_prefix must be a non-empty string when provided")
    if env_prefix is not None:
        env_prefix = env_prefix.strip()

    try:
        config_path = Path(path)
        raw_text = config_path.read_text(encoding="utf-8")
    except (OSError, TypeError, ValueError) as exc:
        raise ConfigError(f"could not read configuration file {path!r}: {exc}") from exc

    try:
        file_data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"invalid JSON in {str(config_path)!r} at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc

    if not isinstance(file_data, Mapping):
        raise ConfigError("configuration file must contain a JSON object at its root")

    merged = _merge_mapping(defaults, file_data, source="configuration file")
    if env_prefix is not None:
        environment = os.environ if environ is None else environ
        overrides = _environment_overrides(
            defaults, prefix=env_prefix, environ=environment
        )
        merged = _merge_mapping(
            merged, overrides, source="environment variables"
        )
    return merged
