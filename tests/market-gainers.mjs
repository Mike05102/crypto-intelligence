import assert from 'node:assert/strict';
import {directMarketTickers, hourlyPostTickers, rankGainers, marketBreadth} from '../web/market-gainers.mjs';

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

// A full-market sample excludes stale, unregistered, nonmatching and skewed observations.
const breadthPrices={BTC:ticker(.03),A:ticker(.01),B:ticker(-.01),C:ticker(-.03),D:ticker(.0001),
  E:ticker(-.0001),F:ticker(0),G:ticker(-.02),H:ticker(.02),I:ticker(-.04),
  OLD:ticker(.5,65),SKEW:ticker(.5,14),FUTURE:ticker(.5,-1),WRONG:{...ticker(.5),source_url:'https://example.invalid/'},
  OUT:ticker(.5)};
const breadthEligible = new Set(Object.keys(breadthPrices).filter(x=>x!=='OUT'));
const breadth = marketBreadth(breadthPrices,breadthEligible,now);
assert.equal(breadth.eligible,14);
assert.equal(breadth.count,10);
assert.equal(breadth.up,3);
assert.equal(breadth.down,4);
assert.equal(breadth.flat,3);
assert.equal(breadth.median, -.00005);
assert.equal(breadth.btc,.03);
assert(Math.abs(breadth.btc_delta-3.005)<1e-8);
assert.deepEqual(breadth.losers,[['I',-.04],['C',-.03],['G',-.02]]);
assert.deepEqual(breadth.winners,[['BTC',.03],['H',.02],['A',.01]]);
const {rankedChangeSymbols}=await import('../web/market-table.mjs');
const rankDown=rankedChangeSymbols(breadthPrices,breadthEligible,now,'down');
const rankUp=rankedChangeSymbols(breadthPrices,breadthEligible,now,'up');
assert.equal(rankDown.length,10);
assert.deepEqual(rankDown.slice(0,3),[['I',-.04],['C',-.03],['G',-.02]]);
assert.deepEqual(rankUp.slice(0,3),[['BTC',.03],['H',.02],['A',.01]]);
assert.equal(rankedChangeSymbols({BTC:ticker(.1)},breadthEligible,now,'up'),null);

assert.deepEqual(marketBreadth(Object.fromEntries([...Array(10)].map((_,i)=>[String(i),ticker(.0001)])),new Set([...Array(10)].map((_,i)=>String(i))),now).losers,[]);
assert.deepEqual(marketBreadth(Object.fromEntries([...Array(10)].map((_,i)=>[String(i),ticker(.0001)])),new Set([...Array(10)].map((_,i)=>String(i))),now).winners,[]);
assert.equal(marketBreadth({BTC:ticker(.03),A:ticker(.1),B:ticker(.2)},breadthEligible,now),null);
assert.equal(marketBreadth(breadthPrices,breadthEligible,now+3600000),null);
console.log('Comparable market breadth, coverage and sparse-sample gating verified');

// Optional historical-report filter does not change any calculations.
const {matchesDrawdown} = await import('../web/drawdown-filter.mjs');
assert(matchesDrawdown('ＥＴＨ イーサ','ETH イーサリアム'));
assert(!matchesDrawdown('XRP','ETH イーサリアム'));
assert(matchesDrawdown('','BTC ビットコイン'));

// Secondary quote source cannot populate or change primary ticker records.
const {checkedCoinlore,comparableAlternate}=await import('../web/coinlore-view.mjs');
const verified={BTC:['90','bitcoin','Bitcoin']};
const syncedAt='2026-12-26T12:00:00Z';
const secondary={version:1,state:'observed',source_url:'https://example.com/verified',synced_at:syncedAt,
  retrieved_at:'2026-12-26T12:02:00Z',
  observations:{BTC:{id:'90',nameid:'bitcoin',name:'Bitcoin',amount_usd:100},ETH:{id:'80',nameid:'ethereum',name:'Ethereum',amount_usd:90}}};
assert.deepEqual(checkedCoinlore(secondary,verified,secondary.source_url).rows.map(x=>x[0]),['BTC']);
assert.equal(checkedCoinlore({...secondary,source_url:'https://wrong.invalid'},verified,secondary.source_url),null);
assert.equal(checkedCoinlore(secondary,verified,secondary.source_url,Date.parse('2026-12-26T14:00:00Z')),null);
assert.equal(comparableAlternate({source_url,amount_usd:90,time:'2026-12-26T11:49:00Z',retrieved_at:syncedAt},Date.parse(syncedAt)),null);
assert(comparableAlternate({source_url,amount_usd:90,time:'2026-12-26T11:59:00Z',retrieved_at:syncedAt},Date.parse(syncedAt)));
console.log('Independent market reference identity and time gates verified');

// Actual 08:36 JST scenario: old static build vs the later hourly receipt.
const {coinloreFreshness,renderCoinloreFreshness}=await import('../web/coinlore-view.mjs');
const scenarioNow=Date.parse('2026-12-27T23:36:00Z');
assert.deepEqual(coinloreFreshness('2026-12-27T22:24:01Z','2026-12-27T22:24:59Z',scenarioNow),{state:'stale',ageMinutes:71});
assert.deepEqual(coinloreFreshness('2026-12-27T23:11:02Z','2026-12-27T23:11:41Z',scenarioNow),{state:'within-window',ageMinutes:24});
assert.equal(coinloreFreshness('2026-12-27T22:36:00Z','2026-12-27T22:36:00Z',scenarioNow).state,'within-window');
assert.equal(coinloreFreshness('2026-12-27T22:35:59Z','2026-12-27T22:36:00Z',scenarioNow).state,'stale');
for(const [synced,received] of [[null,null],['bad','bad'],['2026-12-27T23:37:00Z','2026-12-27T23:38:00Z'],['2026-12-27T23:30:00Z','2026-12-27T23:29:00Z'],['2026-12-27T21:00:00Z','2026-12-27T23:30:00Z']])assert.equal(coinloreFreshness(synced,received,scenarioNow).state,'unverified');
const label={dataset:{}};const savedHost={dataset:{syncedAt:'2026-12-27T22:24:01Z',retrievedAt:'2026-12-27T22:24:59Z'},querySelector:()=>label};
renderCoinloreFreshness(savedHost,true,scenarioNow);assert.equal(label.dataset.coinloreFreshness,'stale');assert.match(label.textContent,/1時間超/);
savedHost.dataset={syncedAt:'2026-12-27T23:11:02Z',retrievedAt:'2026-12-27T23:11:41Z'};renderCoinloreFreshness(savedHost,false,scenarioNow);assert.equal(label.dataset.coinloreFreshness,'within-window');assert.match(label.textContent,/24 minutes ago/);
console.log('CoinLore saved quote age, valid recovery, future and missing receipts verified');

const {turnoverRatio,ratioText,turnoverSummary,capShareSummary}=await import('../web/coinlore-view.mjs');
assert.equal(turnoverRatio({cap_usd:100,volume_usd_24h:10}),.1);
assert.equal(turnoverRatio({cap_usd:100,volume_usd_24h:0}),0);
for(const row of [{cap_usd:0,volume_usd_24h:10},{cap_usd:100},{cap_usd:100,volume_usd_24h:-1}])assert.equal(turnoverRatio(row),null);
assert.equal(ratioText(.000001),'<0.01%');
assert.equal(ratioText(0),'0.00%');
assert.equal(ratioText(null),'—');
const observed=[['BTC',{cap_usd:100,volume_usd_24h:10}],['ETH',{cap_usd:100,volume_usd_24h:0}],['XRP',{cap_usd:null,volume_usd_24h:10}]];
assert.equal(turnoverSummary(observed,true).count,2);
assert( turnoverSummary(observed,true).text.includes('5.00%'));
assert( turnoverSummary(observed,false).text.includes('BTC 10.00%'));
assert(!turnoverSummary(observed,false).text.includes('XRP'));
console.log('Volume-to-market-cap ratio and missing values verified');

const caps=capShareSummary([['BTC',{cap_usd:100}],['ETH',{cap_usd:50}],['XRP',{cap_usd:25}],['OTHER',{cap_usd:25}],['MISSING',{cap_usd:null}],['INVALID',{cap_usd:Infinity}]],false);
assert.equal(caps.count,4);assert(caps.text.includes('BTC 50.00%')&&caps.text.includes('ETH 25.00%')&&caps.text.includes('XRP 12.50%')&&caps.text.includes('Not global Bitcoin dominance'));
assert(!capShareSummary([['BTC',{cap_usd:1}]],false).text.includes('BTC 100.00%'));

const {selectedAssetReturns}=await import('../web/return-compare.mjs');
const comparisonAssets=[
  {symbol:'ETH',values:['+5.00%','-2.00%','-20.00%']},
  {symbol:'XRP',values:['+2.00%','-4.00%','-10.00%']},
  {symbol:'SOL',values:['+1.00%','+0.00%','-3.00%']}
];
assert.deepEqual(selectedAssetReturns(['XRP','ETH',''],comparisonAssets),[comparisonAssets[1],comparisonAssets[0]]);
assert.deepEqual(selectedAssetReturns(['ETH','XRP','SOL'],comparisonAssets),comparisonAssets);
for(const invalid of [['ETH','ETH',''],['ETH','XRP','BTC'],['ETH','','SOL'],['ETH','XRP']])
  assert.equal(selectedAssetReturns(invalid,comparisonAssets),null);

const {marketAccessEvidence,availableModes,retailSpotSymbols}=await import('../web/market-access.mjs');
const accessRegistry={operators:[{id:'zaif',assets:{COT:'COT'}},{id:'bittrade',assets:{COT:'COT'}},{id:'unreported',assets:{}}],
  venue_notices:[
    {operator_id:'zaif',symbol:'COT',state:'spot_modes_listed',modes:['order_book'],paused_modes:['dealer'],retail_account_source_url:'source',planned_mode_ends:{order_book:'2027-01-22T13:00:00+09:00'}},
    {operator_id:'zaif',symbol:'COT',state:'spot_modes_listed',modes:['order_book'],retail_account_source_url:'source',planned_mode_ends:{order_book:'2027-01-22T13:00:00+09:00'}},
    {operator_id:'bittrade',symbol:'COT',state:'spot_modes_listed',modes:['dealer','order_book'],retail_account_source_url:'source',scheduled_end:'2026-12-09T15:00:00+09:00',ending_modes:['order_book'],planned_mode_ends:{dealer:'2027-01-20T15:00:00+09:00'}},
    {operator_id:'unreported',symbol:'COT',state:'modes_unverified',modes:['dealer'],retail_account_source_url:'source'}
  ]};
assert.deepEqual(marketAccessEvidence(accessRegistry,'COT',Date.parse('2026-12-27T16:35:00+09:00')),{count:2,warning:true,reported:true});
assert.deepEqual(availableModes(accessRegistry.venue_notices[2],Date.parse('2027-01-20T15:00:00+09:00')),[]);
assert.deepEqual(marketAccessEvidence(accessRegistry,'COT',Date.parse('2027-01-22T13:00:00+09:00')),{count:0,warning:true,reported:true});
assert.deepEqual(marketAccessEvidence(accessRegistry,'BTC',Date.now()),{count:0,warning:false,reported:false});
assert.equal(retailSpotSymbols(accessRegistry.venue_notices,Date.parse('2027-01-22T13:00:00+09:00')).size,0);
console.log('Market rows: distinct documented venues, separate warnings and conservative future cutoffs verified');

const {marketSearchSymbols,normalizeMarketQuery}=await import('../web/market-search.mjs');
const aliases={BTC:['ビットコイン','Bitcoin'],WBTC:['ラップドビットコイン','Wrapped Bitcoin'],
  XRP:['リップル','エックスアールピー','XRP'],BCH:['ビットコインキャッシュ','Bitcoin Cash'],BCC:['ビットコインキャッシュ','Bitcoin Cash (BCC venue code)']};
const universe=Object.keys(aliases);
assert.equal(normalizeMarketQuery(' ＢＴＣ '),'btc');
assert.deepEqual([...marketSearchSymbols(universe,aliases,'BTC')],['BTC']);
assert.deepEqual([...marketSearchSymbols(universe,aliases,'りっぷる')],['XRP']);
assert.deepEqual([...marketSearchSymbols(universe,aliases,'bitcoin cash')],['BCH','BCC']);
assert.deepEqual([...marketSearchSymbols(universe,aliases,'no such asset')],[]);
assert.equal(marketSearchSymbols(universe,aliases,' '),null);
console.log('Market asset search NFKC, kana, exact ticker identity, shared names and no-result handling verified');

const {alignedPeriodRanking}=await import('../web/market-table.mjs');
const periodData={version:1,source:'https://cryptokeyhole.com/data-access/',currency:'USD',end:'2026-12-25T00:00:00Z',eligible:112,
 rows:[{symbol:'AAA',days7:.2,days30:-.3},{symbol:'BBB',days7:-.1,days30:.4},{symbol:'CCC',days7:.2,days30:.1}]};
assert.deepEqual(alignedPeriodRanking(periodData,'7up').ranked,[['AAA',.2],['CCC',.2],['BBB',-.1]]);
assert.deepEqual(alignedPeriodRanking(periodData,'30down').ranked,[['AAA',-.3],['CCC',.1],['BBB',.4]]);
assert.equal(alignedPeriodRanking({...periodData,source:'https://elsewhere.invalid'},'7up'),null);
assert.equal(alignedPeriodRanking({...periodData,rows:[...periodData.rows,periodData.rows[0]]},'7up'),null);
assert.equal(alignedPeriodRanking(periodData,'up'),null);
console.log('Only aligned historical USD daily-close data drives 7/30-day price-table ordering');

const {renderMarketPulse}=await import('../web/market-gainers.mjs');
function element(tag){return {tag,textContent:'',dataset:{},attrs:{},children:[],append(...children){this.children.push(...children);},setAttribute(k,v){this.attrs[k]=v;},replaceChildren(...children){this.children=children;}};}
const oldDoc=globalThis.document;
globalThis.document={createElement:element};
try {
  const host=element('section');
  for (const [ja,fresh] of [[true,false],[false,true]]) {
    renderMarketPulse(host,breadth,ja,fresh);
    assert.equal(host.dataset.state,fresh?'observed':'saved');
    assert.equal(host.dataset.measured,10);assert.equal(host.dataset.eligible,14);
    const [,counts,leaders,time]=host.children;
    assert.deepEqual(counts.children.map(c=>Number(Object.values(c.attrs)[0])),[3,4,3,4]);
    const pairs=leaders.children.slice(0,2).map(row=>row.children[0]);
    assert.deepEqual(pairs.map(a=>Object.values(a.attrs)[0]),['BTC','I']);
    assert.deepEqual(pairs.map(a=>a.textContent),['BTC +3.00%','I -4.00%']);
    assert(pairs[0].href.startsWith(ja?'/assets/':'/en/assets/'));
    assert.equal(Date.parse(time.children[0].dateTime),breadth.end);
    assert(time.children[0].textContent.endsWith('JST'));
  }
  renderMarketPulse(host,{...breadth,btc:null,winners:[],losers:[]},false,false);
  assert.equal(host.children[2].children[0].textContent,'No gains in sample');
  assert.equal(host.children[2].children[1].textContent,'No declines in sample');
  assert.equal(host.children[2].children[2].textContent,'BTC not comparable');
}finally{if(oldDoc===undefined)delete globalThis.document;else globalThis.document=oldDoc;}
console.log('First-screen market pulse matches the complete sample, excluded count, direction, leaders and original observation time.');
const {operatorCoveragePair}=await import('../web/listing-filter.mjs');
const listingEvidence=[{id:'x',name:'X',assets:{BTC:{order_book:['https://example.com/btc']},ETH:{dealer:['https://example.com/eth']}}},{id:'y',name:'Y',assets:{BTC:{order_book:['https://example.com/x']},XRP:{order_book:['https://example.com/y']}}},{id:'z',name:'Z',assets:{DOGE:{dealer:['https://example.com/z']}}}];
const pairBook=operatorCoveragePair(listingEvidence,'x','y','book'),pairAll=operatorCoveragePair(listingEvidence,'x','y','all');
assert.deepEqual([pairBook.first_count,pairBook.second_count,pairBook.combined,pairBook.shared,pairBook.extra,pairBook.eligible],[1,2,2,1,1,2]);
assert.deepEqual([pairAll.first_count,pairAll.second_count,pairAll.combined,pairAll.shared,pairAll.extra,pairAll.eligible],[2,2,3,1,1,4]);
assert.deepEqual(pairBook.additional,['XRP']);assert.deepEqual(pairBook.common,['BTC']);
assert.equal(operatorCoveragePair(listingEvidence,'x','x','all'),null);assert.equal(operatorCoveragePair(listingEvidence,'x','missing','all'),null);
assert.equal(operatorCoveragePair(listingEvidence,'x','y','invalid'),null);
console.log('One/two-operator spot coverage: same documented ticker deduplication, mode boundaries, shared and incremental coverage verified.');

const {marketCapCoverage}=await import('../web/market-table.mjs');
const capNow=Date.parse('2026-12-27T16:00:00Z');
const capRow=(time,capKind='ticker')=>({cap:{time,amount_usd:10},capKind});
assert.deepEqual(marketCapCoverage([capRow('2026-12-27T15:45:00Z'),
 capRow('2026-12-27T14:59:00Z'),capRow('2026-12-26T00:00:00Z','other'),{cap:null}],capNow),
 {total:4,measured:3,recent:1,older:1,other:1,missing:1});

const {matchesOperatorListingMode}=await import('../web/listing-filter.mjs');
assert(!matchesOperatorListingMode('all','unconfirmed'));
assert(matchesOperatorListingMode('all','dealer_only'));
assert(!matchesOperatorListingMode('book','dealer_only'));
assert(matchesOperatorListingMode('book','both'));
assert(matchesOperatorListingMode('unconfirmed','unconfirmed'));
console.log('Operator-specific listing mode evidence never promotes another venue’s order-book document.');
