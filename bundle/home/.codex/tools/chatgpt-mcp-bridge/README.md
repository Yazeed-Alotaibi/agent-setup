# PC-local MCP access through Desktop Commander

Device: `DESKTOP-7OV7VAT` (`2f73fc2b-f096-4784-8025-f8b670c2b2f4`).

The bridge is installed on the PC at:
`__AGENT_HOME__\.codex\tools\chatgpt-mcp-bridge\chatgpt_mcp_bridge.py`.
It uses server definitions from the PC's existing `.codex/config.toml` without
modifying that configuration. Credentials stay on the PC. No listener or new
public endpoint is created. Desktop Commander supplies the authenticated access.

Available servers: `node_repl`, `playwright-mcp`, and `semble`.
The user explicitly chose to continue without `windows-mcp`. Do not invoke it
unless requested again. Its startup failed because the Windows interactive
desktop session was disconnected.

## Use

Through Desktop Commander's `start_process` on the device above:

```powershell
python __AGENT_HOME__\.codex\tools\chatgpt-mcp-bridge\chatgpt_mcp_bridge.py --server semble
```

This lists tools and schemas. The saved catalog is
`__AGENT_HOME__\.codex\tools\chatgpt-mcp-bridge\server-catalog.json`.
Read the relevant tool schema before making calls.

For a tool call, write a JSON object of tool arguments to a file on the PC using
Desktop Commander's `write_file`, then run:

```powershell
python __AGENT_HOME__\.codex\tools\chatgpt-mcp-bridge\chatgpt_mcp_bridge.py --server node_repl --tool js --arguments-file __AGENT_HOME__\.codex\tools\chatgpt-mcp-bridge\node-smoke-args.json
```

Use argument files rather than embedding tool data in PowerShell command text.
Use `read_process_output` for an unfinished command. `--timeout` defaults to 45
seconds; `--output` saves the complete JSON response to a file on the PC.
Check both top-level `error` and the tool result's `isError` before claiming success.

## Limits and verification

This is access through Desktop Commander, not native ChatGPT tool registration.
Each invocation starts a fresh server and closes its process tree afterward.
REPL bindings and browser sessions do not persist across invocations. Use a
self-contained operation for each invocation; more advanced workflows need a
persistent client session. Startup success does not verify all optional browser,
device, or model capabilities. Tool calls remain limited to the user's task.

Five integration tests passed on Windows. On Linux, the Windows batch launcher
test is skipped and the remaining four pass. Live tool calls succeeded:
Node REPL returned `bridge-ok`, Playwright returned its empty-browser status,
and Semble found the bridge's initialization code in the bridge directory.
