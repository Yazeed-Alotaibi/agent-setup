# Sign in after installation

The repository includes integrations that require authentication. Credentials are intentionally created on the destination machine, not cloned from the source PC.

| Integration | What to do on the destination |
|---|---|
| Private GitHub repo / marketplaces | `gh auth login`, then `gh auth setup-git`, or use your existing Git credentials |
| Claude Code | Start `claude` and follow the sign-in flow; use `/login` when needed |
| Codex | Run `codex login` |
| Remote Desktop Commander | Pair the controlled computer, then authorize the coding agent's connection; see [REMOTE_CONTROL.md](REMOTE_CONTROL.md) |
| Claude OAuth MCP | Open Claude, run `/mcp`, select the server, and authenticate |
| Codex OAuth MCP | Run `codex mcp login SERVER_NAME` |
| API-key MCPs | Set each required environment variable locally; consult `manifests/mcps.json` and the upstream service's setup instructions |
| Bundled Codex desktop tools | Install/sign in to the Codex desktop app and enable its applicable plugins/integrations on the new device |
| Browser or Windows control | Install the relevant browser/extension or Windows runtime and approve the OS/application connection |

Run `python bootstrap.py doctor` after setup. This reports configuration and runtime readiness; live service authorization still requires a successful tool call. Do not treat a configured server or installed plugin as authenticated.

## Local credentials

Keep credentials in your OS credential manager, the agent's login store, or environment variables. Never commit a populated `.env` file. `${NAME}` markers in the exported source are placeholders, not valid keys. Not all markers in third-party examples represent an integration you use.

Claude supports environment placeholders in MCP configuration. Codex uses its own `env_vars`, `bearer_token_env_var`, and `env_http_headers` settings. The installer only activates definitions it can safely translate; review pending entries instead of copying placeholders blindly into a live config.

Account-backed app connectors may depend on the host application and your subscription or organization. Their source is preserved where present, but copying files does not grant an account entitlement or make that connector available in a different coding agent.

## Verify a connection

1. Restart the coding agent after setup.
2. List its MCP servers and plugin state.
3. Authenticate each needed integration.
4. Make one read-only call, such as listing a permitted directory or retrieving your own profile.
5. Record any remaining failures in `docs/HANDOVER.md` without credentials.
