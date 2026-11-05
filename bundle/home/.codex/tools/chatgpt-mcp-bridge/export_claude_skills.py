import base64, hashlib, json, os, pathlib, re, zipfile
home = pathlib.Path.home()
root = home/'.codex/tools/chatgpt-mcp-bridge'
claude = home/'.claude'
load = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
settings = load(claude/'settings.json')
installed = load(claude/'plugins/installed_plugins.json')['plugins']
skipdirs = {'node_modules','.git','__pycache__','.venv','venv','dist','build'}
extensions = {'.md','.yaml','.yml','.py','.js','.mjs','.cjs','.ts','.tsx','.sh','.ps1','.json','.toml','.txt','.html','.css','.sql','.j2','.jinja','.csv'}
patterns = [
 (re.compile(r'sk-[A-Za-z0-9_-]{24,}'), '[REDACTED]'),
 (re.compile(r'gh[pousr]_[A-Za-z0-9]{30,}'), '[REDACTED]'),
 (re.compile(r'(?im)^([^\n]*(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|client[_-]?secret)\s*[:=]\s*)["\x27]?([A-Za-z0-9_./+-]{16,})["\x27]?\s*[,;]?\s*$'), r'\1[REDACTED]'),
 (re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'), '[REDACTED PRIVATE KEY]')
]
catalog = {'skills':[], 'plugins':[], 'files':[], 'redacted_files':[], 'skipped_files':[]}
seen_archive = set()
archive = root/'claude-skills-export.zip'
def add_tree(z, source, prefix, plugin=None):
 if not source.exists(): return
 visited=set()
 for current,dirs,files in os.walk(source,followlinks=True):
  physical=os.path.realpath(current)
  if physical in visited: dirs[:]=[];continue
  visited.add(physical);dirs[:]=[d for d in dirs if d not in skipdirs]
  for name in files:
   p=pathlib.Path(current)/name
   if p.suffix.lower() not in extensions or name.lower() in {'.env','auth.json','credentials.json','settings.json','settings.local.json','.mcp.json'}: continue
   if any(x in name.lower() for x in ['credential','token-cache','package-lock','pnpm-lock']):continue
   arc=(pathlib.PurePosixPath(prefix)/p.relative_to(source).as_posix()).as_posix()
   if arc in seen_archive: continue
   try:
    if p.stat().st_size>2_000_000:catalog['skipped_files'].append(arc);continue
    text=p.read_text(encoding='utf-8-sig')
   except (OSError,UnicodeError):catalog['skipped_files'].append(arc);continue
   original=text
   for pattern,replacement in patterns:text=pattern.sub(replacement,text)
   if text!=original:catalog['redacted_files'].append(arc)
   data=text.encode();z.writestr(arc,data);seen_archive.add(arc)
   catalog['files'].append({'path':arc,'sha256':hashlib.sha256(data).hexdigest()})
   if name=='SKILL.md':
    desc=''
    match=re.search(r'^description:\s*(.*)',text,re.M)
    if match:desc=match.group(1).strip()[:700]
    catalog['skills'].append({'name':p.parent.name,'plugin':plugin,'description':desc,'archive_path':arc,'pc_path':str(p)})
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 add_tree(z,claude/'skills','user/skills')
 for dirname in ['commands','agents','rules']:
  add_tree(z,claude/dirname,'user/'+dirname)
 for name,entries in installed.items():
  entry=entries[-1];p=pathlib.Path(entry['installPath']);slug=re.sub(r'[^A-Za-z0-9_.-]','--',name)
  catalog['plugins'].append({'name':name,'version':entry.get('version'),'pc_root':str(p),'enabled_in_claude':settings.get('enabledPlugins',{}).get(name,False),'exists':p.is_dir(),'archive_root':'plugins/'+slug})
  for dirname in ['skills','commands','agents','references']:
   add_tree(z,p/dirname,'plugins/'+slug+'/'+dirname,plugin=name)
 z.writestr('catalog.json',json.dumps(catalog,ensure_ascii=True,indent=2))
b64=base64.b64encode(archive.read_bytes()).decode()
chunks=[b64[i:i+32768] for i in range(0,len(b64),32768)]
(root/'claude-skills-export.b64').write_text('\n'.join(chunks)+'\n',encoding='ascii')
print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'chunks':len(chunks),'skills':len(catalog['skills']),'plugins':len(catalog['plugins']),'files':len(catalog['files']),'redacted_files':len(catalog['redacted_files']),'skipped_files':len(catalog['skipped_files'])}),flush=True)
