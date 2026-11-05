# Handover checkpoint

- Objective: private clone-and-run personal agent setup from DESKTOP-7OV7VAT, including Claude and Codex skills/plugins/settings/MCPs and remote computer control.
- Accepted decisions: include integrations requiring new sign-in; user authenticates on destination. Exclude existing credentials/session history. User requested only smoke tests for remaining work.
- Source: current PC configuration; existing .claude and .codex Git repositories and live settings left unchanged.
- Repository: Yazeed-Alotaibi/agent-setup; PC checkout C:\\Users\\PC\\Documents\\agent-setup; branch main (initial publication pending).
- Implemented: sanitized snapshots, checksums/inventories, cross-platform Python installer, PowerShell/shell entry points, settings merge, backup journal/restore, deduplicated shared skills, native plugin installation, fresh-auth and remote-pairing guides.
- Snapshot: 22 Claude and 215 Codex plugin packages; 2,383 skill definitions; 111 MCP definitions including templates. 85 plugin packages are host-managed and need their original app.
- Verification: isolated Windows setup succeeded, 2,026 distinct enabled skill folders generated; sample Claude superpowers and Codex agent-teams local marketplace installations succeeded. Earlier implementation tests passed before the user's smoke-only direction. Corrected source sanitization to preserve executable expressions. Final source scan and clean-clone smoke are pending.
- Limitations: imported account connections are not authenticated. node_repl and models-gateway need destination host/local dependencies. Native plugin restore can fetch newer upstream versions; snapshots retain provenance. Plugin CLI downloads/accounts are outside file-backup rollback.
- Coordination: root lead; installer/export/research agents finished; no active claims or locks.
- Next: finish snapshot scan, commit/push private repo, clone from GitHub and smoke-check documented installation.
- Recovery: source settings untouched. Managed install changes have backups under target .agent-kit/backups; bootstrap.py restore BACKUP_DIRECTORY. v1 and v2 staging/smoke folders are temporary and outside the repo.
