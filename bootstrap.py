#!/usr/bin/env python3
"""Install the exported agent setup without copying account credentials."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import ntpath
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parent
SECRET = re.compile(r"(?:password|passwd|secret|credential|authorization|api[_-]?key|access[_-]?token|refresh[_-]?token|bearer[_-]?token$)", re.I)
BLOCKED = {"auth.json", ".credentials.json", ".env", "history.jsonl", "credentials.json"}
HOME_ROOTS = {".claude", ".codex", ".agents", ".orca", "tools"}


def env_reference(value):
    return isinstance(value, str) and bool(re.fullmatch(r"(?:Bearer )?\$\{[A-Z][A-Z0-9_]*\}", value))


def load_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def deep_merge(existing, incoming):
    """Merge configuration without replacing stored credentials."""
    if not isinstance(existing, dict) or not isinstance(incoming, dict):
        return incoming
    out = dict(existing)
    for key, value in incoming.items():
        if key == "env_http_headers" and isinstance(value, dict):
            out[key] = {**out.get(key, {}), **{k: v for k, v in value.items() if isinstance(v, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", v)}}
            continue
        if SECRET.search(key) and not key.endswith(("_env_var", "_env_vars")):
            if key in out or not env_reference(value):
                continue
        out[key] = deep_merge(out[key], value) if key in out else safe_config(value)
    return out


def safe_config(value):
    if isinstance(value, dict):
        return {k: ({a: b for a, b in v.items() if isinstance(b, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", b)} if k == "env_http_headers" and isinstance(v, dict) else safe_config(v)) for k, v in value.items()
                if not SECRET.search(k) or k.endswith(("_env_var", "_env_vars")) or env_reference(v)}
    if isinstance(value, list):
        return [safe_config(v) for v in value]
    return value


def remap(value, home, repo):
    if isinstance(value, dict):
        return {remap(k, home, repo): remap(v, home, repo) for k, v in value.items()}
    if isinstance(value, list):
        return [remap(v, home, repo) for v in value]
    if isinstance(value, str):
        return value.replace("__AGENT_HOME__", Path(home).resolve().as_posix()).replace("__REPO_ROOT__", Path(repo).resolve().as_posix())
    return value


def toml_dump(data):
    """Serialize JSON-compatible TOML data, including nested inline tables."""
    def value(v):
        if isinstance(v, str):
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return str(v).lower()
        if isinstance(v, (dt.datetime, dt.date, dt.time)):
            return v.isoformat()
        if isinstance(v, list):
            return "[" + ", ".join(value(i) for i in v) + "]"
        if isinstance(v, dict):
            return "{ " + ", ".join(json.dumps(k) + " = " + value(i) for k, i in v.items() if i is not None) + " }"
        raise TypeError(f"Unsupported TOML value: {type(v).__name__}")
    return "\n".join(json.dumps(k) + " = " + value(v) for k, v in data.items() if v is not None) + "\n"


def inside(base, relative):
    p = Path(relative)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"Unsafe relative path: {relative}")
    dest = (base / p).resolve()
    if not dest.is_relative_to(base.resolve()):
        raise ValueError(f"Path escapes target: {relative}")
    return dest


class Writer:
    def __init__(self, home, dry_run=False):
        self.home = Path(home).expanduser().resolve()
        self.dry_run = dry_run
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        self.backup = self.home / ".agent-kit" / "backups" / stamp
        self.entries = []
        self.journal = None

    def write(self, relative, content):
        dest = inside(self.home, relative)
        if dest.exists() and not dest.is_file():
            raise ValueError(f"Destination is not a file: {dest}")
        if dest.exists() and dest.read_bytes() == content:
            return
        entry = {"path": str(Path(relative).as_posix()), "existed": dest.exists(), "backup": None}
        if not self.dry_run:
            if dest.exists():
                saved = self.backup / "files" / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
                entry["backup"] = saved.relative_to(self.backup).as_posix()
            self.entries.append(entry)
            self.record(entry)
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp = dest.with_name(dest.name + ".agent-kit-tmp")
            temp.write_bytes(content)
            temp.replace(dest)
        else:
            self.entries.append(entry)

    def checkpoint(self):
        if self.entries and not self.dry_run:
            self.backup.mkdir(parents=True, exist_ok=True)
            (self.backup / "manifest.json").write_bytes(encoded({"home": str(self.home), "entries": self.entries}))
            if self.journal:
                self.journal.close()
                self.journal = None

    def record(self, entry):
        # Append and flush before mutation: linear-time export with recovery
        # even when interrupted before the final manifest is written.
        if self.journal is None:
            self.backup.mkdir(parents=True, exist_ok=True)
            (self.backup / "metadata.json").write_bytes(encoded({"home": str(self.home)}))
            self.journal = (self.backup / "journal.jsonl").open("a", encoding="utf-8")
        self.journal.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.journal.flush()


def read_manifests():
    return load_json(ROOT / "manifests/plugins.json", []), load_json(ROOT / "manifests/mcps.json", [])


def transformed_bytes(path, home):
    raw = path.read_bytes()
    try:
        return remap(raw.decode("utf-8-sig"), home, ROOT).encode("utf-8")
    except UnicodeDecodeError:
        return raw


def valid_mcp(entry, home):
    cfg = remap(entry["config"], home, ROOT)
    classification = entry.get("classification", "portable")
    if classification in {"host-managed", "template"}:
        return None, classification
    if classification == "windows-only" and os.name != "nt":
        return None, "Windows required"
    if entry.get("name") == "windows-mcp":
        cfg["command"], cfg["args"] = "uvx", ["--python", "3.14", "windows-mcp", "serve"]
    elif entry.get("name") == "semble" and cfg.get("command"):
        candidate = shutil.which(ntpath.basename(cfg["command"])) or shutil.which("semble")
        if candidate:
            cfg["command"] = candidate
    if os.name != "nt" and cfg.get("command", "").lower() in {"cmd", "cmd.exe"}:
        arguments = cfg.get("args", [])
        if len(arguments) >= 2 and arguments[0].lower() == "/c" and arguments[1].lower() in {"npx", "node"}:
            cfg["command"], cfg["args"] = arguments[1], arguments[2:]
    missing = [n for n in entry.get("required_env", []) if not os.environ.get(n)]
    if missing:
        return None, "Set environment variables: " + ", ".join(missing)
    if "__" in json.dumps(cfg) and re.search(r"__[A-Z][A-Z0-9_]+__", json.dumps(cfg)):
        return None, "Unresolved local configuration placeholder"
    command = cfg.get("command")
    if command:
        if Path(command).is_absolute():
            found = Path(command).is_file()
        else:
            found = bool(shutil.which(command))
        if not found:
            return None, f"Install dependency: {command}"
        if classification == "local-dependency":
            for arg in cfg.get("args", []):
                if isinstance(arg, str) and Path(arg).is_absolute() and not Path(arg).exists():
                    return None, "Missing local path: " + arg
    if not command and not cfg.get("url"):
        return None, "No executable or URL"
    return cfg, None


def host_mcp(cfg, host):
    result = dict(cfg)
    if host == "codex":
        for key in ("type", "transport", "disabled"):
            result.pop(key, None)
        # Do not put Claude-style variable substitution in Codex TOML.
        env = result.get("env", {})
        env_vars = list(result.get("env_vars", []))
        for key, val in list(env.items()):
            match = re.fullmatch(r"\$\{([A-Z0-9_]+)\}", str(val))
            if match and match[1] == key:
                env_vars.append(key)
                env = {k: v for k, v in env.items() if k != key}
        if env_vars:
            result["env_vars"] = sorted(set(env_vars))
        if "env" in result:
            result["env"] = env
        headers = result.pop("headers", result.pop("http_headers", {}))
        if headers:
            literal_headers, env_headers = {}, dict(result.get("env_http_headers", {}))
            for name, val in headers.items():
                bearer = re.fullmatch(r"Bearer \$\{([A-Z][A-Z0-9_]*)\}", str(val))
                variable = re.fullmatch(r"\$\{([A-Z][A-Z0-9_]*)\}", str(val))
                if name.lower() == "authorization" and bearer:
                    result["bearer_token_env_var"] = bearer[1]
                elif variable:
                    env_headers[name] = variable[1]
                else:
                    literal_headers[name] = val
            if literal_headers:
                result["http_headers"] = literal_headers
            if env_headers:
                result["env_http_headers"] = env_headers
        if "${" in json.dumps(result):
            return None
    else:
        for key in ("env_vars", "startup_timeout_sec", "tool_timeout_sec", "enabled"):
            result.pop(key, None)
        if "http_headers" in result:
            result["headers"] = result.pop("http_headers")
        if result.get("url"):
            result.setdefault("type", "http")
    return result


def native_settings(writer, relative, source, args, ready):
    dest = inside(writer.home, relative)
    host = "claude" if relative.parts[0] == ".claude" else "codex"
    is_toml = source.suffix == ".toml"
    if is_toml:
        incoming = load_json(ROOT / "bundle/config/codex.json")
        if incoming is None:
            incoming = tomllib.loads(source.read_text(encoding="utf-8-sig"))
        existing = tomllib.loads(dest.read_text(encoding="utf-8-sig")) if dest.exists() else {}
    else:
        incoming, existing = load_json(source, {}), load_json(dest, {})
    incoming = remap(incoming, writer.home, ROOT)
    if host == "claude":
        for key in ("enabledPlugins", "extraKnownMarketplaces"):
            incoming.pop(key, None)
        if not args.with_hooks:
            for key in ("hooks", "statusLine", "subagentStatusLine"):
                incoming.pop(key, None)
    else:
        for key in ("projects", "desktop", "apps", "marketplaces", "plugins", "mcp_servers", "notify"):
            incoming.pop(key, None)
        if not args.with_hooks:
            incoming.pop("hooks", None)
        if os.name != "nt":
            incoming.pop("windows", None)
        incoming.get("shell_environment_policy", {}).get("set", {}).pop("NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S", None)
        catalog = incoming.get("model_catalog_json")
        if catalog and not Path(catalog).is_file():
            try:
                relative_catalog = Path(catalog).resolve().relative_to(writer.home)
                bundled_catalog = ROOT / "bundle/home" / relative_catalog
                will_install = relative_catalog.parts[0] in HOME_ROOTS and bundled_catalog.is_file()
            except (ValueError, IndexError):
                will_install = False
            if not will_install:
                incoming.pop("model_catalog_json", None)
        incoming["mcp_servers"] = ready["codex"]
    merged = deep_merge(existing, incoming)
    writer.write(relative, toml_dump(merged).encode("utf-8") if is_toml else encoded(merged))


def install_home(writer, args, ready):
    base = ROOT / "bundle/home"
    if not base.exists():
        return
    for source in sorted(base.rglob("*")):
        if not source.is_file() or source.is_symlink():
            continue
        rel = source.relative_to(base)
        if rel.parts[0] not in HOME_ROOTS or source.name in BLOCKED:
            continue
        host = "claude" if rel.parts[0] == ".claude" else "codex" if rel.parts[0] in {".codex", ".agents"} else "shared"
        if args.target == "generic" or (args.target != "all" and host not in {args.target, "shared"}):
            continue
        if rel.as_posix() in {".claude/settings.json", ".claude/settings.local.json", ".codex/config.toml"}:
            native_settings(writer, rel, source, args, ready)
        elif rel.as_posix() == ".codex/hooks.json" and not args.with_hooks:
            continue
        else:
            writer.write(rel, transformed_bytes(source, writer.home))


def collect_skills(writer):
    """Make all SKILL.md folders discoverable while retaining distinct versions."""
    seen, names = {}, {}
    sources = [ROOT / "bundle/home/.agents/skills", ROOT / "bundle/home/.codex/skills", ROOT / "bundle/home/.claude/skills", ROOT / "bundle/home/.claude/.agents/skills", ROOT / "bundle/plugins"]
    codex = load_json(ROOT / "bundle/config/codex.json", {})
    if not codex and (ROOT / "bundle/home/.codex/config.toml").exists():
        codex = tomllib.loads((ROOT / "bundle/home/.codex/config.toml").read_text(encoding="utf-8-sig"))
    disabled = set()
    for item in codex.get("skills", {}).get("config", []):
        if isinstance(item, dict) and item.get("enabled") is False and item.get("path"):
            path = str(item["path"]).replace("\\", "/").replace("__AGENT_HOME__/", "bundle/home/")
            disabled.add(path.rstrip("/"))
    index = []
    for base in sources:
        if not base.exists():
            continue
        for skill in sorted(base.rglob("SKILL.md")):
            folder = skill.parent
            source_path = folder.relative_to(ROOT).as_posix()
            if source_path in disabled or skill.relative_to(ROOT).as_posix() in disabled:
                index.append({"source": skill.relative_to(ROOT).as_posix(), "installed": None, "disabled": True})
                continue
            files = [p for p in sorted(folder.rglob("*")) if p.is_file() and not p.is_symlink() and p.name not in BLOCKED]
            fingerprint = hashlib.sha256(b"".join(p.relative_to(folder).as_posix().encode() + b"\0" + p.read_bytes() for p in files)).hexdigest()
            if fingerprint in seen:
                index.append({"source": skill.relative_to(ROOT).as_posix(), "installed": seen[fingerprint], "duplicate": True})
                continue
            name = re.sub(r"[^a-zA-Z0-9_.-]", "-", folder.name)
            if name in names and names[name] != fingerprint:
                name += "--" + fingerprint[:10]
            names[name] = fingerprint
            destination = Path(".agents/skills") / name
            for p in files:
                writer.write(destination / p.relative_to(folder), transformed_bytes(p, writer.home))
            seen[fingerprint] = destination.as_posix()
            index.append({"source": skill.relative_to(ROOT).as_posix(), "installed": destination.as_posix(), "duplicate": False})
    writer.write(Path(".agent-kit/skills-index.json"), encoded(index))
    return len(seen)


def local_marketplaces(entries, args, writer):
    """Build complete local catalogs for plugins without an upstream installer."""
    catalogs, locations = {}, {}
    for p in entries:
        host = p.get("host")
        if p.get("source") or p.get("host_managed") or not p.get("snapshot") or args.target not in {"all", host}:
            continue
        snapshot = inside(ROOT, p["snapshot"])
        if not snapshot.is_dir():
            continue
        old_market = re.sub(r"[^a-zA-Z0-9-]", "-", p.get("marketplace", "local"))
        market = f"agent-kit-{host}-{old_market}"
        base = Path(".agent-kit/plugin-marketplaces") / market
        name = p["name"]
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name):
            raise ValueError("Invalid plugin name in manifest")
        for f in sorted(snapshot.rglob("*")):
            if f.is_file() and not f.is_symlink() and f.name not in BLOCKED:
                writer.write(base / "plugins" / name / f.relative_to(snapshot), transformed_bytes(f, writer.home))
        record = {"name": name, "source": "./plugins/" + name}
        if host == "codex":
            record.update(source={"source": "local", "path": "./plugins/" + name},
                          policy={"installation": "AVAILABLE", "authentication": "ON_USE"}, category="Developer Tools")
        catalogs.setdefault((host, market), []).append(record)
        locations[(host, p["id"])] = (str(writer.home / base), name + "@" + market)
    for (host, market), plugins in catalogs.items():
        base = Path(".agent-kit/plugin-marketplaces") / market
        catalog = {"name": market, "plugins": plugins}
        if host == "claude":
            catalog["owner"] = {"name": "Yazeed"}
        relative = ".claude-plugin/marketplace.json" if host == "claude" else ".agents/plugins/marketplace.json"
        writer.write(base / relative, encoded(catalog))
    return locations


def restore_plugins(entries, args, writer):
    results, markets = [], set()
    local_sources = local_marketplaces(entries, args, writer)
    for p in entries:
        host = p.get("host")
        if args.target not in {"all", host}:
            continue
        item = {"id": p.get("id"), "host": host}
        if p.get("host_managed"):
            results.append({**item, "status": "Sign in to the host app and enable this plugin there"})
            continue
        exe = shutil.which(host)
        if not exe:
            results.append({**item, "status": f"Install {host} CLI first"})
            continue
        source, identifier = p.get("source"), p.get("id")
        if not source:
            source, identifier = local_sources.get((host, identifier), (None, None))
            if not source:
                results.append({**item, "status": "Missing local snapshot; source unavailable"})
                continue
        commands = []
        if (host, source) not in markets:
            commands.append([exe, "plugin", "marketplace", "add", source])
            markets.add((host, source))
        commands.append([exe, "plugin", "install" if host == "claude" else "add", identifier] + (["--scope", "user"] if host == "claude" else ["--json"]))
        if not p.get("enabled", True) and host == "claude":
            commands.append([exe, "plugin", "disable", identifier])
        if writer.dry_run:
            results.append({**item, "status": "Planned", "commands": commands})
            continue
        env = dict(os.environ)
        host_home = inside(writer.home, "." + host)
        host_home.mkdir(parents=True, exist_ok=True)
        if host == "claude":
            env["CLAUDE_CONFIG_DIR"] = str(host_home)
        else:
            env["CODEX_HOME"] = str(host_home)
        status = "Installed via host CLI"
        for cmd in commands:
            try:
                done = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
                if done.returncode:
                    status = "Host command failed; check sign-in/access and run: " + " ".join(cmd)
                    break
            except (OSError, subprocess.TimeoutExpired) as exc:
                status = f"Host command failed: {type(exc).__name__}"
                break
        if status == "Installed via host CLI" and host == "codex" and not p.get("enabled", True):
            path = writer.home / ".codex/config.toml"
            config = tomllib.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            config.setdefault("plugins", {}).setdefault(identifier, {})["enabled"] = False
            writer.write(Path(".codex/config.toml"), toml_dump(config).encode("utf-8"))
        results.append({**item, "installed_id": identifier, "status": status})
    return results


def install(args):
    # Windows may silently hide files beyond its configured path-length limit.
    # Refuse an incomplete snapshot instead of skipping those skill assets.
    for relative in load_json(ROOT / "manifests/checksums.json", {}):
        if not inside(ROOT, relative).is_file():
            raise ValueError("Snapshot file is missing or inaccessible: " + relative +
                             ". On Windows, clone to a short path such as C:/src/agent-setup, then retry.")
    writer = Writer(args.home, args.dry_run)
    plugins, mcps = read_manifests()
    ready = {"claude": {}, "codex": {}, "generic": {}}
    pending = []
    for entry in mcps:
        cfg, reason = valid_mcp(entry, writer.home)
        hosts = [entry.get("host", "generic")]
        if hosts[0] in {"both", "shared", "generic"}:
            hosts = ["claude", "codex"]
        for host in hosts:
            mapped = host_mcp(cfg, host) if cfg else None
            if mapped is None:
                pending.append({"name": entry["name"], "host": host, "reason": reason or "Host-specific environment configuration required"})
            elif host in ready:
                ready[host][entry["name"]] = mapped
        if cfg:
            name = entry["name"]
            mapped = host_mcp(cfg, "claude")
            if name in ready["generic"] and ready["generic"][name] != mapped:
                name = entry.get("host", "generic") + "--" + name
            ready["generic"][name] = mapped
    install_home(writer, args, ready)
    if args.target in {"claude", "all"}:
        dest = writer.home / ".claude.json"
        existing = load_json(dest, {})
        writer.write(Path(".claude.json"), encoded(deep_merge(existing, {"mcpServers": ready["claude"]})))
    skill_count = collect_skills(writer) if args.target in {"all", "generic", "codex"} else 0
    writer.write(Path(".agent-kit/mcp.json"), encoded({"mcpServers": ready["generic"]}))
    writer.write(Path(".agent-kit/mcp-inventory.json"), encoded(remap(mcps, writer.home, ROOT)))
    writer.write(Path(".agent-kit/plugin-inventory.json"), encoded(remap(plugins, writer.home, ROOT)))
    report = {"target": args.target, "skills": skill_count, "pending_mcps": pending,
              "authentication": "OAuth/account connections must be signed in separately. Config presence is not a live connection test."}
    plugin_failed = False
    if args.plugins:
        report["plugin_results"] = restore_plugins(plugins, args, writer)
        plugin_failed = any(x["status"].startswith(("Install ", "Host command failed", "Missing local snapshot")) for x in report["plugin_results"])
    writer.write(Path(".agent-kit/setup-report.json"), encoded(report))
    writer.checkpoint()
    print(json.dumps({"status": "dry-run" if args.dry_run else "installed-with-plugin-errors" if plugin_failed else "installed", "home": str(writer.home), "changed_files": len(writer.entries), "skills": skill_count, "pending_mcps": len(pending), "plugin_errors": plugin_failed, "backup": str(writer.backup) if writer.entries and not args.dry_run else None}, indent=2))
    return 2 if plugin_failed and not args.dry_run else 0


def restore(args):
    backup = Path(args.backup).expanduser().resolve()
    if backup.name == "manifest.json":
        backup = backup.parent
    data = load_json(backup / "manifest.json")
    if (backup / "journal.jsonl").exists():
        data = load_json(backup / "metadata.json", data)
        if data:
            data["entries"] = []
            for line in (backup / "journal.jsonl").read_text(encoding="utf-8").splitlines(keepends=True):
                if not line.endswith("\n"):
                    break  # A partial last record precedes any file mutation.
                data["entries"].append(json.loads(line))
    if not data:
        raise ValueError("Backup manifest not found")
    home = Path(args.home or data["home"]).expanduser().resolve()
    if home != Path(data["home"]).resolve():
        raise ValueError("Backup belongs to a different home; refusing to overwrite")
    for entry in reversed(data["entries"]):
        dest = inside(home, entry["path"])
        if args.dry_run:
            continue
        if entry["existed"]:
            saved = inside(backup, entry["backup"])
            if not saved.is_file():
                raise ValueError(f"Missing backup: {entry['path']}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, dest)
        elif dest.is_file():
            dest.unlink()
    print(json.dumps({"status": "restore dry-run" if args.dry_run else "restored", "files": len(data["entries"])}))
    return 0


def doctor(args):
    errors, missing, runtimes = [], [], {}
    for name in ("python", "git", "node", "npx", "uvx", "claude", "codex"):
        runtimes[name] = bool(shutil.which(name))
    checksums = load_json(ROOT / "manifests/checksums.json", {})
    manifest = load_json(ROOT / "manifests/export.json", {})
    integrity_entries = [{"path": path, **details} for path, details in checksums.items()]
    integrity_entries += manifest.get("files", [])
    for entry in integrity_entries:
        if not isinstance(entry, dict) or not entry.get("sha256"):
            continue
        p = inside(ROOT, entry["path"])
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != entry["sha256"]:
            errors.append("Missing or modified snapshot: " + entry["path"])
    _, mcps = read_manifests()
    for entry in mcps:
        _, reason = valid_mcp(entry, args.home)
        if reason:
            missing.append({"name": entry["name"], "host": entry.get("host"), "reason": reason})
    print(json.dumps({"snapshot_errors": errors, "runtimes": runtimes, "pending_mcps": missing,
                      "authentication": "Not tested. Sign in to Claude/Codex and OAuth MCPs, then use each host's MCP status UI.",
                      "remote_control": "Pair the target computer with Desktop Commander; see docs/REMOTE_CONTROL.md."}, indent=2))
    return 1 if errors else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    setup = sub.add_parser("install", help="Install exported settings and skills, backing up changed files")
    setup.add_argument("--target", choices=["generic", "claude", "codex", "all"], default="generic")
    setup.add_argument("--home", type=Path, default=Path.home())
    setup.add_argument("--dry-run", action="store_true")
    setup.add_argument("--with-hooks", action="store_true", help="Enable imported hooks and status lines, including host-specific dependencies")
    setup.add_argument("--plugins", action="store_true", help="Restore native plugins from upstream sources; requires network and host CLI")
    check = sub.add_parser("doctor", help="Check snapshot integrity and local prerequisites; does not sign in")
    check.add_argument("--home", type=Path, default=Path.home())
    undo = sub.add_parser("restore", help="Restore a saved installation backup")
    undo.add_argument("backup", type=Path)
    undo.add_argument("--home", type=Path)
    undo.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        return {"install": install, "doctor": doctor, "restore": restore}[args.command](args)
    except (OSError, ValueError, TypeError, tomllib.TOMLDecodeError) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
