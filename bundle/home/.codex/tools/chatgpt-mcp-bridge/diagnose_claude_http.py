import asyncio, json, logging, pathlib, re, sys
from urllib.parse import urlsplit
from claude_mcp_bridge import load_servers, http_call
logging.disable(logging.CRITICAL)
servers=load_servers(pathlib.Path.home())
for name in ['context7','huggingface-skills']:
 entry=servers[name];c=entry['config'];u=urlsplit(c['url'])
 print(json.dumps({'server':name,'host':u.hostname,'path':u.path,'header_names':list(c.get('headers',{}))}),flush=True)
 try: result=asyncio.run(http_call(c,None,None,30));print('connected',name)
 except BaseException as error:
  def show(e):
   if isinstance(e,BaseExceptionGroup):
    for child in e.exceptions:show(child)
   else:
    message=str(e)
    for value in c.get('headers',{}).values():
     if len(str(value))>8:message=message.replace(str(value),'[REDACTED]')
    message=re.sub(r'https?://[^\s]+','[endpoint]',message)
    print(json.dumps({'server':name,'type':type(e).__name__,'detail':message[:2000]}),flush=True)
  show(error)
