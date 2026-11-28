# Configuration Loading and Validation

DevForge includes a dependency-free JSON configuration loader. A defaults
mapping acts as the configuration schema: it supplies fallback values,
defines allowed keys, and establishes expected value types.

## Quick start

Create a `settings.json` file:

```json
{
  "debug": true,
  "service": {
    "host": "127.0.0.1",
    "port": 8080
  },
  "request_timeout": 2.5
}
```

Load it from Python:

```python
from devforge import ConfigError, load_config

defaults = {
    "debug": False,
    "service": {"host": "localhost", "port": 8000},
    "request_timeout": 5.0,
}

try:
    settings = load_config("settings.json", defaults=defaults)
except ConfigError as error:
    print(f"Invalid application configuration: {error}")
else:
    print(settings["service"]["host"], settings["service"]["port"])
```

## Merge order

Values are combined in this order:

1. **Defaults** provide fallback values.
2. **JSON file** overrides supplied defaults.
3. **Environment variables** override both when an environment prefix is set.

Nested objects are merged recursively, so overriding one nested setting does
not discard its sibling defaults.

## Environment overrides

Pass an `env_prefix` to enable environment overrides. Double underscores
represent nested keys:

```python
settings = load_config(
    "settings.json",
    defaults=defaults,
    env_prefix="MY_APP",
)
```

Examples:

| Environment variable | Configuration path | Example value |
|---|---|---|
| `MY_APP__DEBUG` | `debug` | `true` |
| `MY_APP__SERVICE__HOST` | `service.host` | `api.internal` |
| `MY_APP__SERVICE__PORT` | `service.port` | `9000` |

Environment values are parsed as JSON values when possible. Use `true`,
`false`, `null`, or numbers without quotes to preserve their types. A value
that is not valid JSON is treated as a plain string. Environment key matching
is case-insensitive; the prefix itself must match exactly.

For deterministic tests, pass an explicit `environ` mapping instead of
modifying the process environment.

## Validation behavior

- The JSON file must contain an object at its root.
- Unknown keys are rejected, helping catch spelling mistakes.
- Values must match the type represented by their defaults. Booleans are not
  accepted as integers; integer values are converted to floats when the
  default is a float.
- Nested objects are validated recursively.
- A `None` default permits any JSON value for that setting.
- An empty list default accepts a JSON list without constraining its items.
- Invalid JSON, unreadable files, unknown environment paths, and type
  mismatches raise `ConfigError`.
- The supplied defaults are copied and are never modified.

## API

```python
load_config(
    path,
    *,
    defaults,
    env_prefix=None,
    environ=None,
)
```

The function returns a new dictionary. It uses only the Python standard
library and does not read environment variables unless `env_prefix` is
provided.

**Security note:** Do not commit passwords, API keys, or other secrets to a
configuration file. Keep secrets in an appropriate secret manager or
environment variables, and avoid logging their values.
