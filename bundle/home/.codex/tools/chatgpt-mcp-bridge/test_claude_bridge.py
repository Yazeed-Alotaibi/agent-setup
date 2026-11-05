import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class ClaudeConfigTests(unittest.TestCase):
    def setUp(self):
        from claude_mcp_bridge import load_servers
        self.load_servers = load_servers
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        (self.home/'.claude/plugins').mkdir(parents=True)

    def write(self, rel, value):
        path = self.home/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(value),encoding='utf-8-sig')
        return path

    def plugin(self, name, server, enabled=True):
        root = self.home/'plugin-source'/name
        root.mkdir(parents=True,exist_ok=True)
        self.write(str(root/'.mcp.json'),{'mcpServers':server})
        self.write('.claude/plugins/installed_plugins.json',{'plugins':{name:[{'installPath':str(root)}]}})
        self.write('.claude/settings.json',{'enabledPlugins':{name:enabled},'env':{'TEST_BRIDGE_KEY':'test-value'}})
        return root

    def test_loads_bom_encoded_global_servers(self):
        self.write('.claude.json',{'mcpServers':{'example':{'command':'node','args':['server.js']}}})
        servers = self.load_servers(self.home)
        self.assertEqual(servers['example']['config']['command'],'node')

    def test_expands_plugin_root_and_settings_environment(self):
        root = self.plugin('example@local',{'example':{'command':'node','args':['${CLAUDE_PLUGIN_ROOT}/server.js'],'env':{'KEY':'${TEST_BRIDGE_KEY}'}}})
        value = self.load_servers(self.home)['example']
        self.assertEqual(value['config']['args'],[str(root)+'/server.js'])
        self.assertEqual(value['config']['env']['KEY'],'test-value')
        self.assertEqual(value['missing_env'],[])

    def test_reports_unresolved_authentication_variable(self):
        self.plugin('example@local',{'example':{'type':'http','url':'https://example.test/mcp','headers':{'Authorization':'Bearer ${BRIDGE_TEST_NONEXISTENT_TOKEN}'}}})
        value = self.load_servers(self.home)['example']
        self.assertEqual(value['missing_env'],['BRIDGE_TEST_NONEXISTENT_TOKEN'])

    def test_accepts_environment_default(self):
        self.plugin('example@local',{'example':{'command':'node','env':{'PORT':'${BRIDGE_TEST_NONEXISTENT_PORT:-37777}'}}})
        value = self.load_servers(self.home)['example']
        self.assertEqual(value['config']['env']['PORT'],'37777')
        self.assertEqual(value['missing_env'],[])

    def test_global_configuration_wins_over_plugin_duplicate(self):
        self.write('.claude.json',{'mcpServers':{'example':{'command':'global-node'}}})
        self.plugin('example@local',{'example':{'command':'plugin-node'}})
        value = self.load_servers(self.home)['example']
        self.assertEqual(value['config']['command'],'global-node')

    def test_direct_plugin_mapping_is_supported(self):
        root = self.plugin('example@local',{})
        self.write(str(root/'.mcp.json'),{'direct':{'type':'http','url':'https://example.test/mcp'}})
        self.assertEqual(self.load_servers(self.home)['direct']['config']['type'],'http')

    def test_attaches_huggingface_credentials_to_expected_host(self):
        from claude_mcp_bridge import prepare_http_config
        with patch.dict(os.environ, {'HF_TOKEN':'hf_test_value'}):
            value = prepare_http_config({'url':'https://huggingface.co/mcp'})
        self.assertEqual(value['headers']['Authorization'],'Bearer hf_test_value')

    def test_does_not_send_provider_credentials_to_another_host(self):
        from claude_mcp_bridge import prepare_http_config
        with patch.dict(os.environ, {'HF_TOKEN':'hf_test_value','CONTEXT7_API_KEY':'test_context7'}):
            value = prepare_http_config({'url':'https://huggingface.co.other.test/mcp'})
        self.assertEqual(value.get('headers',{}),{})

    def test_uses_context7_environment_key(self):
        from claude_mcp_bridge import prepare_http_config
        with patch.dict(os.environ, {'CONTEXT7_API_KEY':'test_context7'}):
            value = prepare_http_config({'url':'https://mcp.context7.com/mcp'})
        self.assertEqual(value['headers']['CONTEXT7_API_KEY'],'test_context7')

    def test_preserves_configured_authentication(self):
        from claude_mcp_bridge import prepare_http_config
        with patch.dict(os.environ, {'HF_TOKEN':'hf_replacement'}):
            value = prepare_http_config({'url':'https://huggingface.co/mcp','headers':{'Authorization':'Bearer existing'}})
        self.assertEqual(value['headers']['Authorization'],'Bearer existing')

    def test_reuses_oauth_token_returned_by_hf_cli(self):
        from claude_mcp_bridge import prepare_http_config
        env = {k:v for k,v in os.environ.items() if k not in {'HF_TOKEN','HUGGING_FACE_HUB_TOKEN'}}
        token = 'hf_oauth_header.payload.signature='
        completed = subprocess.CompletedProcess([],0,token+'\n','')
        with patch.dict(os.environ,env,clear=True), patch('claude_mcp_bridge.shutil.which',return_value='hf'), patch('claude_mcp_bridge.subprocess.run',return_value=completed):
            value = prepare_http_config({'url':'https://huggingface.co/mcp'})
        self.assertEqual(value['headers'].get('Authorization'),'Bearer '+token)


if __name__ == '__main__': unittest.main()
