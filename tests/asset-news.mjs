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
