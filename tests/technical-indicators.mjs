import assert from 'node:assert/strict';
import {DAY} from '../web/price-chart.mjs';
import {indicators, trailingReturns} from '../web/technical-indicators.mjs';

const series = (length, price, start = 1) => Array.from({length}, (_, index) =>
  ({end:(index + start) * DAY, close:price(index)}));

const rising = indicators(series(220, day => 100 + day));
assert.equal(rising.sma[20][0].value, 109.5);
assert.equal(rising.sma[200][0].end, 200 * DAY);
assert.equal(rising.rsi[0].end, 15 * DAY);
assert.equal(rising.rsi[0].value, 100);
assert.equal(rising.macd[0].value, 7);
assert.equal(rising.signal[0].end, 34 * DAY);
assert.equal(rising.signal[0].value, 7);
assert.equal(indicators(series(40, () => 5)).rsi.at(-1).value, 50);
assert.equal(indicators(series(40, day => 100 - day)).macd[0].value, -7);
const broken = indicators([...series(200, day => 10 + day), ...series(19, () => 5, 202)]);
assert.equal(broken.sma[20].at(-1).end, 200 * DAY);
assert.equal(broken.macd.at(-1).end, 200 * DAY);
assert.equal(broken.rsi.at(-1).value, 50);

const trailing = trailingReturns(series(91, day => 100 + day));
assert.equal(trailing[90], 190 / 100 - 1);
assert.equal(trailing[7], 190 / 183 - 1);
assert.equal(trailingReturns(series(3, () => 5))[7], null);
assert.equal(trailingReturns([...series(30, () => 5), ...series(2, () => 6, 32)])[7], null);
assert.equal(trailingReturns(series(10, () => 0))[1], null);
assert.equal(trailingReturns([])[1], null);


// Canonical language routes retain legacy view, fragment and campaign behavior.
const {normalizeLegacyHome}=await import('../web/canonical-home.mjs');
const legacyOrigin='https://crypto-intelligence.pages.dev';
for(const [path,docLang,result,lang,cross] of [
  ['/en/?lang=en','en','/en/','en',false],
  ['/?lang=ja','ja','/','ja',false],
  ['/?lang=en&utm_source=x#signals/BTC/chart','ja','/en/?utm_source=x#signals/BTC/chart','en',true],
  ['/en/?lang=ja#news','en','/#news','ja',true],
  ['/?view=rankings&lang=en#signals/BTC/chart','ja','/en/#signals/market','en',true],
  ['/en/?view=rankings','en','/en/','en',false],
  ['/?utm_source=x#home','ja','/?utm_source=x#home','ja',false],
]){
  const normalized=normalizeLegacyHome(legacyOrigin+path,docLang);
  assert.equal(normalized.url.href,legacyOrigin+result);
  assert.equal(normalized.language,lang);
  assert.equal(normalized.crossRoute,cross);
}

// Execute the actual bootstrap import graph under a cross-language legacy URL.
// A redirecting document must never start feed/market requests or initialize
// the obsolete dashboard, even when a feed configuration is present.
const originalFetch=globalThis.fetch;
const redirectCalls=[],bootFetches=[],bootNodes=[];
globalThis.location={href:legacyOrigin+'/?lang=en&utm_source=x#home',hash:'#home',replace:href=>redirectCalls.push(href)};
globalThis.document={documentElement:{lang:'ja'},readyState:'complete',getElementById:id=>{
  bootNodes.push(id);
  assert.equal(id,'home-feed-config','Old document initialized dashboard');
  return {textContent:JSON.stringify({feed:'https://fixture.invalid/market-posts.json',eligible:['BTC'],slugs:{BTC:'bitcoin'}})};
}};
globalThis.fetch=async input=>{bootFetches.push(String(input));throw Error('Redirecting documents must not fetch');};
try {
  const {initialMarket}=await import('../web/home-opening.mjs');
  assert.equal(await initialMarket,null);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(redirectCalls,[legacyOrigin+'/en/?utm_source=x#home']);
  assert.deepEqual(bootFetches,[]);
  assert.deepEqual(bootNodes,['home-feed-config']);
} finally {
  globalThis.fetch=originalFetch;
  delete globalThis.location;
  delete globalThis.document;
}
console.log('Legacy cross-language navigation stops old-document market and news bootstrap before any network request.');
