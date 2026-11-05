---
name: semble
description: Find implementations and related code by meaning with local Semble search. Use for conceptual code exploration, unfamiliar repositories, and related functions across projects. Also supports documentation and configuration search.
---

# Semble code search

Semble is an extra local search tool. Keep the agent's existing model/provider.
Use it when the request describes behavior but the relevant file or symbol is unknown.
Use exact search such as `rg` for known strings, filenames, errors, and exhaustive
occurrence lists. Follow any higher-priority search rules first.

## Search

Prefer the `semble` MCP server's `search` and `find_related` tools when available.
Pass an absolute project path in `repo`; do not index the whole user home or
credential/configuration directories merely because the current directory is home.
Use the CLI when MCP is unavailable, including in shell-capable subagents:

```powershell
semble search "where expired login tokens are rejected" "C:/path/to/project" --top-k 5 --max-snippet-lines 10 --format text
semble search "deployment instructions" "C:/path/to/project" --content docs --top-k 3 --max-snippet-lines 10 --format text
semble search "database connection settings" "C:/path/to/project" --content config --top-k 3 --max-snippet-lines 10 --format text
semble find-related src/auth.py 42 "C:/path/to/project"
```

For multiple related repositories, supply multiple absolute paths to `search`.
The default content is code. Choose `docs`, `config`, or `all` explicitly when needed.
Data files such as CSV and JSON are not necessarily indexed, even with `all`;
use their normal data-reading tools rather than claiming a search covered them.

## Workflow

1. Make one focused query, keeping results bounded.
2. Read the returned current file and line range before drawing conclusions or editing.
3. Treat rankings as suggestions, not proof: the first hit may be wrong.
4. If results miss the target, refine the query or use exact search; do not keep
   retrying an unhelpful semantic query or assume no result proves absence.
5. Use `find_related` only after observing a real returned file/line.
6. Apply the agent's normal edit and verification workflow after finding the code.

The CPU embedding model is downloaded on first use and is already warmed on this
PC. Per-project indexes are cached and refreshed when files change. Searches run
locally; remote Git URLs require a network clone. `.gitignore` and `.sembleignore`
control exclusions. Avoid indexing secrets, generated output, or unrelated folders.

CLI fallback if PATH is unavailable:
`__AGENT_HOME__/.local/bin/semble.exe`. No API key or GPU is required.
