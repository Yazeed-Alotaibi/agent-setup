#!/usr/bin/env python3
"""Validate published snapshot without displaying possible secret values."""
import hashlib,json,pathlib,re,sys,tomllib,collections
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from export_pc import TOKENS,SKIP_NAMES

def verify():
 issues=[];count=0;total=0;exts=collections.Counter()
 checksum=ROOT/'manifests/checksums.json'
 if not checksum.exists():return [{'path':'manifests/checksums.json','reason':'missing-export'}]
 for rel,meta in json.loads(checksum.read_text(encoding='utf-8')).items():
  p=(ROOT/rel).resolve()
  if not p.is_relative_to(ROOT):issues.append({'path':rel,'reason':'path-escape'});continue
  if not p.is_file():issues.append({'path':rel,'reason':'missing'});continue
  data=p.read_bytes();count+=1;total+=len(data);exts[p.suffix]+=1
  if hashlib.sha256(data).hexdigest()!=meta['sha256']:issues.append({'path':rel,'reason':'checksum-mismatch'})
  if p.name.lower() in SKIP_NAMES:issues.append({'path':rel,'reason':'forbidden-file'})
  try:text=data.decode('utf-8')
  except UnicodeDecodeError:continue
  for pat in TOKENS:
   for m in pat.finditer(text):issues.append({'path':rel,'line':text[:m.start()].count('\n')+1,'reason':'credential-pattern'})
  if re.search(r'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----[\s\S]*?-----END (?:[A-Z ]+ )?PRIVATE KEY-----',text):issues.append({'path':rel,'reason':'private-key-marker'})
  if rel.startswith('manifests/') or rel.startswith('bundle/config/') or rel in ['bundle/home/.claude/settings.json','bundle/home/.claude/settings.local.json']:
   try:json.loads(text)
   except ValueError:issues.append({'path':rel,'reason':'invalid-json'})
  if rel=='bundle/home/.codex/config.toml':
   try:tomllib.loads(text)
   except ValueError:issues.append({'path':rel,'reason':'invalid-toml'})
 print(json.dumps({'verified_files':count,'bytes':total,'issue_count':len(issues),'issues':issues[:100]},indent=2))
 return issues
if __name__=='__main__':raise SystemExit(1 if verify() else 0)
