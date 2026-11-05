"""Call PC-local stdio MCP servers through an authenticated terminal connection.

No listener is opened. The existing Codex configuration supplies server commands.
Tool arguments are read as JSON data and never interpolated into shell commands.
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import queue
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tomllib


def run_server(name, config, tool=None, arguments=None, timeout=45):
    process = None
    try:
        command = shutil.which(config['command']) or config['command']
        argv = [command, *config.get('args', [])]
        if os.name == 'nt' and Path(command).suffix.lower() in {'.cmd', '.bat'}:
            prefix = subprocess.list2cmdline([os.environ.get('COMSPEC', 'cmd.exe'), '/d', '/s', '/c'])
            argv = prefix + ' "' + subprocess.list2cmdline(argv) + '"'
        env = os.environ.copy()
        env.update({k: str(v) for k, v in config.get('env', {}).items()})
        with tempfile.TemporaryFile() as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=stderr, text=True, encoding='utf-8', errors='replace',
                                       env=env, cwd=config.get('cwd'), start_new_session=os.name != 'nt')
            incoming = queue.Queue()

            def read_stdout():
                try:
                    for line in process.stdout:
                        try:
                            value = json.loads(line)
                            if isinstance(value, dict): incoming.put(value)
                        except (ValueError, TypeError):
                            pass
                finally:
                    incoming.put(None)

            threading.Thread(target=read_stdout, daemon=True).start()
            deadline = time.monotonic() + timeout

            def send(message):
                process.stdin.write(json.dumps({'jsonrpc': '2.0', **message}) + '\n')
                process.stdin.flush()

            def request(identifier, method, params):
                send({'id': identifier, 'method': method, 'params': params})
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0: raise TimeoutError('MCP response timed out')
                    try: message = incoming.get(timeout=remaining)
                    except queue.Empty: raise TimeoutError('MCP response timed out') from None
                    if message is None: raise RuntimeError('MCP server closed its output before responding')
                    if message.get('id') == identifier and 'method' not in message: return message
                    if 'id' in message and 'method' in message:
                        if message['method'] == 'ping': reply = {'result': {}}
                        elif message['method'] == 'roots/list': reply = {'result': {'roots': []}}
                        else: reply = {'error': {'code': -32601, 'message': 'Client method unavailable'}}
                        send({'id': message['id'], **reply})

            initialized = request(1, 'initialize', {'protocolVersion': '2024-11-05',
                'capabilities': {'roots': {'listChanged': False}},
                'clientInfo': {'name': 'chatgpt-desktop-commander-bridge', 'version': '1.0'}})
            if 'error' in initialized: return {'server': name, 'error': initialized['error']}
            send({'method': 'notifications/initialized'})
            params = {'name': tool, 'arguments': arguments or {}} if tool else {}
            response = request(2, 'tools/call' if tool else 'tools/list', params)
            if not tool and 'result' in response:
                cursor = response['result'].get('nextCursor')
                identifier = 2
                while cursor:
                    identifier += 1
                    page = request(identifier, 'tools/list', {'cursor': cursor})
                    if 'error' in page: return {'server': name, 'error': page['error']}
                    response['result'].setdefault('tools', []).extend(page['result'].get('tools', []))
                    cursor = page['result'].get('nextCursor')
                response['result'].pop('nextCursor', None)
            return {'server': name, **{k: v for k, v in response.items() if k in {'result', 'error'}}}
    except Exception as error:
        return {'server': name, 'error': {'type': type(error).__name__, 'message': str(error)}}
    finally:
        if process is not None:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True, timeout=10)
            else:
                try: os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError: pass
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill(); process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path.home()/'.codex/config.toml')
    parser.add_argument('--server', required=True)
    parser.add_argument('--tool')
    parser.add_argument('--arguments-file', type=Path)
    parser.add_argument('--timeout', type=float, default=45)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--summary', action='store_true')
    args = parser.parse_args()
    servers = tomllib.loads(args.config.read_text(encoding='utf-8-sig')).get('mcp_servers', {})
    if args.server != 'all' and args.server not in servers: parser.error('Unknown server')
    if args.tool and args.server == 'all': parser.error('Select one server for a tool call')
    arguments = json.loads(args.arguments_file.read_text(encoding='utf-8-sig')) if args.arguments_file else {}
    if not isinstance(arguments, dict): parser.error('Tool arguments must be a JSON object')
    if args.server == 'all':
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(run_server, name, config, timeout=args.timeout) for name, config in servers.items()]
            result = [future.result() for future in futures]
    else:
        result = run_server(args.server, servers[args.server], args.tool, arguments, args.timeout)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.summary:
        values = result if isinstance(result, list) else [result]
        result = [{'server': v['server'], **({'error': v['error']} if 'error' in v else
                  {'tools': [t['name'] for t in v['result'].get('tools', [])]})} for v in values]
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__': main()
