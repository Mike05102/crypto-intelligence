import assert from 'node:assert/strict';
import {mergeAssetNews} from '../web/asset-news.mjs';

const btc = 'https://example.org/btc';
const eth = 'https://example.org/eth';
const day = '2026-12-11';
const indexed = [
  {url:btc,symbol:'BTC',published_at:day+'T02:00:00Z',headline:'First'},
  {url:eth,symbol:'ETH',published_at:day+'T03:00:00Z',headline:'Second'},
  {url:'https://example.org/joint',symbols:['BTC','ETH'],published_at:day+'T04:00:00Z'},
];
const edited = [
  {url:btc,symbol:'BTC',published_at:day,title:['編集','Editorial']},
  {url:'https://example.org/diff',symbol:'ETH',published_at:day,date_kind:'observed'},
];
const key = str => new URL(str).pathname;
const result = mergeAssetNews('BTC',edited,indexed,key);
assert.deepEqual(result.map(item=>key(item.url)), ['/joint','/btc']);
assert.equal(result[1].published_at, indexed[0].published_at);
assert.equal(result[1].edited, true);
assert.deepEqual(mergeAssetNews('ETH',edited,indexed,key).map(item=>key(item.url)), ['/joint','/eth']);

const dated = [
  {url:'https://example.org/precise', published_at:'2026-12-13T15:01:00Z'},
  {url:'https://example.org/day', published_at:'2026-12-14', date_kind:'date'},
  {url:'https://example.org/yesterday', published_at:'2026-12-13T14:59:00Z'},
];
assert.deepEqual(mergeAssetNews('',[],dated,key).map(item=>key(item.url)), ['/precise','/day','/yesterday']);
const amended = {...dated[0],published_at:'2026-12-14T19:01:00Z'};
assert.equal(mergeAssetNews('',[],[...dated,amended],key).find(item=>item.url===amended.url).published_at, dated[0].published_at);

// Saved price converter: arbitrary values and locale-friendly fullwidth input,
// exact direction, invalid/non-finite data rejection, no third-party requests.
const {parseAmount,convertReference}=await import('../web/asset-price-converter.mjs');
assert.equal(parseAmount('１，０００．５'),1000.5);
assert.equal(parseAmount('.01'),0.01);
assert.equal(parseAmount('1,00'),null);
for(const raw of ['','abc','-1','Infinity','NaN','1e9','1000000000001'])assert.equal(parseAmount(raw),null);
assert.equal(convertReference('10,000',8_000_000,'yen'),.00125);
assert.equal(convertReference('0.001',8_000_000,'asset'),8000);
assert.equal(convertReference('0',8_000_000,'yen'),0);
for(const bad of [NaN,Infinity,-1,0])assert.equal(convertReference('10000',bad,'yen'),null);
assert.equal(convertReference('10000',8_000_000,'unknown'),null);
console.log('Saved indicative asset/JPY converter: validated inputs, direction and source rate.');
