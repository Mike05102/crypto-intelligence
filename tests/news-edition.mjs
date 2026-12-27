import assert from 'node:assert/strict';
import {mergeEdition, mergeReviewedEdition, onRequest} from '../functions/news.js';

const article = {
  url: 'https://www.justice.gov/opa/pr/example', date: '2026-12-21T03:12:00Z', symbols: ['BTC'],
  title: ['公表資料', '<script>Headline</script>'], change: ['発表', 'Change'],
  why: ['背景', 'Context'], credit: 'https://bitminer.io/ledger/enforcement/',
};
const seed = '<!-- news-edition --><section data-news-date="2026-12-20" data-news-url="https://example.com/old">Fallback</section><!-- /news-edition -->';
const now = Date.parse('2026-12-21T03:30:00Z');
const ja = mergeEdition(seed, [article], 'ja', now);
assert.match(ja, /12:12 JST<\/time> · BTC/);
assert.match(ja, /Bitminer.io/);
assert.doesNotMatch(ja, /Fallback/);
assert.equal(mergeEdition(seed, [], 'ja', now), seed);
const en = mergeEdition(ja, [article, {...article, url:'javascript:alert(1)'},
  {...article, date:'2026-99-99T03:12:00Z'}, {...article, url:'https://example.com/future', date:'2026-12-22'}], 'en', now);
assert.match(en, /03:12 UTC<\/time> · BTC/);
assert.match(en, /&lt;script&gt;Headline&lt;\/script&gt;/);
assert.equal((en.match(/justice\.gov/g) ?? []).length, 2);
assert.doesNotMatch(en, /javascript:|example.com\/future/);
const dated = mergeEdition(seed, [{...article, date:'2026-12-21'}], 'en', now);
assert.match(dated, /<time datetime="2026-12-21">2026-12-21<\/time>/);
const originalFetch = globalThis.fetch;
const checked = new Date().toISOString();
globalThis.fetch = async () => Response.json({checked_at:checked, edition:[]});
try {
  const response = await onRequest({request:new Request('https://example.com/news/?format=edition')});
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('X-CI-News-Checked'), checked);
  assert.equal(response.headers.get('X-Robots-Tag'), 'noindex');
  assert.deepEqual(await response.json(), mergeReviewedEdition({checked_at:checked,edition:[]},Date.now()));
} finally {
  globalThis.fetch = originalFetch;
}
console.log('Bilingual, dated news HTML merge, deduplication and safe source links verified');

const {rssEdition} = await import('../functions/news.js');
const {execFileSync} = await import('node:child_process');
const rssRows = [article, {...article,url:'https://example.org/daily?a=1&b=2', date:'2026-12-21', date_kind:'reported',
  change:['発表 & 対応', '<script>alert(1)</script>\u0001'], references:[{url:'https://example.org/ref',label:'Source & evidence'},{url:'javascript:alert(9)',label:'Bad'}]},
  article, {...article,url:'javascript:alert(1)'},{...article,url:'https://user:pass@example.com/'},
  {...article,url:'https://example.org/future',date:'2026-12-22'},
  {...article,url:'https://example.org/stale',date:'2026-11-01'}];
for (const language of ['ja','en']) {
  const xml = rssEdition(rssRows,'2026-12-21T03:30:00Z',language,now);
  const parsed = JSON.parse(execFileSync('python',['-c',`import sys,json,xml.etree.ElementTree as E
c=E.fromstring(sys.stdin.read()).find('channel')
print(json.dumps({'language':c.findtext('language'),'link':c.findtext('link'),'entries':[{ch.tag:ch.text for ch in item} for item in c.findall('item')]}))`],{input:xml,encoding:'utf8'}));
  assert.equal(parsed.language,language);
  assert.equal(parsed.link, language === 'ja' ? 'https://crypto-intelligence.pages.dev/news/' : 'https://crypto-intelligence.pages.dev/en/news/');
  assert.equal(parsed.entries.length,2);
  assert.equal(parsed.entries[0].pubDate,'Mon, 21 Dec 2026 03:12:00 GMT');
  assert.equal(parsed.entries[1].pubDate,undefined);
  assert.equal(parsed.entries[0].link,parsed.link);
  assert.match(parsed.entries[0].description,/href="https:\/\/www.justice.gov\/opa\/pr\/example"/);
  assert.match(parsed.entries[1].description,/https:\/\/example.org\/daily\?a=1&amp;b=2/);
  assert.match(parsed.entries[1].description,/href="https:\/\/example.org\/ref"/);
  assert.doesNotMatch(parsed.entries[1].description,/<script>|javascript:|\u0001/);
  assert.equal(parsed.entries[0].guid,'ci:'+language+':'+article.url);
}
try {
  globalThis.fetch = async () => Response.json({checked_at:checked, edition:[{...article,date:checked}]});
  for (const route of ['/news/','/en/news/']) {
    const response=await onRequest({request:new Request('https://crypto-intelligence.pages.dev'+route+'?format=rss')});
    assert.equal(response.status,200);
    assert.match(response.headers.get('Content-Type'),/application\/rss\+xml/);
    assert.equal(response.headers.get('X-Robots-Tag'),'noindex');
    assert.equal(response.headers.get('X-CI-News-Checked'),checked);
    assert.match(await response.text(),/<item>/);
  }
  globalThis.fetch = async () => Response.json({checked_at:'2000-01-01T00:00:00Z',edition:[]});
  const stale=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=rss')});
  assert.equal(stale.status,503);
  assert.equal(stale.headers.get('Cache-Control'),'no-store');
  assert.equal(stale.headers.get('X-Robots-Tag'),'noindex');
} finally { globalThis.fetch = originalFetch; }
console.log('RSS bilingual XML parsed; source links, escaping, dates, deduplication and stale handling verified');

const {default:reviewed}=await import('../data/reviewed-news.mjs');
const reviewNow=Date.parse('2026-12-27T06:45:00Z');
const official={checked_at:reviewed.source_snapshot.checked_at,edition:[article]};
const supplemented=mergeReviewedEdition(official,reviewNow);
assert.equal(supplemented.checked_at,official.checked_at);
assert.equal(supplemented.editorial_health.supplement_count,3);
assert.equal(supplemented.editorial_health.unreviewed_timed_candidates_72h,0);
assert.equal(supplemented.editorial_health.latest_editorial_publication,reviewed.articles[0].date);
assert.equal(new Set(supplemented.edition.map(x=>x.url)).size,4);
assert.match(mergeEdition(seed,supplemented.edition,'ja',reviewNow),/編集確認/);
assert.match(rssEdition(supplemented.edition,official.checked_at,'en',reviewNow),/Reviewed:/);
assert.equal(mergeReviewedEdition(official,Date.parse('2026-12-27T06:35:00Z')).editorial_health.supplement_count,0);
const converged=mergeReviewedEdition({checked_at:'2026-12-27T07:00:00Z',edition:supplemented.edition,editorial_health:{latest_editorial_publication:reviewed.articles[0].date,unreviewed_timed_candidates_72h:0}},Date.parse('2026-12-27T07:01:00Z'));
assert.deepEqual(converged.edition,supplemented.edition);
assert.equal(converged.editorial_health.supplement_count,undefined);
console.log('Reviewed publication dates, genuine collection receipt, candidate count and convergence verified');

// A newly checked primary-source article may precede the previous hourly raw
// receipt without backdating its discovery or increasing the automatic source count.
const independentNow=Date.parse(reviewed.reviewed_at)+1000;
const receipt=reviewed.coverage_snapshot.checked_at;
const independentFixture={checked_at:receipt,edition:[],editorial_health:{latest_editorial_publication:null,unreviewed_timed_candidates_72h:0}};
const independentMerged=mergeReviewedEdition(independentFixture,independentNow);
const independentRows=independentMerged.edition.filter(row=>row.independent_review===true);
assert.equal(independentRows.length,3);
assert.equal(independentMerged.checked_at,receipt);
assert.deepEqual(independentRows.map(row=>row.date),['2026-12-26','2026-12-25','2026-12-25']);
assert(independentRows.every(row=>Date.parse(row.first_retrieved_at)>Date.parse(receipt)&&Date.parse(row.reviewed_at)<=independentNow&&row.date_kind==='date'));
assert.equal(independentMerged.editorial_health.source_observed,82);
assert.equal(independentMerged.editorial_health.source_expected,86);
assert.equal(independentMerged.editorial_health.independently_reviewed_articles,3);
assert.equal(independentMerged.editorial_health.latest_editorial_publication,'2026-12-26');
assert.equal(independentMerged.editorial_health.unreviewed_timed_candidates_72h,0);
const pythonRows=JSON.parse(execFileSync('python',['-c',`from ci.reviewed_news import independent_edition; from datetime import datetime,timezone; import json,sys; print(json.dumps(independent_edition(datetime.fromtimestamp(int(sys.argv[1])/1000,timezone.utc)),ensure_ascii=False))`,String(independentNow)],{encoding:'utf8'}));
assert.deepEqual(Object.fromEntries(independentRows.map(row=>[row.url,row])),Object.fromEntries(pythonRows.map(row=>[row.url,row])));
const laterRaw={checked_at:new Date(independentNow+5000).toISOString(),edition:independentMerged.edition,editorial_health:{...independentMerged.editorial_health,supplement_count:0}};
const later=mergeReviewedEdition(laterRaw,independentNow+6000);
assert.deepEqual(later.edition,independentMerged.edition);
assert.equal(new Set(later.edition.map(row=>row.url)).size,later.edition.length);
assert.equal(mergeReviewedEdition(independentFixture,Date.parse(reviewed.reviewed_at)-1).edition.filter(row=>row.independent_review).length,0);
for(const language of ['ja','en']){
  const html=mergeEdition(seed,independentRows,language,independentNow),xml=rssEdition(independentRows,receipt,language,independentNow);
  assert.match(html,language==='ja'?/発表日（時刻未確認）/:/Published date \(time unconfirmed\)/);
  assert.match(html,language==='ja'?/独立確認/:/Independent review/);
  assert.match(xml,language==='ja'?/独立確認/:/Independent review/);
  assert(!xml.includes('<pubDate>'),'Date-only official publications must not acquire fabricated midnight RSS timestamps');
  for(const row of independentRows){assert(html.includes(row.url));assert(xml.includes(row.url));}
}
// All six public response formats expose exactly the same edition and checked_at;
// a saved static health receipt is replaced, not duplicated.
const nativeNow=Date.now;
try {
  Date.now=()=>independentNow;
  globalThis.fetch=async()=>Response.json(independentFixture);
  const expected=independentMerged.edition.map(row=>row.url);
  for(const route of ['/news/','/en/news/']){
    const next=async()=>new Response('<html><body><!-- editorial-health --><p id="news-editorial-health">Saved receipt</p><!-- /editorial-health -->'+seed+'</body></html>',{headers:{'Content-Type':'text/html'}});
    const doc=await onRequest({request:new Request('https://crypto-intelligence.pages.dev'+route),next});
    assert.equal(doc.headers.get('X-CI-News-Checked'),receipt);
    const markup=await doc.text();assert.equal((markup.match(/id="news-editorial-health"/g)||[]).length,1);assert(!markup.includes('Saved receipt'));assert(markup.includes('82/86'));
    assert.deepEqual([...markup.matchAll(/data-news-url="([^"]+)"/g)].map(m=>m[1]),expected);
    const json=await onRequest({request:new Request('https://crypto-intelligence.pages.dev'+route+'?format=edition')});
    assert.equal(json.headers.get('X-CI-News-Checked'),receipt);assert.deepEqual((await json.json()).edition.map(row=>row.url),expected);
    const rss=await onRequest({request:new Request('https://crypto-intelligence.pages.dev'+route+'?format=rss')});
    assert.equal(rss.headers.get('X-CI-News-Checked'),receipt);assert.deepEqual([...String(await rss.text()).matchAll(/<guid isPermaLink="false">ci:(?:ja|en):([^<]+)<\/guid>/g)].map(m=>m[1]),expected);
  }
} finally {Date.now=nativeNow;globalThis.fetch=originalFetch;}
console.log('Independent primary-source review preserves publication precision, separate collection receipt, source counts, six-route order and scheduled convergence.');

// The same-origin index route serves original bytes, never an arbitrary target.
const rawNow=Date.now();
const current={version:1,checked_at:new Date(rawNow-1000).toISOString(),sources:{BTC:{status:'observed'}},edition:[]};
const rawBody=JSON.stringify(current)+'\n';
let sourceCalls=[];
const originalIndexFetch=globalThis.fetch;
globalThis.fetch=async(address)=>{sourceCalls.push(address);return new Response(rawBody,{status:200});};
try{
  const result=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index&url=https://example.invalid')});
  assert.equal(result.status,200);
  assert.equal(result.headers.get('X-CI-News-Checked'),current.checked_at);
  assert.equal(result.headers.get('Cache-Control'),'public, max-age=60');
  assert.equal(result.headers.get('X-Robots-Tag'),'noindex');
  assert.equal(await result.text(),rawBody);
  assert.deepEqual(sourceCalls,['https://raw.githubusercontent.com/Mike05102/crypto-intelligence/refs/heads/news-index/official-news.json']);
  for(const status of [401,403,429]){
    sourceCalls=[];
    globalThis.fetch=async address=>{sourceCalls.push(address);return new Response(null,{status});};
    const denied=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
    assert.equal(denied.status,503);
    assert.equal(sourceCalls.length,1);
  }
  sourceCalls=[];
  globalThis.fetch=async address=>{
    sourceCalls.push(address);
    return new Response(sourceCalls.length===1?null:rawBody,{status:sourceCalls.length===1?503:200});
  };
  const recovered=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(recovered.status,200);
  assert.equal(await recovered.text(),rawBody);
  assert.equal(sourceCalls.length,2);
  sourceCalls=[];
  globalThis.fetch=async address=>{
    sourceCalls.push(address);
    return new Response(JSON.stringify({...current,checked_at:new Date(rawNow+86400000).toISOString()}));
  };
  assert.equal((await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')})).status,503);
  assert.equal(sourceCalls.length,2);
  globalThis.fetch=async()=>new Response('x'.repeat(512*1024+1));
  assert.equal((await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')})).status,503);
}finally{globalThis.fetch=originalIndexFetch;}
const keepFetch=globalThis.fetch;
try {
  const older={...current,checked_at:new Date(rawNow-70*60000).toISOString()};
  const newest={...current,checked_at:new Date(rawNow-60*60000).toISOString()};
  let calls=0;
  globalThis.fetch=async()=>Response.json(++calls===1?older:newest);
  const result=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(result.headers.get('X-CI-News-Checked'),newest.checked_at);
  assert.equal(calls,2);
  globalThis.fetch=async()=>Response.json(older);
  const stale=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(stale.headers.get('X-CI-News-Checked'),older.checked_at);
}finally{globalThis.fetch=keepFetch;}

// Cloudflare supports manual redirect mode on old compatibility dates;
// unexpected redirects must never be followed or tried via another alias.
const compatibleFetch=globalThis.fetch;
try{
  let calls=0;
  globalThis.fetch=async(address,options)=>{
    calls++;
    assert.equal(options.redirect,'manual');
    return new Response(rawBody,{status:200});
  };
  const result=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(result.status,200);assert.equal(calls,1);
  for(const status of [301,302,307,308]){
    calls=0;
    globalThis.fetch=async(address,options)=>{calls++;assert.equal(options.redirect,'manual');return new Response(null,{status,headers:{Location:'https://example.invalid/'}});};
    const redirected=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
    assert.equal(redirected.status,503);assert.equal(calls,1);
    assert.equal(redirected.headers.get('X-CI-News-Index-Status'),'unexpected_redirect');
  }
  globalThis.fetch=async()=>{throw new TypeError('unsupported');};
  const incompatible=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(incompatible.status,503);
  assert.equal(incompatible.headers.get('X-CI-News-Index-Status'),'fetch_typeerror;fetch_typeerror');
  globalThis.fetch=async()=>new Response('invalid JSON');
  const malformed=await onRequest({request:new Request('https://crypto-intelligence.pages.dev/news/?format=index')});
  assert.equal(malformed.status,503);
  assert.equal(malformed.headers.get('X-CI-News-Index-Status'),'invalid_utf8_or_json;invalid_utf8_or_json');
}finally{globalThis.fetch=compatibleFetch;}
