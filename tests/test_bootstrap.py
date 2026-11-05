"""Run with: python -m unittest discover -s tests -v.

All integration tests install into temporary homes; no current-user settings,
network calls, live plugins, or credentials are involved.
"""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def load_bootstrap(path: Path):
    spec = importlib.util.spec_from_file_location("agent_setup_bootstrap_fixture", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class BootstrapIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        shutil.copy2(ROOT / "bootstrap.py", self.repo / "bootstrap.py")
        self.home = self.base / "new-home"
        self.bundle = self.repo / "bundle" / "home"
        write_json(self.repo / "manifests" / "plugins.json", [])
        write_json(self.repo / "manifests" / "export.json", {"source": "test fixture"})
        write_json(self.repo / "manifests" / "mcps.json", [
            {"host": "claude", "name": "fixture-remote", "classification": "portable",
             "source": "test", "required_env": [],
             "config": {"type": "http", "url": "https://example.invalid/mcp"}},
            {"host": "codex", "name": "fixture-remote", "classification": "portable",
             "source": "test", "required_env": [],
             "config": {"url": "https://example.invalid/mcp"}},
        ])
        write_json(self.bundle / ".claude" / "settings.json", {
            "theme": "dark", "env": {"KEEP_EXISTING": "imported"},
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "missing-pc-tool"}]}]},
        })
        write_text(self.bundle / ".claude" / "CLAUDE.md", "Use __AGENT_HOME__/notes and __REPO_ROOT__/docs.\n")
        write_text(self.bundle / ".codex" / "config.toml", 'model_reasoning_effort = "high"\n[features]\nmulti_agent = true\n')
        write_text(self.bundle / ".agents" / "skills" / "fixture-skill" / "SKILL.md",
                   "---\nname: fixture-skill\ndescription: A self-contained test skill.\n---\nUse this test.\n")
        write_json(self.repo / "bundle" / "config" / "claude-mcp.json", {"mcpServers": {
            "fixture-remote": {"type": "http", "url": "https://example.invalid/mcp"}
        }})

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args, expect=0, env_override=None):
        env = dict(os.environ)
        env.update(env_override or {})
        result = subprocess.run(
            [sys.executable, str(self.repo / "bootstrap.py"), *map(str, args)],
            cwd=self.repo, capture_output=True, text=True, timeout=60, env=env,
        )
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def install(self, *args):
        return self.run_cli("install", "--target", "all", "--home", self.home, *args)

    def backup_manifests(self):
        return sorted((self.home / ".agent-kit" / "backups").glob("*/manifest.json"))

    def test_dry_run_writes_nothing_to_target(self):
        self.install("--dry-run")
        self.assertFalse(self.home.exists(), "A dry run must not create the target home")

    def test_install_merges_and_remaps_without_discarding_existing_settings(self):
        write_json(self.home / ".claude" / "settings.json", {"theme": "light", "editorMode": "vim"})
        write_text(self.home / ".codex" / "config.toml", 'model = "existing-model"\n[features]\nexisting_feature = true\n')
        self.install()
        settings = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["editorMode"], "vim")
        config = tomllib.loads((self.home / ".codex" / "config.toml").read_text())
        self.assertEqual(config["model"], "existing-model")
        self.assertEqual(config["model_reasoning_effort"], "high")
        self.assertTrue(config["features"]["existing_feature"])
        self.assertTrue(config["features"]["multi_agent"])
        instructions = (self.home / ".claude" / "CLAUDE.md").read_text()
        self.assertNotIn("__AGENT_HOME__", instructions)
        self.assertNotIn("__REPO_ROOT__", instructions)
        self.assertIn(self.home.as_posix(), instructions.replace("\\", "/"))

    def test_existing_auth_and_mcp_credentials_survive_merge(self):
        original = {
            "oauthAccount": {"emailAddress": "fixture@example.invalid", "accountUuid": "fixture-account"},
            "projects": {"existing-project": {"hasTrustDialogAccepted": True}},
            "mcpServers": {"fixture-remote": {"url": "https://old.invalid/mcp", "env": {"FIXTURE_API_KEY": "existing-test-secret"}}},
        }
        write_json(self.home / ".claude.json", original)
        self.install()
        actual = json.loads((self.home / ".claude.json").read_text())
        self.assertEqual(actual["oauthAccount"], original["oauthAccount"])
        self.assertEqual(actual["projects"], original["projects"])
        self.assertEqual(actual["mcpServers"]["fixture-remote"]["env"]["FIXTURE_API_KEY"], "existing-test-secret")

    def test_pc_hooks_not_activated_by_default_and_existing_hooks_preserved(self):
        existing_hooks = {"Stop": [{"hooks": [{"type": "command", "command": "existing-local-hook"}]}]}
        write_json(self.home / ".claude" / "settings.json", {"hooks": existing_hooks})
        self.install()
        installed = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertEqual(installed["hooks"], existing_hooks)

    def test_repeat_install_is_content_idempotent(self):
        self.install()
        paths = [self.home / ".claude" / "settings.json", self.home / ".codex" / "config.toml",
                 self.home / ".claude.json", self.home / ".agents" / "skills" / "fixture-skill" / "SKILL.md"]
        before = {p: p.read_bytes() for p in paths}
        backup_count = len(self.backup_manifests())
        self.install()
        self.assertEqual(before, {p: p.read_bytes() for p in paths})
        self.assertEqual(len(self.backup_manifests()), backup_count, "No changed files means no new backup")

    def test_bundled_model_catalog_is_retained_on_first_install(self):
        config = self.bundle / ".codex" / "config.toml"
        config.write_text('model_catalog_json = "__AGENT_HOME__/.codex/openai-subscription-models.json"\n' + config.read_text(), encoding="utf-8")
        write_json(self.bundle / ".codex" / "openai-subscription-models.json", {"models": []})
        self.install()
        installed = self.home / ".codex" / "config.toml"
        parsed = tomllib.loads(installed.read_text())
        self.assertEqual(parsed["model_catalog_json"], (self.home / ".codex" / "openai-subscription-models.json").as_posix())
        first_bytes = installed.read_bytes()
        result = self.install()
        self.assertEqual(installed.read_bytes(), first_bytes)
        self.assertEqual(json.loads(result.stdout)["changed_files"], 0)

    def test_restore_recovers_exact_bytes_and_removes_created_files(self):
        config = self.home / ".claude" / "settings.json"
        config.parent.mkdir(parents=True)
        original_bytes = b'{ "theme": "light", "custom": true }\n'
        config.write_bytes(original_bytes)
        self.install()
        backups = self.backup_manifests()
        self.assertEqual(len(backups), 1)
        self.run_cli("restore", backups[0].parent, "--home", self.home)
        self.assertEqual(config.read_bytes(), original_bytes)
        self.assertFalse((self.home / ".claude" / "CLAUDE.md").exists())
        self.assertFalse((self.home / ".codex" / "config.toml").exists())

    def test_unresolved_codex_secret_not_activated(self):
        mcps_path = self.repo / "manifests" / "mcps.json"
        mcps = json.loads(mcps_path.read_text())
        mcps.append({"host": "codex", "name": "needs-secret", "classification": "portable", "source": "test",
                     "required_env": ["AGENT_KIT_TEST_MISSING_SECRET_6142"],
                     "config": {"url": "https://example.invalid/${AGENT_KIT_TEST_MISSING_SECRET_6142}"}})
        write_json(mcps_path, mcps)
        self.install()
        installed = tomllib.loads((self.home / ".codex" / "config.toml").read_text())
        self.assertNotIn("needs-secret", installed.get("mcp_servers", {}))
        self.assertNotIn("${AGENT_KIT_TEST_MISSING_SECRET_6142}", (self.home / ".codex" / "config.toml").read_text())

    def test_restore_rejects_parent_path_escape(self):
        outside = self.base / "do-not-delete.txt"
        outside.write_text("untouched", encoding="utf-8")
        backup = self.home / ".agent-kit" / "backups" / "crafted"
        write_json(backup / "manifest.json", {"home": str(self.home), "entries": [
            {"path": "../do-not-delete.txt", "existed": False, "backup": None}
        ]})
        self.run_cli("restore", backup, "--home", self.home, expect=1)
        self.assertEqual(outside.read_text(), "untouched")

    def test_restore_rejects_symlink_escape(self):
        outside_dir = self.base / "outside"
        outside_dir.mkdir()
        outside_file = outside_dir / "do-not-delete.txt"
        outside_file.write_text("untouched", encoding="utf-8")
        self.home.mkdir()
        try:
            (self.home / "escaped-link").symlink_to(outside_dir, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Creating symlinks requires unsupported privileges on this platform")
        backup = self.home / ".agent-kit" / "backups" / "crafted"
        write_json(backup / "manifest.json", {"home": str(self.home), "entries": [
            {"path": "escaped-link/do-not-delete.txt", "existed": False, "backup": None}
        ]})
        self.run_cli("restore", backup, "--home", self.home, expect=1)
        self.assertEqual(outside_file.read_text(), "untouched")

    def test_claude_keeps_env_references_without_writing_secret_values(self):
        variable = "AGENT_KIT_FIXTURE_API_KEY"
        mcps_path = self.repo / "manifests" / "mcps.json"
        mcps = json.loads(mcps_path.read_text())
        mcps.append({"host": "claude", "name": "env-auth", "classification": "portable", "source": "test",
                     "required_env": [variable], "config": {"type": "http", "url": "https://example.invalid/auth",
                     "headers": {"Authorization": "Bearer ${" + variable + "}"},
                     "env": {variable: "${" + variable + "}"}}})
        write_json(mcps_path, mcps)
        self.run_cli("install", "--target", "all", "--home", self.home,
                     env_override={variable: "fixture-secret-should-never-be-written"})
        text = (self.home / ".claude.json").read_text()
        installed = json.loads(text)["mcpServers"]["env-auth"]
        self.assertEqual(installed["env"][variable], "${" + variable + "}")
        self.assertEqual(installed["headers"]["Authorization"], "Bearer ${" + variable + "}")
        self.assertNotIn("fixture-secret-should-never-be-written", text)

    def test_codex_maps_bearer_header_to_environment_variable_reference(self):
        variable = "AGENT_KIT_FIXTURE_TOKEN"
        mcps_path = self.repo / "manifests" / "mcps.json"
        mcps = json.loads(mcps_path.read_text())
        mcps.append({"host": "codex", "name": "env-auth", "classification": "portable", "source": "test",
                     "required_env": [variable], "config": {"url": "https://example.invalid/auth",
                     "headers": {"Authorization": "Bearer ${" + variable + "}"}}})
        write_json(mcps_path, mcps)
        self.run_cli("install", "--target", "all", "--home", self.home,
                     env_override={variable: "fixture-secret-should-never-be-written"})
        text = (self.home / ".codex" / "config.toml").read_text()
        installed = tomllib.loads(text)["mcp_servers"]["env-auth"]
        self.assertEqual(installed["bearer_token_env_var"], variable)
        self.assertNotIn("${", json.dumps(installed))
        self.assertNotIn("fixture-secret-should-never-be-written", text)

    def test_doctor_detects_modified_and_missing_snapshot(self):
        tracked = self.bundle / ".claude" / "CLAUDE.md"
        original = tracked.read_bytes()
        path = tracked.relative_to(self.repo).as_posix()
        write_json(self.repo / "manifests" / "checksums.json", {
            path: {"sha256": hashlib.sha256(original).hexdigest(), "bytes": len(original)}
        })
        self.run_cli("doctor", "--home", self.home)
        tracked.write_bytes(original + b"changed\n")
        result = self.run_cli("doctor", "--home", self.home, expect=1)
        self.assertIn(path, result.stdout)
        tracked.unlink()
        result = self.run_cli("doctor", "--home", self.home, expect=1)
        self.assertIn(path, result.stdout)

    def test_restore_interrupted_install_uses_journal_and_ignores_partial_record(self):
        module = load_bootstrap(self.repo / "bootstrap.py")
        original = b'original settings with exact whitespace\n'
        target = self.home / ".claude" / "settings.json"
        target.parent.mkdir(parents=True)
        target.write_bytes(original)
        writer = module.Writer(self.home)
        writer.write(Path(".claude/settings.json"), b'{"changed": true}\n')
        writer.journal.close()
        writer.journal = None
        self.assertFalse((writer.backup / "manifest.json").exists())
        with (writer.backup / "journal.jsonl").open("a", encoding="utf-8") as journal:
            journal.write('{"path": "partial-uncommitted')
        self.run_cli("restore", writer.backup, "--home", self.home)
        self.assertEqual(target.read_bytes(), original)

    def test_disabled_codex_skill_remains_in_native_location_only(self):
        write_text(self.bundle / ".codex" / "skills" / "fixture-disabled" / "SKILL.md",
                   "---\nname: fixture-disabled\ndescription: Disabled test skill.\n---\nDo not activate.\n")
        with (self.bundle / ".codex" / "config.toml").open("a", encoding="utf-8") as config:
            config.write('\n[[skills.config]]\npath = "__AGENT_HOME__/.codex/skills/fixture-disabled"\nenabled = false\n')
        self.install()
        self.assertTrue((self.home / ".codex" / "skills" / "fixture-disabled" / "SKILL.md").is_file())
        self.assertFalse((self.home / ".agents" / "skills" / "fixture-disabled").exists())
        config = tomllib.loads((self.home / ".codex" / "config.toml").read_text())
        self.assertFalse(config["skills"]["config"][0]["enabled"])
        index = json.loads((self.home / ".agent-kit" / "skills-index.json").read_text())
        self.assertTrue(any(item.get("disabled") and "fixture-disabled" in item["source"] for item in index))

    def test_local_codex_plugin_catalog_and_disabled_state_use_restored_id(self):
        module = load_bootstrap(self.repo / "bootstrap.py")
        snapshot = "bundle/plugins/codex/fixture-local"
        write_json(self.repo / snapshot / ".codex-plugin" / "plugin.json", {"name": "fixture-local"})
        entries = [{"host": "codex", "id": "fixture-local@source-market", "name": "fixture-local",
                    "marketplace": "source-market", "source": None, "snapshot": snapshot,
                    "enabled": False, "host_managed": False}]
        writes = {}
        writer = SimpleNamespace(home=self.home, dry_run=False,
                                 write=lambda path, contents: writes.__setitem__(Path(path).as_posix(), contents))
        args = SimpleNamespace(target="codex")
        with mock.patch.object(module.shutil, "which", return_value="fixture-codex"), \
             mock.patch.object(module.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            results = module.restore_plugins(entries, args, writer)
        market = "agent-kit-codex-source-market"
        restored_id = "fixture-local@" + market
        catalog_path = ".agent-kit/plugin-marketplaces/" + market + "/.agents/plugins/marketplace.json"
        catalog = json.loads(writes[catalog_path])
        self.assertEqual(catalog["plugins"][0]["source"], {"source": "local", "path": "./plugins/fixture-local"})
        self.assertEqual(results[0]["installed_id"], restored_id)
        config = tomllib.loads(writes[".codex/config.toml"].decode())
        self.assertFalse(config["plugins"][restored_id]["enabled"])
        self.assertTrue(any(call.args[0][1:] == ["plugin", "add", restored_id, "--json"] for call in run.call_args_list))

    def test_standalone_plugin_restore_creates_host_home_before_cli(self):
        module = load_bootstrap(self.repo / "bootstrap.py")
        entries = [{"host": "codex", "id": "fixture@market", "name": "fixture", "marketplace": "market",
                    "source": "example/market", "snapshot": None, "enabled": True, "host_managed": False}]
        writer = SimpleNamespace(home=self.home, dry_run=False, write=lambda *args: None)
        def run_cli(command, **kwargs):
            self.assertTrue(Path(kwargs["env"]["CODEX_HOME"]).is_dir())
            return SimpleNamespace(returncode=0)
        with mock.patch.object(module.shutil, "which", return_value="fixture-codex"), \
             mock.patch.object(module.subprocess, "run", side_effect=run_cli):
            results = module.restore_plugins(entries, SimpleNamespace(target="codex"), writer)
        self.assertEqual(results[0]["status"], "Installed via host CLI")


class BootstrapFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("agent_setup_bootstrap_under_test", ROOT / "bootstrap.py")
        cls.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.module
        spec.loader.exec_module(cls.module)

    def test_toml_serializer_preserves_nested_types_and_quoted_keys(self):
        expected = {"enabled": True, "count": 7, "timeout": 1.5, "name": "quote\" slash\\ newline\n",
                    "items": ["a", "b"], "plugins": {"name@marketplace": {"enabled": False}},
                    "skills": {"config": [{"path": "a", "enabled": True}, {"path": "b", "enabled": False}]}}
        self.assertEqual(tomllib.loads(self.module.toml_dump(expected)), expected)


if __name__ == "__main__":
    unittest.main()
