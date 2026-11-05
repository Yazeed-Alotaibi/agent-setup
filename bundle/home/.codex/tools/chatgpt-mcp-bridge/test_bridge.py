import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BRIDGE = Path(__file__).with_name('chatgpt_mcp_bridge.py')
SERVER = '''import sys,json,time
for line in sys.stdin:
 q=json.loads(line); method=q['method']
 if 'id' not in q: continue
 if method=='initialize': result={'protocolVersion':'2024-11-05','capabilities':{'tools':{}},'serverInfo':{'name':'test','version':'1'}}
 elif method=='tools/list': result={'tools':[{'name':'echo','inputSchema':{'type':'object'}}]}
 elif method=='tools/call':
  if q['params']['name']=='slow': time.sleep(5)
  if q['params']['name']=='fail':
   print(json.dumps({'jsonrpc':'2.0','id':q['id'],'error':{'code':-32602,'message':'invalid test arguments'}}),flush=True);continue
  result={'content':[{'type':'text','text':q['params']['arguments']['text']}]}
 else: continue
 print(json.dumps({'jsonrpc':'2.0','id':q['id'],'result':result}),flush=True)
'''

class BridgeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        server = self.root/'server.py'
        server.write_text(SERVER)
        self.config = self.root/'config.toml'
        self.config.write_text('[mcp_servers.test]\ncommand = '+json.dumps(sys.executable)+'\nargs = ['+json.dumps(str(server))+']\n')

    def run_bridge(self, *args):
        p = subprocess.run([sys.executable,str(BRIDGE),'--config',str(self.config),'--server','test',*args],capture_output=True,text=True,timeout=15)
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def test_lists_real_server_tools(self):
        result = self.run_bridge()
        self.assertEqual(result['result']['tools'][0]['name'],'echo')

    def test_calls_tool_and_preserves_argument_characters(self):
        value = 'literal $() `quotes` "hello"\nsecond line'
        args = self.root/'args.json'
        args.write_text(json.dumps({'text':value}))
        result = self.run_bridge('--tool','echo','--arguments-file',str(args))
        self.assertEqual(result['result']['content'][0]['text'],value)

    def test_reports_protocol_error(self):
        result = self.run_bridge('--tool','fail')
        self.assertEqual(result['error']['code'],-32602)

    def test_times_out_without_hanging(self):
        result = self.run_bridge('--tool','slow','--timeout','0.5')
        self.assertEqual(result['error']['type'],'TimeoutError')

    @unittest.skipUnless(os.name == 'nt', 'Windows batch launcher')
    def test_launches_batch_command_from_path_with_spaces(self):
        folder = self.root/'path with spaces'
        folder.mkdir()
        launcher = folder/'server.cmd'
        launcher.write_text('@echo off\n"'+sys.executable+'" "'+str(self.root/'server.py')+'"\n')
        self.config.write_text('[mcp_servers.test]\ncommand = '+json.dumps(str(launcher))+'\n')
        result = self.run_bridge()
        self.assertEqual(result['result']['tools'][0]['name'],'echo')

if __name__ == '__main__': unittest.main()
