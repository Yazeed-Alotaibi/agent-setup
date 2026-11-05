"""Access Claude Code's configured MCP servers through Desktop Commander.

Read configuration and authentication locally on the PC. Do not expose a port
or alter the user's Claude settings. HTTP transport uses the existing MCP SDK
environment documented in CLAUDE-CONNECTIONS.md.
"""
import argparse
import asyncio
import concurrent.futures
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from chatgpt_mcp_bridge import run_server

VARIABLE = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}')


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}


def resolve(value, env):
    if isinstance(value, str):
        for _ in range(5):
            expanded = VARIABLE.sub(lambda m: str(env.get(m[1], m[2] if m[2] is not None else m[0])), value)
            if expanded == value: break
            value = expanded
        return value
    if isinstance(value, dict): return {k: resolve(v, env) for k, v in value.items()}
    if isinstance(value, list): return [resolve(v, env) for v in value]
    return value


def load_servers(home):
    home = Path(home)
    settings = load_json(home/'.claude/settings.json')
    local_settings = load_json(home/'.claude/settings.local.json')
    settings_env = {**settings.get('env', {}), **local_settings.get('env', {})}
    enabled = {**settings.get('enabledPlugins', {}), **local_settings.get('enabledPlugins', {})}
    result = {}

    def add(mapping, origin, root=None, source_enabled=True):
        if not isinstance(mapping, dict): return
        for name, original in mapping.items():
            if not isinstance(original, dict) or name in result: continue
            if not any(k in original for k in ['command', 'url']): continue
            injected = {'CLAUDE_PLUGIN_ROOT': str(root)} if root else {}
            env = {**os.environ, **settings_env, **original.get('env', {}), **injected}
            config = resolve(original, env)
            config['env'] = resolve({**settings_env, **original.get('env', {}), **injected}, env)
            config.setdefault('cwd', str(root or home))
            missing = sorted({m[0] for m in VARIABLE.findall(json.dumps(config))})
            result[name] = {'config': config, 'origin': origin,
                            'enabled_in_claude': source_enabled, 'missing_env': missing}

    add(load_json(home/'.claude.json').get('mcpServers', {}), 'claude-user')
    add(settings.get('mcpServers', {}), 'claude-settings')
    installed = load_json(home/'.claude/plugins/installed_plugins.json').get('plugins', {})
    # Prefer an enabled plugin when multiple installed plugins define the same server.
    for plugin, entries in sorted(installed.items(), key=lambda item: not enabled.get(item[0], False)):
        if not entries: continue
        root = Path(entries[-1]['installPath'])
        for file in [root/'.mcp.json', root/'.claude-plugin/plugin.json', root/'plugin.json']:
            if not file.is_file(): continue
            definition = load_json(file)
            mapping = definition.get('mcpServers', definition if file.name == '.mcp.json' else {})
            if isinstance(mapping, str):
                linked = root/mapping
                mapping = load_json(linked)
                mapping = mapping.get('mcpServers', mapping)
            add(mapping, plugin, root, enabled.get(plugin, False))
    return result


def prepare_http_config(config):
    prepared = {**config, 'headers': dict(config.get('headers', {}))}
    hostname = urlsplit(config['url']).hostname
    env = {**os.environ, **config.get('env', {})}
    names = {name.lower() for name in prepared['headers']}
    if hostname == 'mcp.context7.com' and 'context7_api_key' not in names:
        key = env.get('CONTEXT7_API_KEY')
        if not key and os.name == 'nt':
            # Read only this configured user variable, so a newly supplied key
            # works without restarting Desktop Commander's parent process.
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as registry:
                    key = winreg.QueryValueEx(registry, 'CONTEXT7_API_KEY')[0]
            except OSError: pass
        if key: prepared['headers']['CONTEXT7_API_KEY'] = key
    if hostname == 'huggingface.co' and 'authorization' not in names:
        token = env.get('HF_TOKEN') or env.get('HUGGING_FACE_HUB_TOKEN')
        if not token and shutil.which('hf'):
            try:
                # Capture locally: never print the token or transfer it to the cloud.
                auth = subprocess.run([shutil.which('hf'), 'auth', 'token'], capture_output=True,
                                      text=True, encoding='utf-8', timeout=15)
                value = auth.stdout.strip()
                if auth.returncode == 0 and re.fullmatch(r'hf_[A-Za-z0-9._~+/=\-]+', value): token = value
            except (OSError, subprocess.TimeoutExpired): pass
        if token: prepared['headers']['Authorization'] = 'Bearer ' + token
    return prepared


async def http_call(config, tool, arguments, timeout):
    from mcp import ClientSession
    from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
    config = prepare_http_config(config)
    async with asyncio.timeout(timeout):
        async with create_mcp_http_client(headers=config.get('headers')) as client:
            async with streamable_http_client(config['url'], http_client=client) as streams:
                async with ClientSession(streams[0], streams[1]) as session:
                    await session.initialize()
                    response = await session.call_tool(tool, arguments or {}) if tool else await session.list_tools()
                    data = response.model_dump(mode='json', by_alias=True, exclude_none=True)
                    if not tool:
                        cursor = data.get('nextCursor')
                        while cursor:
                            from mcp import types
                            page = await session.list_tools(params=types.PaginatedRequestParams(cursor=cursor))
                            page_data = page.model_dump(mode='json', by_alias=True, exclude_none=True)
                            data.setdefault('tools', []).extend(page_data.get('tools', []))
                            cursor = page_data.get('nextCursor')
                        data.pop('nextCursor', None)
                    return data


def run(name, entry, tool=None, arguments=None, timeout=60):
    if entry['missing_env']:
        return {'server': name, 'origin': entry['origin'], 'error':
                {'type': 'MissingEnvironment', 'variables': entry['missing_env']}}
    config = entry['config']
    transport = config.get('type', 'http' if config.get('url') else 'stdio')
    if transport == 'stdio':
        response = run_server(name, config, tool, arguments, timeout)
    elif transport in {'http', 'streamable-http'}:
        try:
            response = {'server': name, 'result': asyncio.run(http_call(config, tool, arguments, timeout))}
        except Exception as error:
            # Avoid revealing credential-bearing headers or endpoint query parameters.
            leaves = []
            def collect(exc):
                if isinstance(exc, BaseExceptionGroup):
                    for child in exc.exceptions: collect(child)
                else:
                    status = getattr(getattr(exc, 'response', None), 'status_code', None)
                    leaves.append({'type': type(exc).__name__, **({'http_status': status} if status else {})})
            collect(error)
            response = {'server': name, 'error': {'type': type(error).__name__,
                        'message': 'HTTP MCP connection or initialization failed', 'causes': leaves}}
    else:
        response = {'server': name, 'error': {'type': 'UnsupportedTransport', 'transport': transport}}
    return {**response, 'origin': entry['origin']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, default=Path.home())
    parser.add_argument('--server', default='all')
    parser.add_argument('--tool')
    parser.add_argument('--arguments-file', type=Path)
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--summary', action='store_true')
    args = parser.parse_args()
    servers = load_servers(args.home)
    if args.server == 'all':
        selected = {k: v for k, v in servers.items() if k != 'windows-mcp'}
        if args.tool: parser.error('Select one server for a tool call')
    else:
        if args.server not in servers: parser.error('Unknown server')
        if args.server == 'windows-mcp': parser.error('Windows MCP excluded by user preference')
        selected = {args.server: servers[args.server]}
    arguments = load_json(args.arguments_file) if args.arguments_file else {}
    if not isinstance(arguments, dict): parser.error('Tool arguments must be a JSON object')
    logging.disable(logging.CRITICAL)
    if args.list:
        result = [{'server': name, 'origin': v['origin'], 'transport': v['config'].get('type', 'stdio'),
                   'enabled_in_claude': v['enabled_in_claude'], 'missing_env': v['missing_env']} for name, v in selected.items()]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(run, name, entry, args.tool, arguments, args.timeout) for name, entry in selected.items()]
            results = [f.result() for f in futures]
        result = results if args.server == 'all' else results[0]
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    if args.summary and not args.list:
        values = result if isinstance(result, list) else [result]
        result = [{'server': v['server'], 'origin': v['origin'], **({'error': v['error']} if 'error' in v else
                  {'tools': [t['name'] for t in v['result'].get('tools', [])]})} for v in values]
    print(json.dumps(result, ensure_ascii=True), flush=True)


if __name__ == '__main__': main()
