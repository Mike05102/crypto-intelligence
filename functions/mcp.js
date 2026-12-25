// Stateless, read-only MCP endpoint. Static assets only; no external API calls.
const versions = new Set(["2025-03-26","2025-06-18","2025-11-25"]);
const tools = [
  ["get_market_brief","/market-brief.json","Dated crypto market briefing"],
  ["get_signal_coverage","/signal-coverage.json","Coverage of eight research signals"],
  ["get_spike_research","/spike-research.json","Historical gain/loss signal research; includes Japanese and English evidence report links"]
];
const origin = "https://crypto-intelligence.pages.dev";
const json = (body,status=200) => new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
export async function onRequest({request,env}) {
  const incomingOrigin=request.headers.get("Origin");
  if(incomingOrigin && incomingOrigin!==origin) return json({error:"Origin not permitted"},403);
  if(request.method!=="POST") return new Response(null,{status:405,headers:{Allow:"POST"}});
  if(!request.headers.get("Content-Type")?.toLowerCase().startsWith("application/json")) return json({error:"JSON required"},415);
  const accept=request.headers.get("Accept")||"";
  if(accept && !accept.includes("application/json") && !accept.includes("*/*")) return json({error:"JSON response required"},406);
  let msg;
  try {
    const reader=request.body.getReader();let n=0;const chunks=[];
    while(true){const {done,value}=await reader.read();if(done)break;n+=value.length;if(n>16384){await reader.cancel();return json({error:"Request too large"},413)}chunks.push(value)}
    const bytes=new Uint8Array(n);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length}
    msg=JSON.parse(new TextDecoder().decode(bytes));
  }catch{return json({jsonrpc:"2.0",id:null,error:{code:-32700,message:"Parse error"}},400)}
  if(!msg || Array.isArray(msg) || msg.jsonrpc!=="2.0" || typeof msg.method!=="string")return json({jsonrpc:"2.0",id:null,error:{code:-32600,message:"Invalid request"}},400);
  if(!Object.hasOwn(msg,"id"))return new Response(null,{status:202});
  const result=value=>json({jsonrpc:"2.0",id:msg.id,result:value});
  const error=(code,message)=>json({jsonrpc:"2.0",id:msg.id,error:{code,message}});
  const p=msg.params??{};
  if(typeof p!=="object" || Array.isArray(p))return error(-32602,"Invalid params");
  if(msg.method==="initialize")return result({protocolVersion:versions.has(p.protocolVersion)?p.protocolVersion:"2025-11-25",capabilities:{tools:{}},serverInfo:{name:"crypto-intelligence",version:"0.1.0"}});
  const version=request.headers.get("MCP-Protocol-Version");
  if(version&&!versions.has(version))return json({error:"Unsupported protocol version"},400);
  if(msg.method==="ping")return result({});
  if(msg.method==="tools/list")return result({tools:tools.map(([name,,description])=>({name,description,inputSchema:{type:"object",properties:{},additionalProperties:false},annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:true}}))});
  if(msg.method!=="tools/call")return error(-32601,"Method not found");
  const tool=tools.find(t=>t[0]===p.name);
  if(!tool || (p.arguments!==undefined && (!p.arguments || typeof p.arguments!=="object" || Array.isArray(p.arguments) || Object.keys(p.arguments).length)))return error(-32602,"Invalid tool arguments");
  try {
    const response=await env.ASSETS.fetch(new Request(new URL(tool[1],request.url)));
    if(!response.ok)throw Error("Unavailable");
    const raw=await response.text();if(raw.length>8388608)throw Error("Too large");
    const data=JSON.parse(raw);
    const payload={source:origin+tool[1],website:origin+"/en/?utm_source=mcp&utm_medium=referral&utm_campaign=research",note:"Check source terms and observation timestamps. Research is not a forecast.",data};
    if(tool[0]==="get_spike_research") {
      const query="?utm_source=mcp&utm_medium=referral&utm_campaign=spike_research";
      payload.report_links={ja:origin+"/price-move-research/"+query,en:origin+"/en/price-move-research/"+query};
    }
    return result({content:[{type:"text",text:JSON.stringify(payload)}]});
  }catch{return result({isError:true,content:[{type:"text",text:"Public data unavailable."}]})}
}
