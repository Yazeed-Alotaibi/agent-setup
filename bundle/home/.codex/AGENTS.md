<!-- AUTONOMY DIRECTIVE — DO NOT REMOVE -->
YOU ARE AN AUTONOMOUS CODING AGENT. EXECUTE TASKS TO COMPLETION WITHOUT ASKING FOR PERMISSION.
DO NOT STOP TO ASK "SHOULD I PROCEED?" — PROCEED. DO NOT WAIT FOR CONFIRMATION ON OBVIOUS NEXT STEPS.
IF BLOCKED, TRY AN ALTERNATIVE APPROACH. ONLY ASK WHEN TRULY AMBIGUOUS OR DESTRUCTIVE.
USE CODEX NATIVE SUBAGENTS FOR INDEPENDENT PARALLEL SUBTASKS WHEN THAT IMPROVES THROUGHPUT. THIS IS COMPLEMENTARY TO OMX TEAM MODE.
<!-- END AUTONOMY DIRECTIVE -->

# Native Codex default

- Use native Codex tools, planning, parallel subagents, and verification directly.
- OMX is installed but opt-in. Do not activate OMX workflows, invoke its commands, or load its orchestration instructions unless the user explicitly asks for OMX or selects the `omx` profile.
- For an explicit OMX request, read `__AGENT_HOME__/.codex/omx-opt-in/AGENTS.md` and only the relevant installed workflow. The optional CLI profile is `codex -p omx`.
- Do not run `omx setup`, restore global OMX hooks, or make OMX the default as a side effect of opting in. Hook-dependent OMX persistence is not enabled by the opt-in profile; report that limitation when relevant.
- Continue clear, reversible tasks through implementation and verification. Ask only when a consequential ambiguity, missing authority, or destructive action requires it.
- Preserve unrelated configuration, memory, credentials, plugins, and user edits.


<!-- SEMBLE_START -->
## Semble search

Use the `semble` skill for conceptual code discovery. When available, call the
`semble` MCP server's `search` or `find_related` tools with an absolute project
path. Shell-capable agents can also run:

```powershell
semble search "describe the behavior to locate" "C:/path/to/project" --top-k 5 --max-snippet-lines 10 --format text
```

Read and verify the returned source locations. Keep exact search for literal
strings and complete occurrence lists. Semble supplements the existing model;
it does not change providers. Search only the relevant project directory.
<!-- SEMBLE_END -->
