import assert from 'node:assert/strict';
import {onRequest} from '../functions/mcp.js';
import {readFileSync} from 'node:fs';

const origin='https://crypto-intelligence.pages.dev';
const website=origin+'/en/?utm_source=mcp&utm_medium=referral&utm_campaign=research';
const note='Check source terms and observation timestamps. Research is not a forecast.';
const records={
  get_market_brief:['/market-brief.json',{built_at:'2026-12-25T00:00:00Z',movers:[{symbol:'ABC',value:0}]}],
  get_signal_coverage:['/signal-coverage.json',{built_at:'2026-12-25T00:00:00Z',assets:['ABC']}],
  get_spike_research:['/spike-research.json',{patterns:[{observations:0}],replication:{compared_tails:0}}],
};
const requested=[];
const env={ASSETS:{fetch:async request=>{
  requested.push(request.url);
  const record=Object.values(records).find(([path])=>request.url===origin+path);
  return record?Response.json(record[1]):new Response('Not found',{status:404});
}}};
const headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'};
function call(method,params={},id=1,override={}) {
  return onRequest({env,request:new Request(origin+'/mcp',{method:'POST',headers:{...headers,...override},
    body:JSON.stringify({jsonrpc:'2.0',id,method,params})})});
}
async function result(method,params,id) {
  const response=await call(method,params,id);
  assert.equal(response.status,200);
  assert.match(response.headers.get('Content-Type'),/^application\/json/);
  const body=await response.json();
  assert.equal(body.jsonrpc,'2.0');
  assert.equal(body.id,id??1);
  return body.result;
}
assert.deepEqual(await result('initialize',{protocolVersion:'2025-11-25'}),{
  protocolVersion:'2025-11-25',capabilities:{tools:{}},serverInfo:{name:'crypto-intelligence',version:'0.1.0'}
});
assert.deepEqual(await result('ping',{}),{});
const listed=(await result('tools/list',{})).tools;
assert.deepEqual(listed.map(t=>t.name),Object.keys(records));
for(const t of listed) {
  assert.deepEqual(t.inputSchema,{type:'object',properties:{},additionalProperties:false});
  assert.deepEqual(t.annotations,{readOnlyHint:true,destructiveHint:false,openWorldHint:true});
}
assert.match(listed[2].description,/Japanese and English evidence report links/);
const expectedLinks={
  ja:origin+'/price-move-research/?utm_source=mcp&utm_medium=referral&utm_campaign=spike_research',
  en:origin+'/en/price-move-research/?utm_source=mcp&utm_medium=referral&utm_campaign=spike_research',
};
for(const [name,[path,data]] of Object.entries(records)) {
  const response=await result('tools/call',{name,arguments:{}},name);
  assert.deepEqual(Object.keys(response),['content']);
  assert.equal(response.content.length,1);
  assert.equal(response.content[0].type,'text');
  const payload=JSON.parse(response.content[0].text);
  if(name==='get_spike_research') {
    assert.deepEqual(payload.report_links,expectedLinks);
    delete payload.report_links;
  }
  assert.deepEqual(payload,{source:origin+path,website,note,data});
}
assert.deepEqual(requested,Object.values(records).map(([path])=>origin+path));
for(const [lang,link] of Object.entries(expectedLinks)) {
  const url=new URL(link);
  assert.equal(url.origin,origin);
  assert.deepEqual(Object.fromEntries(url.searchParams),{
    utm_source:'mcp',utm_medium:'referral',utm_campaign:'spike_research'
  });
  assert.equal(url.pathname,lang==='ja'?'/price-move-research/':'/en/price-move-research/');
  assert.equal(url.hash,'');
  // Exact tracked report paths must be listed in the canonical sitemap and README.
  const sitemap=readFileSync(new URL('../data/sitemap-mirror.xml',import.meta.url),'utf8');
  const readme=readFileSync(new URL('../README.md',import.meta.url),'utf8');
  assert(sitemap.includes('<loc>'+origin+url.pathname+'</loc>'));
  assert(readme.includes(origin+url.pathname+'#volume-surge'));
}
const invalid=await call('tools/call',{name:'get_spike_research',arguments:{unexpected:true}});
assert.equal((await invalid.json()).error.code,-32602);
assert.equal((await call('tools/call',{name:'get_spike_research'},1,{Origin:'https://invalid.example'})).status,403);
assert.equal((await call('ping',{},1,{'MCP-Protocol-Version':'unknown'})).status,400);
const notification=await onRequest({env,request:new Request(origin+'/mcp',{method:'POST',headers,
  body:JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})})});
assert.equal(notification.status,202);
const unavailable=await onRequest({env:{ASSETS:{fetch:async()=>new Response('Unavailable',{status:503})}},request:new Request(origin+'/mcp',{method:'POST',headers,
  body:JSON.stringify({jsonrpc:'2.0',id:2,method:'tools/call',params:{name:'get_spike_research',arguments:{}}})})});
assert.deepEqual((await unavailable.json()).result,{isError:true,content:[{type:'text',text:'Public data unavailable.'}]});
assert.equal(requested.length,3);
console.log('PASS MCP handshake, tool schemas, prior response fields/data, bilingual source report links, UTM, canonical map, no additional asset fetch, invalid arguments/origin/version, notification and unavailable assets');
