import assert from 'node:assert/strict';
import {rankGainers} from '../web/market-gainers.mjs';

const now = Date.parse('2026-12-11T12:00:00Z');
const source_url = 'https://api.alternative.me/v2/ticker/?limit=0';
const ticker = (change_24h, minutes = 3) => ({change_24h, source_url,
  time:new Date(now - minutes * 60000).toISOString(), retrieved_at:new Date(now - 60000).toISOString()});
const prices = {ETH:ticker(.01), BTC:ticker(.07), ADA:ticker(-.02), SOL:ticker(.004),
  DOT:ticker(.9,61), XRP:{...ticker(.8), source_url:'https://example.invalid/'}, DOGE:ticker(.9)};
const eligible = new Set(['ETH','BTC','ADA','SOL','DOT','XRP']);
assert.deepEqual(rankGainers(prices,eligible,now).map(([symbol]) => symbol), ['BTC','ETH','SOL']);
assert.deepEqual(rankGainers(prices,new Set(['ADA','XRP']),now).map(([symbol]) => symbol), ['ADA']);
assert.deepEqual(rankGainers(prices,eligible,now + 3600000), []);
