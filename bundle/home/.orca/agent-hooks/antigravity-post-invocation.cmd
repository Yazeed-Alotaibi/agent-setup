@echo off
setlocal DisableDelayedExpansion
set "ORCA_ANTIGRAVITY_EVENT=PostInvocation"
set "ORCA_ANTIGRAVITY_CORE=%~dp0antigravity-hook.cmd"
if exist "%ORCA_ANTIGRAVITY_CORE%" (
  call "%ORCA_ANTIGRAVITY_CORE%"
  exit /b 0
)
if /I "%ORCA_ANTIGRAVITY_EVENT%"=="Stop" (
  echo {"decision":""}
) else if /I "%ORCA_ANTIGRAVITY_EVENT%"=="PreToolUse" (
  echo {"decision":"ask"}
) else (
  echo {}
)
if "%ORCA_AGENT_HOOK_PORT%"=="" exit /b 0
if "%ORCA_AGENT_HOOK_TOKEN%"=="" exit /b 0
if "%ORCA_PANE_KEY%"=="" exit /b 0
"%SystemRoot%\System32\more.com" >nul 2>nul
exit /b 0
