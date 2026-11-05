import json,pathlib,shutil,subprocess,re
root=pathlib.Path.home()/'.codex/tools/chatgpt-mcp-bridge'
(root/'empty-mcp.json').write_text(json.dumps({'mcpServers':{}}))
command=[shutil.which('claude'),'--bare','--settings',str(pathlib.Path.home()/'.claude/settings.json'),'-p','Reply with exactly READY.','--tools','','--strict-mcp-config','--mcp-config',str(root/'empty-mcp.json'),'--no-session-persistence','--max-turns','1','--max-budget-usd','0.05','--output-format','json']
p=subprocess.Popen(command,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
try:
 out,err=p.communicate(timeout=75)
 try:d=json.loads(out)
 except ValueError:d={'is_error':True,'result':(out or err)[-1000:]}
 result={'exit_code':p.returncode,'is_error':d.get('is_error',False),'result':str(d.get('result',''))[:1000],'total_cost_usd':d.get('total_cost_usd'),'models':list(d.get('modelUsage',{}))}
except subprocess.TimeoutExpired:
 subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)
 p.communicate()
 result={'is_error':True,'error':'Claude connection test timed out after 75 seconds'}
result['result']=re.sub(r'sk-[A-Za-z0-9_-]{16,}','[REDACTED]',result.get('result',''))
(root/'claude-cli-smoke-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
