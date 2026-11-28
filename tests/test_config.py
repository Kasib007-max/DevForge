"""Tests for DevForge configuration loading and validation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devforge.config import ConfigError, load_config


class LoadConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "config.json"
        self.defaults = {
            "debug": False,
            "retries": 3,
            "timeout": 2.5,
            "service": {"host": "localhost", "port": 8080},
            "tags": [],
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write_json(self, value: object) -> None:
        self.path.write_text(json.dumps(value), encoding="utf-8")

    def test_defaults_are_used_when_file_object_is_empty(self) -> None:
        self.write_json({})
        self.assertEqual(load_config(self.path, defaults=self.defaults), self.defaults)

    def test_file_values_override_defaults_recursively(self) -> None:
        self.write_json({"debug": True, "service": {"port": 9000}})
        result = load_config(self.path, defaults=self.defaults)
        self.assertTrue(result["debug"])
        self.assertEqual(result["service"], {"host": "localhost", "port": 9000})

    def test_integer_json_number_is_normalized_for_float_setting(self) -> None:
        self.write_json({"timeout": 4})
        result = load_config(self.path, defaults=self.defaults)
        self.assertEqual(result["timeout"], 4.0)
        self.assertIsInstance(result["timeout"], float)

    def test_environment_values_override_file_values(self) -> None:
        self.write_json({"service": {"port": 9000}})
        result = load_config(
            self.path,
            defaults=self.defaults,
            env_prefix="APP",
            environ={"APP__SERVICE__PORT": "9100", "APP__DEBUG": "true"},
        )
        self.assertEqual(result["service"]["port"], 9100)
        self.assertTrue(result["debug"])

    def test_environment_key_matching_is_case_insensitive(self) -> None:
        self.write_json({})
        result = load_config(
            self.path, defaults=self.defaults, env_prefix="APP",
            environ={"APP__SERVICE__HOST": "api.internal"},
        )
        self.assertEqual(result["service"]["host"], "api.internal")

    def test_environment_unparseable_value_remains_a_string(self) -> None:
        self.write_json({})
        result = load_config(
            self.path, defaults=self.defaults, env_prefix="APP",
            environ={"APP__SERVICE__HOST": "api.internal"},
        )
        self.assertEqual(result["service"]["host"], "api.internal")

    def test_defaults_are_not_mutated(self) -> None:
        self.write_json({"service": {"port": 9000}})
        original = json.loads(json.dumps(self.defaults))
        load_config(self.path, defaults=self.defaults)
        self.assertEqual(self.defaults, original)

    def test_rejects_invalid_json(self) -> None:
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "invalid JSON"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_non_object_root(self) -> None:
        self.write_json([1, 2, 3])
        with self.assertRaisesRegex(ConfigError, "root"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_unknown_file_keys(self) -> None:
        self.write_json({"unexpected": 1})
        with self.assertRaisesRegex(ConfigError, "unknown configuration key"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_file_type_mismatch(self) -> None:
        self.write_json({"retries": "three"})
        with self.assertRaisesRegex(ConfigError, "must be int"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_boolean_for_integer_setting(self) -> None:
        self.write_json({"retries": True})
        with self.assertRaisesRegex(ConfigError, "must be int"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_unknown_environment_key(self) -> None:
        self.write_json({})
        with self.assertRaisesRegex(ConfigError, "unknown key"):
            load_config(
                self.path, defaults=self.defaults, env_prefix="APP",
                environ={"APP__SERVCE__PORT": "9000"},
            )

    def test_rejects_conflicting_parent_and_child_environment_overrides(self) -> None:
        self.write_json({})
        with self.assertRaisesRegex(ConfigError, "conflict"):
            load_config(
                self.path, defaults=self.defaults, env_prefix="APP",
                environ={
                    "APP__SERVICE": "false",
                    "APP__SERVICE__PORT": "9000",
                },
            )

    def test_rejects_ambiguous_default_keys(self) -> None:
        self.write_json({})
        with self.assertRaisesRegex(ConfigError, "differ only by case"):
            load_config(self.path, defaults={"mode": "safe", "MODE": "fast"})

    def test_rejects_environment_type_mismatch(self) -> None:
        self.write_json({})
        with self.assertRaisesRegex(ConfigError, "must be int"):
            load_config(
                self.path, defaults=self.defaults, env_prefix="APP",
                environ={"APP__RETRIES": "many"},
            )

    def test_rejects_missing_file(self) -> None:
        with self.assertRaisesRegex(ConfigError, "could not read"):
            load_config(self.path, defaults=self.defaults)

    def test_rejects_blank_environment_prefix(self) -> None:
        self.write_json({})
        with self.assertRaisesRegex(ConfigError, "env_prefix"):
            load_config(self.path, defaults=self.defaults, env_prefix=" ")


if __name__ == "__main__":
    unittest.main()
