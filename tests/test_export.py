import importlib.util
import json
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'export_pc.py'
spec = importlib.util.spec_from_file_location('export_pc', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ExportTests(unittest.TestCase):
 def setUp(self):
  self.tmp = tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.home = pathlib.Path(self.tmp.name) / 'home'
  self.home.mkdir()
  self.out = pathlib.Path(self.tmp.name) / 'out'
  self.e = module.Exporter(self.home, self.out)

 def test_credentials_and_references(self):
  data = {'env': {'API_KEY': 'ACTUALSECRETALLUPPERCASE', 'SERVICE_ROLE_KEY': 'another-secret-value'},
          'bearer_token_env_var': 'API_KEY', 'authorization_endpoint': 'https://example.com/oauth',
          'headers': {'Authorization': 'Bearer realSecret', 'Cookie': 'session=realSecret'}}
  cleaned = self.e.clean_obj(data, 'config')
  self.assertEqual(cleaned['bearer_token_env_var'], 'API_KEY')
  self.assertEqual(cleaned['authorization_endpoint'], 'https://example.com/oauth')
  for value in ('ACTUALSECRETALLUPPERCASE', 'another-secret-value', 'Bearer realSecret', 'session=realSecret'):
   self.assertNotIn(value, json.dumps(cleaned))

 def test_known_secret_scrubs_script_and_url(self):
  self.e.collect_secrets({'env': {'GITHUB_TOKEN': 'abcdefgh-actual-opaque-token'}})
  cleaned = self.e.clean_text('fetch("https://server/abcdefgh-actual-opaque-token")', 'script')
  self.assertNotIn('abcdefgh-actual-opaque-token', cleaned)
  self.assertNotIn('password-value', self.e.clean_text('https://user:password-value@example.com', 'url'))

 def test_unquoted_secret_and_private_key(self):
  cleaned = self.e.clean_text('API_KEY=actual-opaque-value\npassword: actual-password\n-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----', 'fixture')
  self.assertNotIn('actual-opaque-value', cleaned)
  self.assertNotIn('actual-password', cleaned)
  self.assertNotIn('abc', cleaned)
  self.assertIn('${API_KEY}', cleaned)

 def test_executable_expressions_and_templates_unchanged(self):
  source = '''api_key = config['OPENAI_API_KEY']
password = lookup(lambda: "account:password")
access_token = response.json()["access_token"]
template = '<input name="api_key" value="placeholder">'
callback = lambda token: token.replace("api_key = ", "")
body = f"authorization: {api_key}"
'''
  compile(source, 'fixture.py', 'exec')
  cleaned = self.e.clean_text(source, 'bundle/skills/test/scripts/fixture.py')
  self.assertEqual(cleaned, source)
  compile(cleaned, 'cleaned.py', 'exec')
  for ext in ('.js','.mjs','.cjs','.ts','.tsx','.jsx','.rs','.go','.sh','.ps1'):
   self.assertEqual(self.e.clean_text(source, 'script'+ext), source)

 def test_code_still_scrubs_known_and_strong_tokens(self):
  self.e.collect_secrets({'API_KEY': 'opaque-actual-config-secret'})
  source = 'api_key = "opaque-actual-config-secret"\ngithub = "ghp_'+'A'*36+'"\n'
  cleaned = self.e.clean_text(source, 'script.py')
  self.assertNotIn('opaque-actual-config-secret', cleaned)
  self.assertNotIn('ghp_', cleaned)
  compile(cleaned, 'cleaned.py', 'exec')

 def test_json_command_does_not_trigger_assignment_heuristic(self):
  command = "api_key = config['OPENAI_API_KEY']"
  self.assertEqual(self.e.clean_obj({'command': command}, 'config.json')['command'], command)

 def test_copy_keeps_skill_assets_but_not_runtime_secrets(self):
  src = self.home / 'skill'
  (src / 'data').mkdir(parents=True)
  (src / 'data' / 'taxonomy.csv').write_text('one,two\n')
  (src / '.env').write_text('secret=real')
  (src / 'auth.json').write_text('{"token":"real"}')
  (src / 'service.credentials.json').write_text('{"token":"real"}')
  (src / 'SKILL.md').write_text('Use '+str(self.home)+'/scripts/run.py')
  self.e.copy(src, 'bundle/skill')
  self.assertTrue((self.out / 'bundle/skill/data/taxonomy.csv').exists())
  self.assertFalse((self.out / 'bundle/skill/auth.json').exists())
  self.assertFalse((self.out / 'bundle/skill/service.credentials.json').exists())
  self.assertFalse((self.out / 'bundle/skill/.env').exists())
  self.assertIn('__AGENT_HOME__', (self.out / 'bundle/skill/SKILL.md').read_text())

 def test_project_mcp_export_has_no_session_fields(self):
  (self.home / '.claude').mkdir()
  (self.home / '.codex').mkdir()
  (self.home / '.codex/config.toml').write_text('model = "unchanged"\n')
  (self.home / '.claude/settings.json').write_text('{}')
  (self.home / '.claude.json').write_text(json.dumps({'oauthAccount': {'token': 'not-for-export'}, 'projects': {'/repo': {'history': 'secret-history', 'mcpServers': {'test': {'url': 'https://example.com/mcp'}}}}}))
  self.e.run()
  mcps = json.loads((self.out / 'manifests/mcps.json').read_text())
  scoped = [m for m in mcps if m['name'] == 'test']
  self.assertEqual(scoped[0]['classification'], 'template')
  for path in self.out.rglob('*.json'):
   text = path.read_text()
   self.assertNotIn('not-for-export', text)
   self.assertNotIn('secret-history', text)

if __name__ == '__main__':
 unittest.main()
