# Yazeed's coding agent setup

A private, portable export from **DESKTOP-7OV7VAT**: Claude settings, skills, agents, commands, rules, hooks, plugin sources and MCP definitions, plus Codex configuration, skills and plugins. Includes local computer control and Remote Desktop Commander connection setup.

## Clone and set up

Prerequisites: **Git, Python 3.11+, Node.js 20+**, and the Claude/Codex CLI for each native setup you want. Use your existing GitHub sign-in to clone this private repository.

```sh
git clone https://github.com/Yazeed-Alotaibi/agent-setup.git
cd agent-setup
python bootstrap.py install --target all --plugins
python bootstrap.py doctor
```

**Windows:** use a short checkout path, for example `C:\src\agent-setup`. Deeply nested bundled assets can exceed the Windows path-length limit in long Desktop/OneDrive/temp paths. Setup checks for inaccessible files before writing.

On macOS/Linux, use `python3` if `python` is unavailable. Windows PowerShell shortcut: `./setup.ps1 --target all --plugins`. Shell shortcut: `sh setup.sh --target all --plugins`.

**Then sign in:** start `claude`, run `codex login`, and authenticate the MCPs you need. Follow [SIGN_IN.md](docs/SIGN_IN.md). Existing credentials are preserved when merging settings.

If you use a different coding agent:

```sh
python bootstrap.py install --target generic
```

This creates shared `~/.agents/skills`, a portable `~/.agent-kit/mcp.json`, and inventories the new agent can inspect. Ask that agent to read this repository's `AGENTS.md` and import the MCP inventory using its own supported configuration format. Native Claude/Codex plugins and hooks need a compatible host; their files remain available for adaptation.

## Included snapshot

| Item | Exported |
|---|---:|
| Claude plugin packages | 22 |
| Codex plugin packages | 215 |
| Skill definition files across source locations | 2,383 |
| MCP definitions, including plugin templates and scoped definitions | 111 |

These are **source counts**, not counts of authenticated live tools or unique skills. Shared installation deduplicates identical skill folders, keeps differing versions under distinct names, and respects Codex's explicit disabled-skill list. See the generated `~/.agent-kit/skills-index.json` for the installed result.

| Folder | Contents |
|---|---|
| `bundle/home/` | Sanitized Claude, Codex and shared configuration/source files |
| `bundle/plugins/` | Captured plugin source packages, including host-managed packages |
| `bundle/config/` | Structured configuration exports and Claude global MCP definitions |
| `manifests/` | Inventories, hashes, source versions, redactions and excluded items |
| `docs/REMOTE_CONTROL.md` | Local control, remote pairing, OAuth and Windows UI control |
| `docs/HANDOVER.md` | Current implementation/publication/verification checkpoint |

## Remote desktop control

The setup includes `remote-desktop-commander`, the local `desktop-commander` MCP, and a portable Windows-MCP setup where Windows and its dependencies are available.

On the computer you want to reach:

```sh
npx @wonderwhy-er/desktop-commander@latest remote
```

Sign in, match the pairing code, and leave it running. In Codex, authenticate with:

```sh
codex mcp login remote-desktop-commander
```

For Claude, use `/mcp`. Full instructions: [REMOTE_CONTROL.md](docs/REMOTE_CONTROL.md).

## Installation behavior

- `--target claude`, `--target codex`, `--target generic`, or `--target all` select destinations.
- `--dry-run` previews the install without writing target files.
- `--home PATH` supports an isolated target for testing.
- `--plugins` restores native plugins using their source marketplaces or a generated local marketplace. Marketplace versions may advance; captured versions remain recorded in the manifest.
- Host-managed Codex app plugins are preserved as source and listed for activation in their original application. Account connectors must be signed in again.
- New machine-specific hooks/status lines are not activated by default. Their full source is included. Use `--with-hooks` only after installing their external dependencies, such as Orca/Paseo/status-line tools.
- Unavailable desktop runtimes, local gateway scripts, missing executables and unresolved credentials are reported in `~/.agent-kit/setup-report.json`. They are not falsely reported as connected.
- Imported settings merge with existing settings; changed files have recoverable backups. Native plugin installer errors return exit code **2**, and details appear in `setup-report.json`.

## Backups and recovery

The installer prints its backup directory under `~/.agent-kit/backups/`. Restore managed file writes with:

```sh
python bootstrap.py restore PATH_TO_BACKUP_DIRECTORY
```

An interrupted installation can also be recovered from its append-only journal. Native plugin CLI operations, downloads and account sessions are managed by their original applications; remove installed plugins through those CLIs if needed. The restore command is not an uninstall for third-party packages.

## Verify or refresh

```sh
python scripts/verify_bundle.py
python -m unittest discover -s tests -v
python bootstrap.py doctor
```

`doctor` checks snapshot hashes and dependency/configuration readiness. It does not authenticate services or claim live MCP connectivity.

To capture a newer PC snapshot, export into a **fresh folder**, review the result and copy the new `bundle/` and `manifests/` into this checkout. The exporter refuses to overwrite a completed export:

```sh
python scripts/export_pc.py --out PATH_TO_NEW_EXPORT
```

Credentials, auth stores, browser cookies, histories, session state, runtime binaries and dependency environments are excluded. Third-party source assets are included where permitted by export rules. Check [NOTICE.md](NOTICE.md) before redistributing the collection.
