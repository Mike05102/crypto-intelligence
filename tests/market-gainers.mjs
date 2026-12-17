import assert from 'node:assert/strict';
import {directMarketTickers, hourlyPostTickers, rankGainers} from '../web/market-gainers.mjs';

const now = Date.parse('2026-12-11T12:00:00Z');
const source_url = 'https://api.alternative.me/v2/ticker/?limit=0';
const ticker = (change_24h, minutes = 3) => ({change_24h, source_url,
  time:new Date(now - minutes * 60000).toISOString(), retrieved_at:new Date(now - 60000).toISOString()});
const prices = {ETH:ticker(.01), BTC:ticker(.07), ADA:ticker(-.02), SOL:ticker(.004),
  DOT:ticker(.9,61), XRP:{...ticker(.8), source_url:'https://example.invalid/'}, DOGE:ticker(.9)};
const eligible = new Set(['ETH','BTC','ADA','SOL','DOT','XRP']);
assert.deepEqual(rankGainers(prices,eligible,now).map(([symbol]) => symbol), ['BTC','ETH','SOL']);
assert.deepEqual(rankGainers(prices,new Set(['ADA','XRP']),now), []);
assert.deepEqual(rankGainers(prices,eligible,now + 3600000), []);

const hourlyRow = (symbol, age) => ({
  symbol, name:{ja:'ビットコイン',en:'Bitcoin'}, source:source_url, change_24h:.07,
  observed_at:new Date(now-age*60000).toISOString(), retrieved_at:new Date(now-60000).toISOString(),
  expires_at:new Date(now+(60-age)*60000).toISOString(),
});
const post = {version:1, generated_at:new Date(now).toISOString(),
  items:[hourlyRow('BTC',3),hourlyRow('ETH',61),hourlyRow('DOGE',3)]};
const opening = hourlyPostTickers(post,eligible,now);
assert.deepEqual(Object.keys(opening.tickers), ['BTC']);
assert.equal(opening.names.get('BTC'), 'ビットコイン');
assert.deepEqual(hourlyPostTickers(post,eligible,now + 3600000).tickers, {});

const live = (id, symbol, website_slug, minutes = 5) => ({id, symbol, website_slug,
  last_updated:(now - minutes * 60000) / 1000, quotes:{USD:{price:1, percentage_change_24h:5, percent_change_24h:5}}});
const payload = {metadata:{error:null}, data:{1:live(1,'BTC','bitcoin'), 2:live(2,'ETH','ethereum'),
  3:live(3,'ETH','other'), 4:live(4,'ADA','wrong-slug'), 5:live(5,'SOL','solana',61),
  6:live(7,'DOT','polkadot'), 8:live(8,'XRP','ripple',-1)}};
assert.deepEqual(Object.keys(directMarketTickers(payload,
  {BTC:'bitcoin',ETH:'ethereum',ADA:'cardano',SOL:'solana',DOT:'polkadot',XRP:'ripple'},now)), ['BTC']);
