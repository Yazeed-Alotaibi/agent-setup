# Computer control

Use the connection matching where your coding agent runs. Configuration is portable; account authorization and device pairing must be completed on the new installation.

| Connection | Purpose | Where it runs |
|---|---|---|
| Desktop Commander local MCP | Files, terminal, search and processes | Same computer as the coding agent |
| Remote Desktop Commander | Reach your paired computer from another agent or device | Hosted relay plus a device agent on your computer |
| Windows-MCP | Windows applications, mouse, keyboard and UI state | Windows 10/11 desktop |

## Remote Desktop Commander

On each computer you want to reach, install Node.js 18+ and run:

```powershell
node --version
npx @wonderwhy-er/desktop-commander@latest remote
```

Complete the browser sign-in. Compare its pairing code with the code in your terminal, then verify the device. Leave the terminal running; closing it disconnects that computer.

Connect the coding agent to the official Streamable HTTP endpoint:

```text
https://mcp.desktopcommander.app/mcp
```

For Claude Code, if the setup script has not already registered it:

```powershell
claude mcp add --transport http --scope user remote-desktop-commander https://mcp.desktopcommander.app/mcp
```

Open `/mcp` in Claude Code to complete OAuth. For Codex, the equivalent configuration is:

```toml
[mcp_servers.remote-desktop-commander]
url = "https://mcp.desktopcommander.app/mcp"
```

Then run:

```powershell
codex mcp login remote-desktop-commander
```

Use the same account for pairing and the agent's OAuth connection. Request the device list, select the intended computer, then list a known folder to verify live access. Manage or revoke devices at [the dashboard](https://mcp.desktopcommander.app/).

These instructions support Windows, macOS and Linux. They do not install a background service automatically.

Sources: [official setup](https://github.com/desktop-commander/remote-desktop-commander/blob/main/docs/SETUP.md), [official client instructions](https://github.com/desktop-commander/remote-desktop-commander), [Codex MCP authentication](https://learn.chatgpt.com/docs/extend/mcp).

## Local Desktop Commander

For an agent running on the computer it will control, use the local stdio server. Register only if it is not already in the restored configuration:

```powershell
claude mcp add --scope user desktop-commander -- npx -y @wonderwhy-er/desktop-commander@latest
codex mcp add desktop-commander -- npx -y @wonderwhy-er/desktop-commander@latest
```

Run only the command for your client. This starts with that client and needs no remote device pairing. It provides filesystem and terminal operations; Windows UI automation is a separate capability below.

Source: [DesktopCommanderMCP installation](https://github.com/wonderwhy-er/DesktopCommanderMCP).

## Optional Windows UI control

The current Windows-MCP package requires Windows 10/11, Python 3.14+ and `uv`. Install prerequisites through their official installers, then check:

```powershell
uv --version
uvx windows-mcp serve --help
```

Configure Claude Code:

```powershell
claude mcp add --transport stdio --scope user windows-mcp -- uvx windows-mcp serve
```

Or add this to Codex's configuration:

```toml
[mcp_servers.windows-mcp]
command = "uvx"
args = ["windows-mcp", "serve"]
startup_timeout_sec = 120
```

The longer startup allowance accommodates dependency downloads; it is this repository's suggested setting. Restart the client and request a read-only desktop state check. From WSL, launch the server through Windows PowerShell with the actual Windows path to `uvx.exe`. It cannot automate a Windows desktop when launched natively on Linux or macOS.

Source: [Windows-MCP installation and WSL guidance](https://github.com/CursorTouch/Windows-MCP).

## Transfer and verification boundaries

- Do not copy device-pairing tokens, OAuth stores, cookies or another computer's authenticated state into Git.
- A configured server is not proof of access. Verify discovery and one read-only operation after authentication.
- Keep remote control scoped to your own selected device. This repository does not open public Windows-MCP ports or configure unattended startup.
- Commands using `@latest` or unpinned `uvx` fetch the upstream release at installation time. Record tested versions if reproducibility is required.

Documentation checked: 2026-11-05. New-device authentication and live control remain to be completed on each target.
