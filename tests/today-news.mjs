import assert from 'node:assert/strict';
import {featuredHeadlines, jstDay, newsAvailability, recentHeadlines} from '../web/today-news.mjs';

const rows = [
  {id:'yesterday', published_at:'2026-12-10T14:59:59Z'},
  {id:'midnight', published_at:'2026-12-11T00:00:00+09:00'},
  {id:'exact', published_at:'2026-12-10T15:12:01Z'},
  {id:'future', published_at:'2026-12-10T15:14:00Z'},
  {id:'synthetic-midnight', published_at:'2026-12-11T00:00:00+09:00', date_kind:'date'},
  {id:'too-old', published_at:'2026-12-09T14:59:58Z'},
  {id:'date-only', published_at:'2026-12-11'},
  {id:'observed', published_at:'2026-12-10T15:00:00Z', date_kind:'observed'},
  {id:'reported', published_at:'2026-12-10T15:11:00Z', date_kind:'reported'},
];
const before = Date.parse('2026-12-10T14:59:59Z');
const now = Date.parse('2026-12-10T15:12:30Z');
assert.deepEqual(recentHeadlines(rows, before).map(row => row.id), ['yesterday']);
assert.deepEqual(recentHeadlines(rows, now).map(row => row.id), ['exact','midnight','yesterday']);
assert.equal(jstDay(now),'2026-12-11');
assert.deepEqual(recentHeadlines(rows, Date.parse('2026-12-12T15:12:30Z')), []);
assert.equal(recentHeadlines(rows, now, 72).at(-1).id, 'too-old');
const featured = featuredHeadlines(rows, now).map(row => row.id);
assert.ok(featured.includes('date-only') && featured.includes('reported'));
assert.ok(!featured.includes('observed') && !featured.includes('future'));
const index = {checked_at:new Date(now).toISOString(), news_health:{expected:8,retrieved:8}};
assert.equal(newsAvailability(index, false, now), 'current');
assert.equal(newsAvailability(index,true,now),'retained');
assert.equal(newsAvailability(index,false,now+65*60000),'delayed');
assert.equal(newsAvailability(index, false, now + 7200000), 'delayed');
assert.equal(newsAvailability({...index,news_health:{expected:8,retrieved:0}}, false, now), 'unavailable');
assert.equal(newsAvailability({...index,news_health:{expected:8,retrieved:7}}, false, now), 'partial');

const {newestVerified}=await import('../web/market-freshness.mjs');
const clock=Date.parse('2026-12-27T00:00:00Z');
assert.equal(newestVerified(['2026-12-26T23:40:00Z','invalid','2026-12-27T00:10:00Z',null,'2026-12-26T23:55:00Z'],clock),Date.parse('2026-12-26T23:55:00Z'));
assert.equal(newestVerified([null,'invalid','2026-12-27T00:10:00Z'],clock),0);

{
// A superseded document must not launch a saved-index fetch or accept an old
// promise's result. The ordinary active fallback remains exactly one request.
const {createPageRequestScope,readOfficialIndex}=await import('../web/news-request-scope.mjs');
const check='2026-12-27T10:00:00Z';
const index={version:1,checked_at:check,sources:{feed:{status:'observed'}},edition:[]};
const now=()=>Date.parse('2026-12-27T10:30:00Z');
const json=(body,headers={})=>new Response(JSON.stringify(body),{status:200,headers});
const saved={version:1,state:'saved_observation',checked_at:check,index};
let calls=[];
const active=createPageRequestScope(async(address,options)=>{
  calls.push(address);assert.equal(options.credentials,'omit');assert.equal(options.cache,'no-cache');
  return address.includes('format=index')?new Response(null,{status:503}):json(saved);
});
assert.deepEqual(await readOfficialIndex(active,active.capture(),undefined,saved,now),{data:index,saved:true});
assert.deepEqual(calls,['/news/?format=index']);
calls=[];
assert.deepEqual(await readOfficialIndex(active,active.capture(),index,saved,now),{data:index,saved:true});
assert.deepEqual(calls,['/news/?format=index']);
let release,aborted=false;
const abandoned=createPageRequestScope((address,options)=>{
  calls.push(address);
  return new Promise(resolve=>{
    release=()=>resolve(new Response(null,{status:503}));
    options.signal.addEventListener('abort',()=>{aborted=true;},{once:true});
  });
});
calls=[];
const token=abandoned.capture(),request=readOfficialIndex(abandoned,token,undefined,saved,now);
abandoned.leave();assert(aborted);assert.equal(abandoned.capture(),null);
assert(abandoned.restore());const next=abandoned.capture();assert.notEqual(next,token);
release();assert.equal(await request,null);assert.deepEqual(calls,['/news/?format=index']);
assert.equal(await abandoned.read('/news-index-saved.json',5000,token),null);
assert.deepEqual(calls,['/news/?format=index']);
const observed=createPageRequestScope(async()=>json(index,{'X-CI-News-Checked':check}));
assert.deepEqual(await readOfficialIndex(observed,observed.capture(),undefined,saved,now),{data:index,saved:false});
const mismatch=createPageRequestScope(async(address)=>address.includes('format=index')?json(index,{'X-CI-News-Checked':'bad'}):json({...saved,checked_at:'bad'}));
assert.equal(await readOfficialIndex(mismatch,mismatch.capture(),undefined,{...saved,checked_at:"bad"},now),null);
console.log('News receipt navigation scope: active fallback, retained source, abort and generation isolation verified.');

}
