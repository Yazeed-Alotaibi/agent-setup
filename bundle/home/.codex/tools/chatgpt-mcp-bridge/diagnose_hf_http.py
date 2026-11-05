import asyncio,json,pathlib,logging,re
from claude_mcp_bridge import load_servers, prepare_http_config
from mcp.client.streamable_http import create_mcp_http_client
logging.disable(logging.CRITICAL)
config=prepare_http_config(load_servers(pathlib.Path.home())['huggingface-skills']['config'])
print(json.dumps({'has_auth_header':bool(config.get('headers',{}).get('Authorization'))}),flush=True)
async def check():
 async with create_mcp_http_client(headers=config.get('headers')) as client:
  response=await client.post(config['url'],headers={'Accept':'application/json, text/event-stream'},json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'connection-check','version':'1'}}})
  body=response.text[:1600]
  for value in config.get('headers',{}).values():
   body=body.replace(value,'[REDACTED]').replace(value.removeprefix('Bearer '),'[REDACTED]')
  print(json.dumps({'http_status':response.status_code,'body':body}),flush=True)
asyncio.run(check())
