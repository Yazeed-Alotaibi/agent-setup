#!/usr/bin/env python3
"""Export selected agent configuration, never accounts, sessions or auth files."""
import argparse, collections, datetime, hashlib, json, os, pathlib, re, shutil, sys, tomllib

SKIP_DIRS = {'.git','node_modules','.venv','venv','__pycache__','.pytest_cache','.mypy_cache','.trash','sessions','session-data','logs','telemetry','backups','history','memories','dist-info'}
SKIP_NAMES = {'auth.json','.credentials.json','credentials.json','credentials','cookies.json','cookies.txt','token.json','tokens.json','oauth.json','.ds_store','.npmrc','.pypirc'}
TEXT_EXT = {'.md','.txt','.rst','.json','.toml','.yaml','.yml','.py','.js','.mjs','.cjs','.ts','.tsx','.jsx','.sh','.bash','.zsh','.ps1','.psm1','.cmd','.bat','.rules','.conf','.cfg','.ini','.xml','.html','.css','.scss','.svg','.csv','.sql','.j2','.jinja','.jinja2','.r','.go','.rs','.lock','.example'}
BINARY_EXT = {'.png','.jpg','.jpeg','.gif','.webp','.ico','.woff','.woff2','.ttf','.otf','.pdf','.docx','.xlsx','.pptx'}
CODE_EXT = {'.py','.pyi','.js','.mjs','.cjs','.ts','.tsx','.jsx','.rs','.go','.sh','.bash','.zsh','.ps1','.psm1','.cmd','.bat','.r','.sql','.html','.xml','.j2','.jinja','.jinja2','.css','.scss','.svg'}
SECRET_KEY = re.compile(r'(?i)(?:^|[_-])(?:api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|bearer[_-]?token|service[_-]?role[_-]?key|password|client[_-]?secret|private[_-]?key|authorization|secret|credentials?|token|cookies?)$|^(?:apiKey|accessToken|refreshToken|authToken|clientSecret|privateKey|bearerToken)$')
TOKENS = [re.compile(r'\b(?:sk-(?:ant-|proj-|or-v1-)?[A-Za-z0-9_\-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{15,}|AIza[A-Za-z0-9_-]{25,})\b'),re.compile(r'\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b')]
ASSIGN = re.compile(r'''(?im)((?:[A-Z_]*(?:API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PASSWORD)[A-Z_]*|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|authorization)\s*["']?\s*[:=]\s*["'])([^"'\r\n]{8,})(["'])''')
UNQUOTED_ASSIGN = re.compile(r'(?im)^(\s*(?:export\s+)?(?:[A-Z_]*(?:API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PASSWORD)[A-Z_]*|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|authorization)\s*[:=]\s*)([^\s\'"#$][^\s#]*)(\s*(?:#.*)?)$')
PLACEHOLDER = re.compile(r'^(?:\$\{|__|<|YOUR_|your[-_]|example|test|dummy|changeme|REPLACE)',re.I)

class Exporter:
 def __init__(self,home,out):
  self.home,self.out=home.resolve(),out.resolve(); self.skipped=[];self.redactions=[];self.required=set();self.files={};self.plugins=[];self.mcps=[];self.known_secrets=set()
 def placeholder(self,key):
  name=re.sub('[^A-Z0-9_]+','_',key.upper()).strip('_')
  if not name or name[0].isdigit():name='AGENT_'+name
  self.required.add(name);return '${'+name+'}'
 def clean_text(self,text,origin,assignments=None):
  source_code=pathlib.PurePath(origin).suffix.lower() in CODE_EXT or pathlib.PurePath(origin).name.lower() in {'dockerfile','makefile'}
  if assignments is None:assignments=not source_code
  for value in sorted(self.known_secrets,key=len,reverse=True):
   if value in text:
    text=text.replace(value,self.placeholder('REDACTED_SECRET'))
    self.redactions.append({'path':origin,'kind':'known-config-secret'})
  for spelling in sorted({str(self.home),str(self.home).replace('\\','\\\\'),self.home.as_posix(),str(self.home).replace('\\','/')},key=len,reverse=True):text=text.replace(spelling,'__AGENT_HOME__')
  text=re.sub(r'(?i)/c/users/pc','__AGENT_HOME__',text)
  for pat in TOKENS:
   text,n=pat.subn('${REDACTED_SECRET}',text)
   if n:self.redactions.append({'path':origin,'kind':'token-pattern','count':n});self.required.add('REDACTED_SECRET')
  text=re.sub(r'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----[\s\S]*?-----END (?:[A-Z ]+ )?PRIVATE KEY-----',lambda m:self.placeholder('PRIVATE_KEY'),text)
  # Source is executable syntax, not key/value configuration. Regex assignment
  # heuristics can mistake indexing, callbacks and quoted templates for secrets.
  # Only known actual config values and strong token formats are scrubbed here.
  if source_code:return text
  def assignment(m):
   value=m[2]
   if PLACEHOLDER.match(value) or any(x in value for x in ['process.env','os.environ','getenv(','${']):return m[0]
   self.redactions.append({'path':origin,'kind':'credential-assignment','count':1})
   key=re.sub(r'[^A-Za-z0-9_]','',m[1].split(':')[0].split('=')[0])
   return m[1]+self.placeholder(key)+m[3]
  if assignments:text=ASSIGN.sub(assignment,text)
  def unquoted(m):
   if PLACEHOLDER.match(m[2]) or m[2].lower() in {'true','false','none','null'}:return m[0]
   key=re.sub(r'[^A-Za-z0-9_]','',m[1].split(':')[0].split('=')[0].removeprefix('export '))
   self.redactions.append({'path':origin,'kind':'unquoted-credential-assignment'})
   # TOML needs quoted placeholders, while YAML and shell accept them too.
   return m[1]+'"'+self.placeholder(key)+'"'+m[3]
  if assignments:text=UNQUOTED_ASSIGN.sub(unquoted,text)
  text=re.sub(r'(?i)(https?://)[^\s/@:]+:[^\s/@]+@',r'\1${URL_USER}:${URL_PASSWORD}@',text)
  text=re.sub(r'(?i)([?&](?:api[_-]?key|token|access_token|secret)=)[^\s&"\'<>]+',lambda m:m[1]+self.placeholder('MCP_URL_TOKEN'),text)
  return text
 def clean_obj(self,obj,origin,key=''):
  if isinstance(obj,dict):
   return {k:self.clean_obj(v,origin,k) for k,v in obj.items()}
  if isinstance(obj,list):return [self.clean_obj(v,origin,key) for v in obj]
  if isinstance(obj,(int,float)) and not isinstance(obj,bool) and SECRET_KEY.search(key):return self.placeholder(key)
  if isinstance(obj,str):
   if SECRET_KEY.search(key) and not key.endswith(('env_var','env_key','_env')) and obj and not PLACEHOLDER.match(obj):
    self.redactions.append({'path':origin,'kind':'sensitive-field','field':key});return self.placeholder(key)
   return self.clean_text(obj,origin,assignments=False)
  return obj
 def collect_secrets(self,obj,key=''):
  """Remember actual config secret values to scrub duplicate occurrences elsewhere."""
  if isinstance(obj,dict):
   for k,v in obj.items():self.collect_secrets(v,k)
  elif isinstance(obj,list):
   for v in obj:self.collect_secrets(v,key)
  elif isinstance(obj,str) and len(obj)>=8 and SECRET_KEY.search(key) and not key.endswith(('env_var','env_key','_env')) and not PLACEHOLDER.match(obj):self.known_secrets.add(obj)
 def write(self,rel,data):
  dest=self.out/rel;dest.parent.mkdir(parents=True,exist_ok=True)
  if isinstance(data,str):data=data.encode('utf-8')
  dest.write_bytes(data);self.files[rel]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
 def json(self,rel,obj):self.write(rel,json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
 def read_json(self,path):
  try:return json.loads(path.read_text(encoding='utf-8-sig'))
  except (OSError,ValueError):return {}
 def copy(self,src,rel,seen=None):
  seen=set() if seen is None else seen
  try:
   resolved=src.resolve()
   if not resolved.is_relative_to(self.home):self.skipped.append({'path':str(src),'reason':'outside-source-home'});return
   if src.is_dir():
    if resolved in seen:return
    seen=seen|{resolved}
    for p in sorted(src.iterdir()):
     if p.name.lower() in SKIP_DIRS:continue
     self.copy(p,rel+'/'+p.name,seen)
    return
   if not src.is_file():return
   name=src.name.lower(); ext=src.suffix.lower()
   if name=='.gitattributes':rel += '.snapshot'
   if name in SKIP_NAMES or re.search(r'(^|[._-])(?:secrets?|credentials?|cookies|tokens?|oauth)[._-](?:json|ya?ml|toml|txt)$',name) or (name.startswith('.env') and name not in {'.env.example','.env.template'}) or re.search(r'(\.bak|\.backup|\.sqlite|\.jsonl|\.log|\.pem|\.p12|\.pfx|\.key|\.pyc|\.exe|\.dll|\.zip|\.db)(?:$|[.-])',name):return
   if src.stat().st_size>3*1024*1024:self.skipped.append({'path':rel,'reason':'larger-than-3MiB-reinstall-dependency'});return
   if ext not in TEXT_EXT|BINARY_EXT and name not in {'license','notice','copying','dockerfile','makefile','.gitignore','.gitattributes'}:
    self.skipped.append({'path':rel,'reason':'non-source-extension'});return
   data=src.read_bytes()
   if ext in BINARY_EXT:self.write(rel,data);return
   try:text=data.decode('utf-8-sig')
   except UnicodeDecodeError:self.skipped.append({'path':rel,'reason':'not-utf8-source'});return
   if ext=='.json':
    try:text=json.dumps(self.clean_obj(json.loads(text),rel),ensure_ascii=False,indent=2)+'\n'
    except ValueError:text=self.clean_text(text,rel)
   else:text=self.clean_text(text,rel)
   self.write(rel,text)
  except OSError as e:self.skipped.append({'path':rel,'reason':type(e).__name__})
 def plugin(self,host,id,path,source=None,enabled=True,version=None,host_managed=False):
  safe=re.sub('[^a-zA-Z0-9_.-]','_',id)
  rel=f'bundle/plugins/{host}/{safe}'
  if path.exists():self.copy(path,rel)
  self.plugins.append({'host':host,'id':id,'name':id.split('@')[0],'marketplace':id.split('@')[-1] if '@' in id else 'local','source':self.clean_text(source,'plugin-source') if source else None,'version':version,'enabled':enabled,'snapshot':rel if path.exists() else None,'host_managed':host_managed})
 def mcp(self,host,name,cfg,source,classification=None):
  cfg=self.clean_obj(cfg,source)
  s=json.dumps(cfg)
  if not classification:
   if name=='node_repl':classification='host-managed'
   elif name=='windows-mcp':classification='windows-only'
   elif '__AGENT_HOME__' in s or 'localhost' in s or '127.0.0.1' in s:classification='local-dependency'
   else:classification='portable'
  self.mcps.append({'host':host,'name':name,'config':cfg,'source':source,'classification':classification,'required_env':sorted(set(re.findall(r'\$\{([A-Z0-9_]+)\}',s)))})
 def run(self):
  claude=self.read_json(self.home/'.claude/settings.json')
  claude_global=self.read_json(self.home/'.claude.json')
  cmcp=claude_global.get('mcpServers',{})
  codex=tomllib.loads((self.home/'.codex/config.toml').read_text(encoding='utf-8-sig'))
  desktop=self.read_json(self.home/'AppData/Roaming/Claude/claude_desktop_config.json')
  for obj in [claude,self.read_json(self.home/'.claude/settings.local.json'),cmcp,codex,desktop]:self.collect_secrets(obj)
  for project in claude_global.get('projects',{}).values():self.collect_secrets(project.get('mcpServers',{}))
  for family,dirs in {'.claude':['skills','agents','commands','rules','hooks','scripts','mcp-configs'],'.codex':['skills','agents','prompts','rules','hooks','tools','omx-opt-in'],'.agents':['skills']}.items():
   for d in dirs:self.copy(self.home/family/d,f'bundle/home/{family}/{d}')
  for name in ['.claude/CLAUDE.md','.claude/AGENTS.md','.claude/settings.json','.claude/settings.local.json','.claude/statusline-command.sh','.claude/plugin.json','.claude/marketplace.json','.codex/AGENTS.md','.codex/config.toml','.codex/hooks.json','.codex/home-AGENTS.md','.codex/omx.config.toml','.codex/openai-subscription-models.json','.codex/opencode-go-models.json']:
   self.copy(self.home/name,'bundle/home/'+name)
  for name in ['.claude/.agents/skills','.orca/agent-hooks']:
   self.copy(self.home/name,'bundle/home/'+name)
  for path in (self.home/'.codex').glob('*.config.toml'):self.copy(path,'bundle/home/.codex/'+path.name)
  self.json('bundle/config/claude-mcp.json',self.clean_obj({'mcpServers':cmcp},'claude-global-mcp'))
  self.json('bundle/config/codex.json',self.clean_obj(codex,'codex-config'))
  for k,v in cmcp.items():self.mcp('claude',k,v,'claude-global-mcp')
  # Project-scoped definitions are references, not automatically promoted to globals.
  for project,entry in claude_global.get('projects',{}).items():
   for k,v in entry.get('mcpServers',{}).items():
    self.mcp('template',k,v,self.clean_text('claude-project:'+project,'project-mcp-path'),'template')
  for k,v in codex.get('mcp_servers',{}).items():self.mcp('codex',k,v,'codex-config')
  if desktop:self.json('bundle/config/claude-desktop.json',self.clean_obj(desktop,'claude-desktop'))
  for k,v in desktop.get('mcpServers',{}).items():self.mcp('claude-desktop',k,v,'claude-desktop')
  installed=self.read_json(self.home/'.claude/plugins/installed_plugins.json').get('plugins',{})
  markets=self.read_json(self.home/'.claude/plugins/known_marketplaces.json')
  self.json('manifests/claude-marketplaces.json',self.clean_obj(markets,'claude-marketplaces'))
  for pid,versions in installed.items():
   if not versions:continue
   version=max(versions,key=lambda v:v.get('lastUpdated',v.get('installedAt','')));m=markets.get(pid.split('@')[-1],{}).get('source',{})
   source=m.get('repo') or m.get('url')
   self.plugin('claude',pid,pathlib.Path(version['installPath']),source,claude.get('enabledPlugins',{}).get(pid,True),version.get('version'))
  # Local Codex plugins and cached plugins, one newest source snapshot per plugin identity.
  candidates={}
  root=self.home/'.codex/plugins'
  for current,dirs,files in os.walk(root,followlinks=False):
   dirs[:]=[x for x in dirs if x.lower() not in SKIP_DIRS and x not in {'.marketplace-plugin-source-staging','.plugin-appserver','.remote-plugin-install-staging'}]
   p=pathlib.Path(current)
   manifests=[p/'.codex-plugin/plugin.json',p/'.claude-plugin/plugin.json']
   mf=next((x for x in manifests if x.exists()),None)
   if not mf:continue
   doc=self.read_json(mf);name=doc.get('name',p.name)
   rel=p.relative_to(root).parts
   market=rel[1] if rel[0]=='cache' and len(rel)>1 else 'local'
   pid=name+'@'+market
   if pid not in candidates or p.stat().st_mtime>candidates[pid][0].stat().st_mtime:candidates[pid]=(p,doc)
   dirs[:]=[]
  for pid,(p,doc) in sorted(candidates.items()):
   market=pid.split('@')[-1];m=codex.get('marketplaces',{}).get(market,{})
   host_managed=market.startswith('openai-')
   source=m.get('source') if m.get('source_type')=='git' else None
   self.plugin('codex',pid,p,source,codex.get('plugins',{}).get(pid,{}).get('enabled',False),doc.get('version'),host_managed)
  self.json('manifests/codex-marketplaces.json',self.clean_obj(codex.get('marketplaces',{}),'codex-marketplaces'))
  # Read-only templates are retained even when not installed/enabled.
  for base in [self.out/'bundle/plugins',self.out/'bundle/home/.claude/mcp-configs']:
   for path in base.rglob('*.json'):
    if path.name not in {'.mcp.json','mcp.json','mcp-servers.json','plugin.json'} and 'mcp-configs' not in path.parts:continue
    obj=self.read_json(path)
    if not isinstance(obj,dict):continue
    configs=obj.get('mcpServers',{})
    if not isinstance(configs,dict):continue
    if not configs and path.name=='.mcp.json':configs=obj
    for k,v in configs.items():
     if isinstance(v,dict) and any(x in v for x in ['command','url']):self.mcp('template',k,v,path.relative_to(self.out).as_posix(),'template')
  for host in ['claude','codex']:
   self.mcp(host,'remote-desktop-commander',{'type':'http','url':'https://mcp.desktopcommander.app/mcp'},'added-per-user-request','portable')
   self.mcp(host,'desktop-commander',{'command':'npx','args':['-y','@wonderwhy-er/desktop-commander@latest']},'added-per-user-request','portable')
  self.json('manifests/plugins.json',self.plugins);self.json('manifests/mcps.json',self.mcps)
  self.json('manifests/redactions.json',self.redactions);self.json('manifests/excluded.json',self.skipped)
  skill_files=list((self.out/'bundle').rglob('SKILL.md'))
  self.json('manifests/skills.json',[{'path':p.relative_to(self.out).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in skill_files])
  self.json('manifests/export.json',{'exported_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_device':'DESKTOP-7OV7VAT','source_home':'__AGENT_HOME__','counts':{'files':len(self.files),'skill_definitions':len(skill_files),'plugins':dict(collections.Counter(x['host'] for x in self.plugins)),'mcp_definitions':len(self.mcps),'redactions':len(self.redactions),'excluded':len(self.skipped)},'required_env':sorted(self.required),'scope':'Selected current configuration and plugin/skill source; excludes credentials, history, sessions, memory and installed runtime binaries.'})
  self.json('manifests/checksums.json',self.files)
  print(json.dumps(self.read_json(self.out/'manifests/export.json'),indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--home',type=pathlib.Path,default=pathlib.Path.home());p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if (a.out/'manifests/export.json').exists():raise SystemExit('Refusing to overwrite completed export; choose a fresh output directory.')
 Exporter(a.home,a.out).run()
