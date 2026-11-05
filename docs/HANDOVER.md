# Handover checkpoint

Updated 2026-11-05. Lead: root; helper agents finished; no active claims or locks.

## Objective and decisions

Create a private, clone-and-run personal setup from DESKTOP-7OV7VAT containing Claude settings, skills, plugins and MCPs, plus Codex skills/plugins/configuration and remote computer control. Include integrations requiring sign-in; user authenticates on the destination. Preserve source configuration; exclude existing credentials and session data. User's latest direction: only smoke tests for remaining validation.

## Repository and publication

- Repository: https://github.com/Yazeed-Alotaibi/agent-setup (private), branch main.
- PC working copy: C:\\Users\\PC\\Documents\\agent-setup.
- Published, cloned and smoke-tested code commit: 71fdf9f517a49f2088cd8bf74b76609accfc6051.
- This checkpoint is a documentation-only follow-up. Check current Git log for its commit; no implementation changes follow the tested code commit.
- Original .claude and .codex repositories/live settings remain unchanged by this task. Their pre-existing uncommitted changes were not committed or overwritten.

## Completed and verified

- Sanitized source snapshots: 22 Claude + 215 Codex plugin packages; 2,383 skill definition files; 111 MCP entries including templates/scoped definitions.
- Installer: Claude/Codex native setup, shared skills, MCP inventory, JSON/TOML merge, path remapping, recoverable file backups, and native plugin marketplace installation.
- Remote control: local Desktop Commander, hosted Remote Desktop Commander OAuth/device-pairing instructions, Windows-MCP setup.
- Publication verified through Git push, GitHub connector read of manifests/export.json, and fresh authenticated clone from GitHub.
- Final clone smoke: isolated --target all installation passed, 2,026 distinct enabled shared skill folders; doctor reported zero snapshot errors.
- Sample native plugin smoke: Claude superpowers and Codex agent-teams installed successfully from generated local marketplaces in an isolated home.
- Export scan: 15,335 tracked snapshot/manifest entries checked, zero credential-pattern/checksum issues; corrected exported Python files parse successfully.
- Earlier implementation regression suite passed before the user's smoke-only direction. No broad suite was rerun afterward.

## Findings and limits

- Windows long paths: use a short checkout (example C:\\src\\agent-setup). A deep temporary clone path hid one nested JSON asset. Setup now refuses inaccessible snapshots before writing; moving the fresh clone to a short path resolved it. Final smoke checkout: C:\\Users\\PC\\as-smoke.
- Account sessions are not transferred. Sign in to Claude/Codex and OAuth services and pair the controlled computer using docs/SIGN_IN.md and docs/REMOTE_CONTROL.md.
- 85 plugin packages are host-managed: activate them in their original app after sign-in. Other agents can consume shared skills and adapt the normalized MCP inventory; native plugin/hook schemas are not universally interchangeable.
- node_repl requires the host desktop runtime; models-gateway retains its local script dependency. Unavailable definitions/templates are retained in the inventory and reported rather than falsely marked connected.
- Marketplace installs can fetch newer releases; captured versions/source snapshots retain provenance. Runtime binaries, dependency environments, credentials and history are not included. See manifests/excluded.json.
- New PC-specific hooks/status lines require --with-hooks and their dependencies. Existing target hooks/credentials are preserved during merges.

## Recovery and next action

- Managed installation files have backup journals under target .agent-kit/backups. Use python bootstrap.py restore BACKUP_DIRECTORY. Native plugin CLI downloads/account state are outside this file-restore scope.
- Export staging and smoke target folders are temporary and outside the working repo. No remote pairing or new account login was performed.
- Next action on another machine: clone into a short path; install prerequisites; run python bootstrap.py install --target all --plugins (or --target generic for another agent); sign in; verify selected MCPs with read-only calls.
