import assert from 'node:assert/strict';
import {fundamentalTicker} from '../web/asset-analysis.mjs';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {matchesListing, matchesListingMode, matchesOperatorListingMode, matchingOperators, operatorCoveragePair, selectedCoveragePlan} from '../web/listing-filter.mjs';
import {newQaPage,analyticsGuardTotals} from './analytics-guard.mjs';
import {verifyAnalyticsGuard} from './analytics-guard-browser.mjs';
import reviewedNews from '../data/reviewed-news.mjs';
assert(matchesListing('ＢＴＣ コインチェック','BTC ビットコイン コインチェック'));
assert(!matchesListing('ETH','BTC ビットコイン'));
assert(matchesListingMode('book','both'));
assert(matchesListingMode('book','book_only'));
assert(!matchesListingMode('book','dealer_only'));
assert(!matchesListingMode('unknown','unknown'));
assert(matchesListing('', 'anything'));
const evidenceFixture = [
  {name:'A',assets:{BTC:{order_book:['one']},ETH:{order_book:['two']},XRP:{dealer:['three']}}},
  {name:'B',assets:{BTC:{order_book:['one']},ETH:{order_book:['two']},XRP:{order_book:['three']}}},
  {name:'C',assets:{BTC:{order_book:['one']},ETH:{order_book:['two']}}},
];
assert.deepEqual(matchingOperators(evidenceFixture,['BTC','ETH','XRP'],'book').map(x => x.name),['B']);
assert.deepEqual(matchingOperators(evidenceFixture,['BTC','ETH','XRP'],'all').map(x => x.name),['A','B']);
assert.deepEqual(matchingOperators(evidenceFixture,['BTC','ETH',''],'book').map(x => x.name),['A','B','C']);
assert.deepEqual(matchingOperators(evidenceFixture,['BTC','BTC',''],'book'),[]);

const pairFixture=[{id:'a',name:'A',assets:{BTC:{order_book:['https://a.example']},XRP:{dealer:['https://a.example/dealer']}}},
 {id:'b',name:'B',assets:{XRP:{order_book:['https://b.example']},ETH:{order_book:['https://b.example/eth']}}},
 {id:'c',name:'C',assets:{ETH:{dealer:['https://c.example']}}}];
assert.equal(selectedCoveragePlan(pairFixture,['BTC','XRP','ETH'],'book').pair_count,1);
assert.deepEqual(selectedCoveragePlan(pairFixture,['BTC','XRP','ETH'],'book').counts,{BTC:1,XRP:1,ETH:1});
assert.equal(selectedCoveragePlan(pairFixture,['BTC','XRP'],'all').complete,1);
assert.deepEqual(selectedCoveragePlan(pairFixture,['BTC','DOGE'],'all').missing,['DOGE']);


// Match the exact saved snapshot rather than requiring three winners in a falling market.
function expectedSavedGainers(market) {
  const cutoff = Date.parse(market.built_at);
  const eligible = new Set(market.registry.venue_notices.filter(row =>
    row.retail_account_source_url && row.state === 'spot_modes_listed' &&
    row.modes?.some(mode => ['dealer','order_book','brokered_dealer'].includes(mode))).map(row => row.symbol));
  return Object.entries(market.latest_tickers).filter(([symbol, q]) =>
    eligible.has(symbol) && q.source_url === 'https://api.alternative.me/v2/ticker/?limit=0' &&
    Number.isFinite(q.change_24h) && q.change_24h > 0 &&
    cutoff - 3600000 < Date.parse(q.time) && Date.parse(q.time) <= Date.parse(q.retrieved_at) &&
    Date.parse(q.retrieved_at) <= cutoff).sort(([a,x],[b,y]) =>
      y.change_24h - x.change_24h || (a < b ? -1 : 1)).slice(0,3).map(([symbol,q]) => ({symbol,change:q.change_24h}));
}

async function assertSavedGainers(page, market) {
  const expected = expectedSavedGainers(market);
  const cards = page.locator('#gainers-list > a[data-asset]');
  assert.deepEqual(await cards.evaluateAll(items => items.map(item => ({symbol:item.dataset.asset,change:Number(item.dataset.change)}))),expected);
  if (expected.length) {
    assert.equal(await page.locator('#gainers-list > *').count(), expected.length);
    assert.equal(await page.locator('#gainers-list .gainer-missing').count(),0);
  } else {
    assert.equal(await page.locator('#gainers-list .gainer-missing').count(),3);
  }
}

async function verifyMarketCapExample(page, market, language) {
  const symbols = ['XRP', 'SOL'];
  const quotes = symbols.map(symbol => market.latest_tickers[symbol]);
  const source = 'https://api.alternative.me/v2/ticker/?limit=0';
  const cutoff = Date.parse(market.built_at);
  const available = quotes.every(row => row?.source_url === source &&
    [row.amount_usd,row.reported_circulating,row.cap_usd].every(number => Number.isFinite(number) && number > 0) &&
    Date.parse(row.time) <= Date.parse(row.retrieved_at) && Date.parse(row.retrieved_at) <= cutoff &&
    cutoff - Date.parse(row.time) <= 3600000 &&
    Math.abs(row.amount_usd * row.reported_circulating - row.cap_usd) <= .02 * Math.max(row.amount_usd * row.reported_circulating,row.cap_usd)) &&
    Date.parse(quotes[0].time) === Date.parse(quotes[1].time);
  const comparison = page.locator('#market-cap-example');
  assert.equal(await comparison.count(), available ? 1 : 0);
  if (!available) return;
  assert(await comparison.isVisible());
  assert.equal(await comparison.locator('a[href="' + source + '"]').count(), 1);
  assert.equal(await comparison.locator('a[href="/market.json"]').count(), 1);
  assert.equal(Date.parse(await comparison.locator('time').getAttribute('datetime')), Date.parse(quotes[0].time));
  const scale = language === 'ja' ? 1e8 : 1e9;
  for (const [i, symbol] of symbols.entries()) {
    const cells = await comparison.locator('tr[data-symbol="' + symbol + '"] td').allTextContents();
    assert.equal(cells.length, 3);
    const values = cells.map(value => Number(value.replaceAll(',', '')));
    const q = quotes[i];
    assert(Math.abs(values[0] - q.amount_usd) <= Math.abs(q.amount_usd) * 1e-7);
    assert(Math.abs(values[1] - q.reported_circulating / scale) <= .005001);
    assert(Math.abs(values[2] - q.cap_usd / scale) <= .005001);
  }
  assert(await comparison.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
  assert(await comparison.locator('.world-scroll').evaluate(region => region.scrollWidth <= region.clientWidth + 1));
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
}

async function verifyFirstScreenPulse(page,viewport){
  const home=page.locator('#home');
  assert(await home.isVisible());
  assert(!await home.locator('#market-pulse').isVisible());
  assert(!await home.locator('#market-breadth').isVisible());
  assert(!await home.locator('#research-links').isVisible());
  assert(!await home.locator('.market-news').isVisible());
  assert(!await home.locator('#home-quotes').isVisible());
  assert(await home.locator('#gainers-list').isVisible());
  assert(await home.locator('#market-table table').isVisible());
  assert.equal(await home.locator('#market-table table').count(),1);
  // The complete screen, including BELOW the price table, must have exactly
  // one visible table and no explanatory/research panels even after expansion.
  assert.equal(await home.locator('table:visible').count(),1);
  for (const selector of [
    '#market-close-extremes','#drawdown-case-home','#market-period-returns',
    '.home-disclosure','.market-reading-resources','#market-reading-resources',
    '#market-access-note','#coinlore-comparison','#market-basics'
  ]) assert.equal(await home.locator(selector+':visible').count(),0,selector);
  const visibleChildren=await home.locator('.market-list > :visible').evaluateAll(nodes=>
    nodes.map(n=>n.id||n.className));
  assert(visibleChildren.every(id=>['market-section-heading','market-table','market-expand'].includes(id)),
    'unexpected market-list child: '+visibleChildren.join(','));
  assert.equal(await home.locator('#market-table tbody time:visible').count(),0);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
}

async function openMarketDetail(page){
  await page.evaluate(()=>location.hash='home-details');
  await page.locator('#home.detail-mode, #home:has(#home-details:target)').waitFor();
  await page.locator('#research-links').waitFor();
}

async function verifyOperatorBreadth(page,viewport,language){
  const section=page.locator('#listing-breadth');assert(await section.isVisible());
  const evidence=JSON.parse(await page.locator('#listing-compare').getAttribute('data-evidence'));
  assert(evidence.length>=2&&new Set(evidence.map(row=>row.id)).size===evidence.length);
  const summaries=await section.locator('[data-coverage-mode]').evaluateAll(rows=>rows.map(row=>({mode:row.dataset.coverageMode,universe:Number(row.dataset.coverageUniverse),single:Number(row.dataset.single),pair:Number(row.dataset.pair),ties:Number(row.dataset.ties)})));
  for(const {mode,universe,single,pair,ties} of summaries){
    const pairs=[];
    for(let a=0;a<evidence.length;a++)for(let b=a+1;b<evidence.length;b++){
      const item=operatorCoveragePair(evidence,evidence[a].id,evidence[b].id,mode);
      if(item.first_count&&item.second_count)pairs.push(item);
    }
    assert(pairs.length);assert(pairs.every(row=>row.eligible===universe));
    assert.equal(single,Math.max(...pairs.flatMap(row=>[row.first_count,row.second_count])));
    assert.equal(pair,Math.max(...pairs.map(row=>row.combined)));
    assert.equal(ties,pairs.filter(row=>row.combined===pair).length);
  }
  assert(await section.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&(!document.querySelector('#listing-compare')||Boolean(el.compareDocumentPosition(document.querySelector('#listing-compare'))&Node.DOCUMENT_POSITION_FOLLOWING))));
  if(viewport.width===390){
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.waitForFunction(()=>scrollY<=1);
    const framing=await section.evaluate(el=>{const result=el.querySelector('.breadth-maxima').getBoundingClientRect(),reviewed=el.querySelector('#listing-breadth-reviewed').getBoundingClientRect();return {top:result.top,bottom:result.bottom,reviewBottom:reviewed.bottom,height:innerHeight,scroll:scrollY};});
    assert(framing.top>=0&&framing.bottom<=framing.height&&framing.reviewBottom<=framing.height,'First operator coverage result or review date requires scrolling: '+JSON.stringify(framing));
  }
  const details=section.locator('#listing-breadth-personal');await details.locator(':scope > summary').click();
  const first=section.locator('#listing-breadth-first'),second=section.locator('#listing-breadth-second'),mode=section.locator('#listing-breadth-mode'),result=section.locator('#listing-breadth-result');
  const original=[await first.inputValue(),await second.inputValue(),await mode.inputValue()];
  async function confirmPair(a,b,m){
    const expected=operatorCoveragePair(evidence,a,b,m);assert(expected);
    for(const key of ['first_count','second_count','eligible','combined','shared','extra'])assert.equal(Number(await result.getAttribute('data-breadth-'+key.replaceAll('_','-'))),expected[key]);
    for(const key of ['additional','common']){
      const links=result.locator('[data-breadth-assets="'+key+'"] [data-breadth-symbol]');
      assert.deepEqual(await links.evaluateAll(rows=>rows.map(row=>row.dataset.breadthSymbol)),expected[key]);
      assert(await links.evaluateAll(rows=>rows.every(row=>row.pathname.endsWith('/assets/'+row.dataset.breadthSymbol.toLowerCase()+'/')&&row.hash==='#spot-access')));
    }
    assert.equal(expected.combined,expected.first_count+expected.second_count-expected.shared);
    assert.equal(expected.extra,expected.combined-expected.first_count);
  }
  await confirmPair(...original);
  await mode.selectOption('all');await first.selectOption(evidence[0].id);await second.selectOption(evidence[1].id);
  await confirmPair(evidence[0].id,evidence[1].id,'all');
  await mode.selectOption('book');await confirmPair(evidence[0].id,evidence[1].id,'book');
  await second.selectOption(evidence[0].id);assert.equal(await result.getAttribute('data-breadth-combined'),null);
  assert.match(await result.innerText(),language==='ja'?/異なる2社/:/two different operators/);
  await first.selectOption(original[0]);await second.selectOption(original[1]);await mode.selectOption(original[2]);await confirmPair(...original);
  await details.locator(':scope > summary').click();assert(!await result.isVisible());
}

async function verifyReviewedNewsFrontPage(browser,entry){
  const now=Date.now();const recent=reviewedNews.articles.filter(article=>article.independent_review===true&&Date.parse(article.reviewed_at)<=now&&now-Date.parse(article.reviewed_at)<86400000);
  if(!recent.length)return;
  for(const language of ['ja','en']){
    const page=await newQaPage(browser,{viewport:{width:390,height:844},isMobile:true,hasTouch:true},entry.href),errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    try {
      await page.goto(new URL(language==='ja'?'/news/':'/en/news/',entry).href);
      await page.waitForLoadState('networkidle');
      assert.match(await page.title(),language==='ja'?/仮想通貨・暗号資産ニュース/:/Crypto News: Verified Announcements/);
      const health=page.locator('#news-editorial-health');assert(await health.isVisible());
      assert.match(await health.innerText(),language==='ja'?/自動収集確認/:/automatic collection check|Automatic collection checked/);
      assert.match(await health.innerText(),language==='ja'?/独立一次情報確認/:/Independently reviewed primary sources/);
      assert(await health.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.getBoundingClientRect().top<innerHeight));
      const urls=await page.locator('[data-news-url]').evaluateAll(rows=>rows.map(row=>row.dataset.newsUrl));
      assert(urls.length<=12&&new Set(urls).size===urls.length);
      for(const article of recent){
        const row=page.locator('[data-news-url="'+article.url+'"]');
        if(!await row.count())continue; // the latest twelve may change as new genuine articles arrive
        assert.equal(await row.count(),1);assert.equal(await row.getAttribute('data-news-date'),article.date);
        assert.match(await row.innerText(),language==='ja'?/発表日（時刻未確認）/:/Published date \(time unconfirmed\)/);
        assert.match(await row.innerText(),language==='ja'?/独立確認/:/Independent review/);
        assert(await row.locator('a[href="'+article.url+'"]').count()===1);
      }
      assert.deepEqual(errors,[]);
    } finally {await page.close();}
  }
}


async function verifyNewsNavigationScope(browser,entry){
  const page=await newQaPage(browser,{viewport:{width:390,height:844},isMobile:true,hasTouch:true},entry.href);
  let release,complete;
  const held=new Promise(resolve=>{release=resolve;});
  const done=new Promise(resolve=>{complete=resolve;});
  let savedRequests=0;const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('request',request=>{if(new URL(request.url()).pathname==='/news-index-saved.json')savedRequests++;});
  try{
    await page.route(url=>url.pathname==='/news/'&&url.searchParams.get('format')==='index',async route=>{
      await held;
      try{await route.fulfill({status:503,contentType:'application/json',body:'{}'});}catch{}
      finally{complete();}
    });
    const begun=page.waitForRequest(request=>{
      const url=new URL(request.url());return url.pathname==='/news/'&&url.searchParams.get('format')==='index';
    },{timeout:20000});
    await page.goto(entry.href);
    await begun;
    // Real document navigation with the original source response still pending.
    await page.goto(new URL('/assets/',entry).href);
    release();await done;
    await page.locator('#all-assets').waitFor();
    await page.waitForLoadState('networkidle');
    assert.equal(savedRequests,0);
    assert.deepEqual(errors,[]);
    console.log('News navigation scope: obsolete document made no saved-index request.');
  } finally {release();await page.close();}
}

const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const production = readFileSync(new URL('../data/character-production.csv', import.meta.url), 'utf8')
  .split('\n').map(row => row.split(',')).filter(([, , state]) => ['original_still', 'authored_pose_preview'].includes(state))
  .map(([symbol]) => symbol);

const browser = await engine.launch({
  ...(engine === chromium ? {executablePath: process.env.CI_CHROMIUM ?? undefined, args: ['--no-sandbox']} : {}),
  ...(process.env.CI_BROWSER_PROXY ? {proxy: {server: process.env.CI_BROWSER_PROXY}} : {}),
});
try {
  await verifyAnalyticsGuard(browser);
  await verifyReviewedNewsFrontPage(browser,new URL(process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/'));
  await verifyNewsNavigationScope(browser,new URL(process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/'));
  for (const viewport of [{width: 390, height: 844}, {width: 844, height: 390}, {width: 1440, height: 900}]) {
    const page = await newQaPage(browser,{viewport, isMobile: viewport.width < 1000, hasTouch: viewport.width < 1000});

    if (viewport.width === 390) await page.addInitScript(() => { window.IntersectionObserver = undefined; });
    const errors = [];
    const rawIndexRequests=[];
    page.on('request',request=>{if(request.url().startsWith('https://raw.githubusercontent.com/Mike05102/crypto-intelligence/')&&request.url().endsWith('/official-news.json'))rawIndexRequests.push(request.url());});
    page.on('pageerror', error => errors.push(error.message));
    const entry = new URL(process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/');
    if (viewport.width === 390) entry.searchParams.set('view','rankings');
    await page.goto(entry.href);
    if (viewport.width === 390) await page.waitForURL(value=>!value.searchParams.has('view'));
    await page.waitForSelector('#market-table table[data-order="cap"] tbody tr');
    assert.equal(await page.locator('#saved-market-prices').count(),0);
    assert.equal(await page.locator('#saved-cap-ranking').count(),0);
    assert.match(await page.locator('#market-order-status').textContent(),/全候補 .*時価総額参考値.*未取得/);
    if(viewport.width===390){
      // Exercise the old URLs in a separate guarded browser. Do not navigate
      // away from a real page while its market/news requests are still pending.
      const legacy=await newQaPage(browser,{viewport,isMobile:true,hasTouch:true},entry.href);
      const legacyErrors=[];
      legacy.on('pageerror',error=>legacyErrors.push(error.message));
      await legacy.addInitScript(()=>{
        localStorage.setItem('ci-language','en');
        window.__ciLegacyMarketSettled=false;
        document.addEventListener('ci-market-observations',()=>{window.__ciLegacyMarketSettled=true;});
      });
      try {
        async function visitLegacy(address,pathname,language){
          await legacy.goto(new URL(address,entry).href);
          await legacy.waitForURL(value=>value.pathname===pathname&&!value.searchParams.has('lang')&&value.searchParams.get('utm_source')==='legacy-test');
          assert.equal(await legacy.locator('html').getAttribute('lang'),language);
          await legacy.waitForSelector('#market-table table[data-order="cap"] tbody tr');
          await legacy.waitForFunction(()=>window.__ciLegacyMarketSettled===true);
          await legacy.waitForLoadState('networkidle');
          await legacy.evaluate(()=>window.scrollTo(0,0));
          await verifyFirstScreenPulse(legacy,viewport);
        }
        await visitLegacy('/?lang=ja&utm_source=legacy-test#home','/','ja');
        await visitLegacy('/?lang=en&utm_source=legacy-test#home','/en/','en');
        assert.deepEqual(legacyErrors,[]);
      } finally { await legacy.close(); }
      assert.equal(await page.locator('html').getAttribute('lang'),'ja');
      await page.evaluate(()=>window.scrollTo(0,0));
      await verifyFirstScreenPulse(page,viewport);
    }

    const compactExpand=page.locator('#market-expand');
    if(await compactExpand.isVisible()){
      // Assert the button state and wait for each actual table transition,
      // rather than treating two taps as proof that the responsive table collapsed.
      assert.equal(await compactExpand.getAttribute('aria-expanded'),'false');
      await compactExpand.click();
      await page.waitForFunction(()=>document.querySelector('#market-expand')?.getAttribute('aria-expanded')==='true'&&document.querySelectorAll('#market-table tbody tr').length>10);
      await verifyFirstScreenPulse(page,viewport);
      await compactExpand.click();
      await page.waitForFunction(()=>document.querySelector('#market-expand')?.getAttribute('aria-expanded')==='false'&&document.querySelectorAll('#market-table tbody tr').length<=10);
      await verifyFirstScreenPulse(page,viewport);
    }
    await openMarketDetail(page);
    const hub = page.locator('#research-links');
    assert.deepEqual(await hub.locator('[data-research-path]').evaluateAll(rows=>rows.map(row=>row.dataset.researchPath)),
      ['market','access','history','assets']);
    assert.equal(await hub.locator('a[href="/#signals/market"]').count(),1);
    assert.equal(await hub.locator('a[href*="?view=rankings"]').count(),0);
    assert.equal(await hub.locator('a[href="#market-breadth"]').count(),1);
    assert.equal(await hub.locator('a[href="/assets/#asset-purpose-compare"]').count(),1);
    const shortcuts=page.locator('#home-shortcuts');
    assert.equal(await shortcuts.locator('a').count(),2);
    const primaryLinks=await hub.locator('.reader-primary a').count();
    assert(primaryLinks<=8);
    const historyMore=hub.locator('[data-research-path="history"] .reader-more');
    if(await historyMore.count()){
      assert.equal(await historyMore.locator('a:visible').count(),0);
      await historyMore.locator('summary').click();
      assert(await historyMore.locator('a:visible').count()>0);
      await historyMore.locator('summary').click();
      assert.equal(await historyMore.locator('a:visible').count(),0);
    }
    await shortcuts.locator('[data-home-jump="research"]').click();
    await page.waitForURL(u=>u.hash==='#research-links');
    assert(await hub.isVisible());
    assert(await hub.evaluate(el=>{const r=el.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0;}));
    await shortcuts.locator('[data-home-jump="prices"]').click();
    await page.waitForURL(u=>u.hash==='#market-table');
    assert(await page.locator('#market-table').isVisible());
    assert(await page.locator('#market-table').evaluate(el=>{const r=el.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0;}));
    await page.evaluate(()=>{history.replaceState(history.state,'',location.pathname+location.search);window.scrollTo(0,0);});

    const secondary = page.locator('#coinlore-comparison');
    if (await secondary.count()) {
    assert(await secondary.isVisible());
    assert.equal(await secondary.locator('a[href="https://www.coinlore.com/"]').count(),1);
    const coverageSecondary = secondary.locator('#coinlore-coverage');
    const measuredSecondary = Number(await coverageSecondary.getAttribute('data-observed'));
    const reviewedSecondary = Number(await coverageSecondary.getAttribute('data-reviewed'));
    assert(measuredSecondary <= reviewedSecondary && reviewedSecondary > 0);
    assert.equal(await secondary.locator('#coinlore-table tbody tr').count(),measuredSecondary);
    const ratioCount=Number(await secondary.locator('#coinlore-turnover-summary').getAttribute('data-ratio-count'));
    assert(ratioCount>=0&&ratioCount<=measuredSecondary);
    const shareCount=Number(await secondary.locator('#coinlore-cap-share').getAttribute('data-cap-share-count'));
    assert(shareCount>=0&&shareCount<=measuredSecondary);
    assert.equal(await secondary.locator('[data-volume-cap-ratio]').count(),measuredSecondary);
    const staleness=secondary.locator('[data-coinlore-freshness]');
    assert(await staleness.isVisible());
    assert(await staleness.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    if(viewport.width===390){
      const states=await secondary.evaluate(async original=>{
        const {updateCoinlore}=await import('/coinlore-view.mjs');
        const host=original.cloneNode(true),label=()=>host.querySelector('[data-coinlore-freshness]');
        const now=Date.parse('2026-12-27T23:36:00Z');
        host.dataset.syncedAt='2026-12-27T22:24:01Z';host.dataset.retrievedAt='2026-12-27T22:24:59Z';
        const preserved=host.querySelector('#coinlore-table').textContent;
        updateCoinlore(host,null,{},true,now);
        const stale={state:label().dataset.coinloreFreshness,text:label().textContent,preserved:host.querySelector('#coinlore-table').textContent===preserved};
        const [symbol,identity]=Object.entries(JSON.parse(host.dataset.identities))[0];
        const [id,nameid,name,kind,canonical_contract]=identity;
        // Synthetic detached-node quote fixture; never displayed to a site visitor.
        const fresh={version:1,state:'observed',source_url:host.dataset.sourceUrl,synced_at:'2026-12-27T23:11:02Z',retrieved_at:'2026-12-27T23:11:41Z',observations:{[symbol]:{id,nameid,name,kind,canonical_contract,amount_usd:100,cap_usd:1000,volume_usd_24h:100}}};
        updateCoinlore(host,fresh,{},false,now);
        const recovered={state:label().dataset.coinloreFreshness,text:label().textContent,sync:host.dataset.syncedAt,receipt:host.dataset.retrievedAt,rows:host.querySelectorAll('#coinlore-table tbody tr').length};
        const previous=host.querySelector('#coinlore-table').textContent;
        updateCoinlore(host,{...fresh,synced_at:'2026-12-27T23:37:00Z',retrieved_at:'2026-12-27T23:38:00Z'}, {},false,now);
        const rejected={sync:host.dataset.syncedAt,preserved:host.querySelector('#coinlore-table').textContent===previous};
        host.dataset.retrievedAt='';updateCoinlore(host,null,{},false,now);
        return {stale,recovered,rejected,invalid:label().dataset.coinloreFreshness};
      });
      assert.equal(states.stale.state,'stale');assert.match(states.stale.text,/1時間超/);assert(states.stale.preserved);
      assert.equal(states.recovered.state,'within-window');assert.match(states.recovered.text,/24 minutes ago/);
      assert.equal(states.recovered.sync,'2026-12-27T23:11:02Z');assert.equal(states.recovered.receipt,'2026-12-27T23:11:41Z');assert.equal(states.recovered.rows,1);
      assert.equal(states.rejected.sync,states.recovered.sync);assert(states.rejected.preserved);assert.equal(states.invalid,'unverified');
    }
    if (measuredSecondary) {
      await secondary.locator('#coinlore-details summary').click();
      assert(await secondary.locator('#coinlore-table').isVisible());
      assert.equal(await secondary.locator('#coinlore-timing time').count(),2);
      assert(await secondary.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await secondary.locator('#coinlore-details summary').click();
    }
    }
    const savedObservations = page.locator('#market-observation-summary');
    if (await savedObservations.count()) {
      const moments = await savedObservations.locator('time').evaluateAll(rows=>rows.map(row=>Date.parse(row.dateTime)));
      assert(moments.length>=1 && moments.every(Number.isFinite));
      assert(await savedObservations.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    assert.equal(await page.locator('html').getAttribute('lang'), 'ja');
    assert(await page.getByRole('heading', {name:'24時間上昇率 TOP3'}).isVisible());
    assert.equal(await page.locator('#research-links a[href="/assets/xrp/#quantum"]').count(), 2);
    assert(await page.locator('#quantum-comparison a[href="/assets/xrp/#quantum"]').isVisible());
    assert(await page.locator('#quantum-comparison a[href="/quantum-readiness/#quantum-evidence"]').isVisible());
    assert.equal(await page.locator('#spike-study a[href="/spike-research.json"]').count(), 1);
    assert.doesNotMatch(await page.locator('#quantum-comparison').innerText(), /NIST|新規発表なし|前回の差分/);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const market = await page.evaluate(async () => {
      const response = await fetch('/market.json');
      if (!response.ok) throw new Error('Unable to read the market snapshot');
      return response.json();
    });
    const freshness=page.locator('#observed');
    if(market.refresh?.recorded_at&&Date.parse(market.refresh.recorded_at)<=Date.now())await freshness.waitFor({state:'visible'});
    if(await freshness.isVisible()){
      const clocks=await freshness.locator('[data-freshness-clock]').evaluateAll(rows=>rows.map(row=>({name:row.dataset.freshnessClock,time:row.querySelector('time')?.dateTime})));
      assert.deepEqual(clocks.map(row=>row.name),['price','news','analysis']);
      for(const row of clocks)if(row.time)assert(Number.isFinite(Date.parse(row.time))&&Date.parse(row.time)<=Date.now());
      if(market.refresh?.recorded_at&&Date.parse(market.refresh.recorded_at)<=Date.now())assert.equal(Date.parse(clocks.find(r=>r.name==='analysis').time),Date.parse(market.refresh.recorded_at));
      assert(await freshness.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    await page.locator('#navigation a[href="#directory"]').click();
    await page.locator('#quotes h2').waitFor();
    const breadthCoverage = page.locator('#breadth-coverage');
    if (await breadthCoverage.count()) {
      const measured = Number(await breadthCoverage.getAttribute('data-measured'));
      const eligible = Number(await breadthCoverage.getAttribute('data-eligible'));
      const groups = await page.locator('.breadth-stats [data-count]').evaluateAll(rows => rows.map(row=>Number(row.dataset.count)));
      assert(measured >= 10 && measured <= eligible);
      assert.equal(groups.length,3);
      assert.equal(groups.reduce((a,b)=>a+b,0),measured);
      const declines=page.locator('#breadth-losers'),declineLinks=declines.locator('[data-breadth-loser]');
      const declineCount=Number(await declines.getAttribute('data-loser-count'));
      assert(declineCount>=0&&declineCount<=3);
      assert.equal(await declineLinks.count(),declineCount);
      const declineRows=await declineLinks.evaluateAll(rows=>rows.map(row=>({symbol:row.dataset.breadthLoser,change:Number(row.dataset.change),href:row.getAttribute('href')})));
      assert(declineRows.every((r,i)=>r.change<-.0001&&(i===0||r.change>=declineRows[i-1].change)&&r.href.endsWith('/assets/'+r.symbol.toLowerCase()+'/')));
      assert.equal(new Set(declineRows.map(r=>r.symbol)).size,declineCount);
      const gains=page.locator('#breadth-winners'),gainLinks=gains.locator('[data-breadth-winner]');
      const winnerCount=Number(await gains.getAttribute('data-winner-count'));
      assert.equal(winnerCount,Math.min(3,groups[0]));
      assert.equal(declineCount,Math.min(3,groups[2]));
      assert.equal(await gainLinks.count(),winnerCount);
      const gainRows=await gainLinks.evaluateAll(rows=>rows.map(row=>({symbol:row.dataset.breadthWinner,change:Number(row.dataset.change),href:row.getAttribute('href')})));
      assert(gainRows.every((r,i)=>r.change>.0001&&(i===0||r.change<=gainRows[i-1].change)&&r.href.endsWith('/assets/'+r.symbol.toLowerCase()+'/')));
      assert.equal(new Set(gainRows.map(r=>r.symbol)).size,winnerCount);
      assert(gainRows.every(r=>!declineRows.some(d=>d.symbol===r.symbol)));
      const times = await page.locator('#breadth-time time').evaluateAll(rows=>rows.map(row=>Date.parse(row.dateTime)));
      assert.equal(times.length,2); assert(times[0] <= times[1] && times[1] - times[0] <= 600000);
      assert.equal(await page.locator('#market-breadth-data a[href="https://alternative.me/crypto/api/"]').count(),1);
      assert(!(await page.locator('#market-breadth').evaluate(el=>el.scrollWidth > el.clientWidth+1)));
    }
    assert.equal(await page.locator('#directory-asset option').count(), market.data_coverage.candidates + 1);
    await page.locator('#directory-asset').selectOption('BTC');
    assert.match(await page.locator('#directory-asset option:checked').innerText(), /ビットコイン.*BTC/);
    assert.equal(await page.locator('#directory table, #directory input').count(), 0);
    assert(await page.locator('#quotes a[href="#signals/BTC/chart"]').isVisible());
    await page.locator('#directory-portrait figure[data-character="BTC"]').waitFor();
    const analysisLink = page.locator('#quotes a[href="#signals/BTC/chart"]');
    await page.locator('#directory-asset').selectOption('ETH');
    await page.locator('#directory-portrait figure[data-character="ETH"]').waitFor();
    assert.equal(await analysisLink.count(), 0);
    await page.locator('#navigation a[href="#about"]').click();
    await page.locator('#data-coverage > summary').click();
    await page.getByRole('row').filter({hasText:'参考USD価格'}).waitFor();
    await page.locator('#navigation a[href="#signals"]').click();
    await page.locator('#analysis-views a[href="#signals/compare"]').click();
    await page.waitForSelector('#comparison-chart svg path');
    const defaultArchive = ['BTC','ETH'].filter(symbol=>!market.history[symbol] && market.chart_history?.[symbol]?.display_only);
    assert.equal(await page.locator('#comparison-saved-history').count(), defaultArchive.length ? 1 : 0);
    for (const symbol of defaultArchive) {
      const saved = market.chart_history[symbol];
      const notice = page.locator('#comparison-saved-history [data-display-only-symbol="' + symbol + '"]');
      assert(await notice.isVisible());
      assert(await notice.getByRole('link',{name: saved.publisher + ' · ' + saved.license}).count() === 1);
      assert.equal(await notice.locator('a').getAttribute('href'),saved.attribution);
      assert.match(await notice.textContent(),/取得/);
      assert.match(await notice.textContent(),/最終日足終了/);
    }
    assert(!Object.keys(market.chart_history ?? {}).some(symbol=>market.history[symbol]));
    assert.equal(await page.locator('#comparison-table table:visible').count(), 0);
    await page.locator('#comparison > details > summary').click();
    assert.equal(await page.locator('#comparison-table table:visible').count(), 1);
    await page.locator('#navigation a[href="#home"]').click();
    await openMarketDetail(page);
    assert.equal(await page.locator('#heat').count(), 0);
    assert.equal(await page.locator('#home .chart-periods').count(), 0);
    assert.equal(market.home_market.end - market.home_market.start, 90 * 86400);
    const tiles = page.locator('#home-quote-grid article');
    assert.equal(await tiles.count(), Math.min(10, market.home_market.eligible));
    assert.deepEqual(await tiles.evaluateAll(rows => rows.map(row => row.dataset.symbol)),
      market.home_market.rows.map(row => row.symbol));
    assert(!(await page.locator('#home-quotes').innerText()).includes('$'));
    assert(!(await page.locator('#home-quotes').innerText()).includes('為替欠測'));
    await page.locator('#home-quotes .compact-reading').filter({hasText:'参考円価格'}).first().waitFor();
    const accents = await page.locator('#home .market-section-heading h2').evaluateAll(headings =>
      headings.filter(heading => !heading.closest('#market-basics')).map(heading => {
        const style = getComputedStyle(heading);
        return [style.color, style.borderInlineStartWidth];
      }));
    assert.equal(new Set(accents.map(([color]) => color)).size, 4);
    assert(accents.every(([, marker]) => marker === '2px'));
    // The additional SEO primer is a separate editorial section, not a market dashboard accent.
    const basics = page.locator('#market-basics');
    const feedCompare=page.locator('#price-feed-comparison');
    if(await feedCompare.count()){
      assert(await feedCompare.isVisible());
      assert.equal(await feedCompare.locator('tbody tr').count(),Number(await feedCompare.getAttribute('data-feed-count')));
      assert.equal(await feedCompare.locator('time').count(),2*Number(await feedCompare.getAttribute('data-feed-count')));
      assert(await feedCompare.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      assert.equal(await feedCompare.locator('a[href="https://bitflyer.com/ja-jp/faq/4-9"]').count(),1);
    }

    assert(await basics.getByRole('heading', {name:'暗号資産（仮想通貨）とは？価格一覧の見方'}).isVisible());
    assert.equal(await basics.locator('dl dt').count(), 4);
    assert(await basics.locator('a[href^="https://www.boj.or.jp/"]').isVisible());
    assert(await basics.locator('a[href^="https://www.fsa.go.jp/"]').isVisible());
    assert.equal(await basics.locator('h2').count(), 1);
    assert(await basics.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
    await verifyMarketCapExample(page, market, 'ja');
    const clock = page.locator('#home #observed');
    await clock.waitFor();
    const separate=clock.locator('[data-freshness-clock]');
    assert.equal(await separate.count(),3);
    for(const [kind,label] of [['price','価格 最新観測'],['news','ニュース 取得成功'],['analysis','分析 実行記録']]){
      const row=clock.locator('[data-freshness-clock="'+kind+'"]');
      assert((await row.textContent()).includes(label));
      const time=row.locator('time');
      if(await time.count()){
        assert.equal(await time.count(),1);
        assert.match(await time.textContent(),/JST$/);
        assert(Date.parse(await time.getAttribute('datetime'))<=Date.now());
      }else assert.match(await row.textContent(),/未確認/);
    }
    assert.doesNotMatch(await clock.textContent(),/最終更新/);
    assert(await page.locator('.ci-shell .world-header').evaluate(header => {
      const brand = header.querySelector('.world-brand').getBoundingClientRect();
      return [...header.querySelectorAll('#language')].every(item => {
        const other = item.getBoundingClientRect();
        return brand.right <= other.left || brand.bottom <= other.top || other.right <= brand.left || other.bottom <= brand.top;
      });
    }));
    const feeds = market.news.official_feeds;
    assert(feeds.some(feed => feed.category === 'adoption'));
    assert(feeds.some(feed => feed.id === 'BTC-BLOG'));
    assert(feeds.some(feed => feed.id === 'GMO') && feeds.some(feed => feed.id === 'ZAIF'));
    assert.equal(new Set(feeds.map(feed => feed.source)).size, feeds.length);
    assert.equal(await page.locator('#map, .market-map').count(), 0);
    const marketTable = page.locator('#market-table');
    const expandForDetail=page.locator('#market-expand');
    if(await expandForDetail.getAttribute('aria-expanded')==='true'){
      await expandForDetail.click();
      await page.waitForFunction(()=>document.querySelector('#market-expand')?.getAttribute('aria-expanded')==='false'&&document.querySelectorAll('#market-table tbody tr').length<=10);
    }
    assert.equal(await marketTable.locator('tbody tr').count(), Math.min(10, market.data_coverage.candidates));
    const caps = await marketTable.locator('tbody tr').evaluateAll(rows => rows.map(row => Number(row.dataset.capUsd ?? 0)));
    assert(caps.every((cap,i) => i === 0 || cap <= caps[i-1]));
    const order=page.locator('#market-order');
    await order.waitFor({state:'visible'});
    assert.equal(await order.inputValue(),'cap');
    for(const mode of ['down','up']){
      await order.selectOption(mode);
      assert.equal(await marketTable.locator('table').getAttribute('data-order'),mode);
      const measured=await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>Number(row.dataset.rankChange)));
      assert(measured.every((v,i)=>Number.isFinite(v)&&(i===0||(mode==='up'?v<=measured[i-1]:v>=measured[i-1]))));
      assert.equal(await marketTable.locator('thead th').nth(3).getAttribute('aria-sort'),mode==='up'?'descending':'ascending');
      assert(await page.locator('#market-order-status').isVisible());
      if(measured.length===0) assert.match(await page.locator('#market-order-status').textContent(),/未取得/);
    }
    const dailyPeriods=market.aligned_return_periods;
    if(dailyPeriods?.rows?.length){
      const periodSummary=page.locator('#market-period-returns');
      assert.equal(await periodSummary.locator('tbody tr').count(),2);
      const closeExtremes=page.locator('#market-close-extremes');
      assert.equal(await closeExtremes.locator('[data-extreme-days]').count(),2);
      assert.equal(Number(await closeExtremes.getAttribute('data-extreme-count')),dailyPeriods.rows.length);
      const groupTotals=await closeExtremes.locator('[data-extreme-days]').evaluateAll(rows=>rows.map(r=>['high','low','tie','inside'].reduce((n,k)=>n+Number(r.dataset[k]),0)));
      assert.deepEqual(groupTotals,[dailyPeriods.rows.length,dailyPeriods.rows.length]);
      assert(await closeExtremes.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      assert(await periodSummary.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      const {alignedPeriodRanking}=await import('../web/market-table.mjs');
      for(const mode of ['7up','7down','30up','30down']){
        await order.selectOption(mode);
        const expected=alignedPeriodRanking(dailyPeriods,mode);
        const names=await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.symbol));
        assert.deepEqual(names,expected.ranked.slice(0,10).map(r=>r[0]));
        assert.equal(await marketTable.locator('thead th').nth(3).getAttribute('aria-sort'),expected.ascending?'ascending':'descending');
        assert.match(await marketTable.locator('thead th').nth(3).textContent(),/確定USD/);
        assert.match(await page.locator('#market-order-status').textContent(),new RegExp(dailyPeriods.rows.length+'/'+dailyPeriods.eligible));
        const picked=expected.ranked[0][0];
        await page.locator('#market-search').fill(picked);
        assert.deepEqual(await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.symbol)),[picked]);
        assert.equal(await order.inputValue(),mode);
        assert(await marketTable.locator('.market-access-link').count());
        await page.locator('#market-search-clear').click();
        assert.equal(await order.inputValue(),mode);
      }
    }
    await order.selectOption('cap');
    assert.equal(await marketTable.locator('tbody tr').count(),Math.min(10,market.data_coverage.candidates));
    assert.equal(await marketTable.locator('thead th').nth(1).getAttribute('aria-sort'),'descending');
    assert(await page.locator('#market-order-controls').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    const marketSearch=page.locator('#market-search');
    assert(await marketSearch.isVisible());
    assert(await page.locator('#market-search-controls').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    assert(await marketSearch.evaluate(el=>el.getBoundingClientRect().height>=44));
    await marketSearch.fill('ＢＴＣ');
    assert.deepEqual(await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.symbol)),['BTC']);
    assert(await marketTable.locator('a[href="#signals/BTC/chart"]').count());
    await marketSearch.fill('りっぷる');
    assert.deepEqual(await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.symbol)),['XRP']);
    await marketSearch.fill('Solana');
    assert(await marketTable.locator('tr[data-symbol="SOL"]').count());
    await marketSearch.fill('ビットコインキャッシュ');
    const cash=await marketTable.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.symbol));
    assert(cash.includes('BCH')&&cash.includes('BCC'));
    await marketSearch.fill('zzzz-no-such-asset-12345');
    assert.equal(await marketTable.locator('tbody tr').count(),0);
    assert.match(await page.locator('#market-search-status').textContent(),/0\/0/);
    await page.locator('#market-search-clear').click();
    assert.equal(await marketSearch.inputValue(),'');
    assert.equal(await order.inputValue(),'cap');
    assert.equal(await marketTable.locator('tbody tr').count(),Math.min(10,market.data_coverage.candidates));

    await page.locator('#market-expand').click();
    assert.equal(await marketTable.locator('tbody tr').count(), market.data_coverage.candidates);
    assert(await marketTable.evaluate(panel => panel.scrollWidth <= panel.clientWidth + 1));
    const evidenceLinks=marketTable.locator('.market-access-link');
    assert.equal(await evidenceLinks.count(),market.data_coverage.candidates);
    const cotRow=marketTable.locator('tr[data-symbol="COT"]');
    if(await cotRow.count()){
      const cotEvidence=cotRow.locator('.market-access-link');
      assert.equal(await cotEvidence.getAttribute('href'),'/assets/cot/#access-evidence');
      assert.equal(await cotEvidence.getAttribute('data-warning'),'true');
      assert(await cotRow.locator('a[href="#signals/COT/chart"]').count());
      assert(await cotEvidence.evaluate(el=>el.getBoundingClientRect().height>=24 && el.scrollWidth<=el.clientWidth+1));
      const lookup=await page.request.get(new URL(await cotEvidence.getAttribute('href'),page.url()).href);
      assert(lookup.ok());
      assert.match(await lookup.text(),/id="access-evidence"/);
    }
    assert(await page.locator('#market-access-note').isVisible());
    await page.locator('#market-expand').click();
    for (const row of market.home_market.rows) {
      const tile = page.locator('.home-quote[data-symbol="' + row.symbol + '"]');
      const chart = tile.getByRole('group', {name:'90日の参考円価格 · JPY'});
      assert.equal(await chart.count(), row.price.length ? 1 : 0);
      if (row.price.length) {
        assert.equal(await chart.locator('rect').count(), 0);
        const out = await chart.locator('xpath=following-sibling::output[1]').textContent();
        assert.match(out, /¥/);
        if (row.price.some((point,i) => i > 0 && point.end - row.price[i-1].end > 86400)) {
          assert((await chart.locator('path').getAttribute('d')).match(/M/g).length > 1);
        }
      }
      const bars = tile.locator('svg rect');
      assert.equal(await bars.count(), row.volume.length);
    }
    await page.locator('#home #today-news > :first-child').waitFor();
    assert.equal(await page.locator('#market-table time:visible, #gainers-list time:visible').count(), 0);
    const provenance = page.locator('.market-list > .home-disclosure > summary');
    await provenance.click();
    assert(await page.locator('#market-table time:visible').count() > 0);
    await provenance.click();
    assert(await page.locator('#today-news time').evaluateAll(items => items.every(item => {
      const now = Date.now();
      const day = time => new Date(time + 9 * 3600000).toISOString().slice(0,10);
      const stamp = Date.parse(item.dateTime);
      if (item.dateTime.length === 10) return item.dateTime >= day(now - 48 * 3600000) && item.dateTime <= day(now);
      return stamp <= now && day(stamp) >= day(now - 48 * 3600000);
    })));
    const priced = market.home_market.rows.find(row => row.price.length > 1 && market.history[row.symbol]?.row_count > 40);
    if (priced) {
      await page.locator('.home-quote[data-symbol="' + priced.symbol + '"] a[href^="#signals"]').click();
      await page.waitForURL('**/#signals/' + priced.symbol + '/chart');
      const selection = page.locator('#asset-analysis-panel .chart-periods');
      await selection.getByRole('button', {name:'1年', exact:true}).click();
      assert.equal(await selection.locator('[aria-pressed="true"]').textContent(), '1年');
    }
    await page.locator('#navigation a[href="#news"]').click();
    assert.equal(await page.locator('#news-themes table tbody tr').count(), 5);
    assert.equal(await page.locator('#news-list #news-themes, #recent-news').count(), 0);
    const firstStory = page.locator('#news-list article').first();
    assert.equal(await firstStory.locator('details[open]').count(), 0);
    await firstStory.locator('summary').click();
    await firstStory.getByRole('link', {name:'公式資料・出典（外部）'}).waitFor();
    await firstStory.locator('summary').click();
    assert.equal(await firstStory.locator('details[open]').count(), 0);
    await page.locator('#news-asset').selectOption('XRP');
    await page.locator('#news-list article').filter({hasText:'XLS-66'}).waitFor();
    await page.locator('#news-date').fill('2026-12-04');
    await page.locator('#news-list').getByRole('heading', {name:/2027年の優先事項/}).waitFor();
    assert.equal(await page.locator('#news-list article').filter({hasText:'XLS-66'}).count(), 0);
    await page.locator('#news-date').fill('');
    await page.locator('#news-asset').selectOption('SNPT');
    await page.locator('#news-category').selectOption('listing');
    await page.locator('#news-list article').filter({hasText:'Zaif'}).waitFor();
    await page.locator('#news-asset').selectOption('SAND');
    await page.locator('#news-list article').first().locator('summary').click();
    await page.locator('#news-list article').first().getByRole('link', {name:'公式資料・出典（外部）'}).waitFor();
    assert((await page.locator('#news-list article').allTextContents()).filter(text => text.includes('12月10日')).length >= 2);
    await page.locator('#news-list article').filter({hasText:'DMM Bitcoinからの資産移管'}).waitFor();
    await page.locator('#navigation a[href="#signals"]').click();
    const panel = page.locator('#asset-analysis-panel');
    const assetSignals = page.locator('#asset-signal-choice');
    await page.locator('#signal-asset').selectOption('BTC');
    const resetPeriod = panel.getByRole('button', {name:'3か月',exact:true});
    await resetPeriod.click();
    assert.equal(await clock.isVisible(), false);
    await panel.getByRole('heading', {name:'RSI (14)'}).waitFor();
    const quickRead = panel.locator('.analysis-at-a-glance');
    assert.deepEqual(await quickRead.locator('dt').allTextContents(), ['確定終値','7日騰落率','30日騰落率']);
    assert.equal(await quickRead.locator('dd:visible').count(), 3);
    const chartMethods = panel.locator('.signal-evidence-method').filter({hasText:'指標・観測方法・出典'});
    assert.equal(await chartMethods.locator('table:visible').count(),0);
    await chartMethods.locator('summary').click();
    assert(await chartMethods.locator('table:visible').count() >= 2);
    await chartMethods.locator('summary').click();
    if (market.chart_history?.BTC) {
      assert(!market.history.BTC && market.chart_history.BTC.display_only);
      assert(await panel.getByRole('link', {name:'The Bitcoin Time Machine (CC BY 4.0)'}).isVisible());
    }
    await panel.getByRole('heading', {name:'MACD (12, 26, 9)'}).waitFor();
    assert.equal(await assetSignals.locator('option[value^="CI-"]').count(), 8);
    assert.equal(await panel.locator('.asset-signal-overview, .analysis-metrics').count(), 0);
    const averages = panel.getByRole('group', {name:'終値・移動平均 · USD'});
    const reading = averages.locator('xpath=following-sibling::output[1]');
    assert.match(await reading.textContent(), /JST · 終値 \$/);
    assert.doesNotMatch(await reading.textContent(), /SMA/);
    await averages.press('ArrowLeft');
    assert.match(await reading.textContent(), /JST · 終値 \$/);
    assert.doesNotMatch(await reading.textContent(), /SMA/);
    assert.match(await panel.locator('.analysis-legend').first().textContent(), /SMA 20.*SMA 50.*SMA 200/);
    if (market.holder_cohorts?.BTC?.status === 'historical') {
      await assetSignals.selectOption('CI-S02');
      assert.match(await panel.locator('#asset-CI-S02 .asset-signal-status').innerText(), /過去の公開残高|参考値のみ/);
      await panel.locator('#asset-CI-S02 .asset-signal-status').waitFor();
      await page.locator('#analysis-sections').getByRole('button', {name:'チャート分析'}).click();
      await panel.getByRole('heading', {name:'MACD (12, 26, 9)'}).waitFor();
    }
    assert(await panel.locator('svg path').count() >= 5);
    if (market.price_series_aliases?.GRAM) {
      await page.locator('#signal-asset').selectOption('GRAM');
      await panel.getByRole('link', {name:'名称変更の出典'}).waitFor();
      await panel.getByRole('heading', {name:'MACD (12, 26, 9)'}).waitFor();
      await page.locator('#signal-asset').selectOption('BTC');
    }
    const archivedAsset = Object.keys(market.turnover_archive?.by_asset ?? {}).find(symbol =>
      market.turnover_archive.by_asset[symbol] > 1 && market.history[symbol] &&
      !market.history[symbol].rows.some(row => row.volume != null));
    if (archivedAsset) {
      await page.locator('#signal-asset').selectOption(archivedAsset);
      await assetSignals.selectOption('CI-S01');
      const signal = panel.locator('#asset-CI-S01');
      if (market.signals.coverage['CI-S01'][archivedAsset]) await signal.locator('.signal-evidence-method > summary').last().click();
      const archivedVolume = signal.getByRole('group', {name:'参考24時間出来高の推移 · USD'});
      await archivedVolume.locator('rect').nth(1).waitFor();
      await assetSignals.selectOption('');
      await page.locator('#signal-asset').selectOption('BTC');
    }
    const savedReference = Object.keys(market.reference_archive.by_asset).find(symbol => !market.history[symbol] && !market.chart_history?.[symbol]);
    if (savedReference) {
      await page.locator('#signal-asset').selectOption(savedReference);
      await panel.getByRole('heading', {name:'参考価格の観測履歴'}).waitFor();
      assert.match(await panel.getByRole('group', {name:'参考価格の観測履歴 · USD'}).locator('path').first().getAttribute('d'), /^M[0-9.]+ [0-9.]+/);
      assert.match(await panel.locator('output').filter({hasText:'参考価格'}).innerText(), /\$.*市場/);
      assert.equal(await panel.getByRole('heading', {name:'RSI (14)'}).count(), 0);
      await page.locator('#signal-asset').selectOption('BTC');
    }
    await page.locator('#analysis-sections').getByRole('button', {name:'ファンダメンタルズ'}).click();
    await panel.getByRole('heading', {name:'BTC · ファンダメンタルズ', exact:true}).waitFor();
    assert.equal(await panel.locator('.asset-signal-result').count(), 0);
    assert.equal(await panel.locator('.topic-comparison').count(),0);
    assert.equal(await panel.locator('.quantum-summary').count(),0);
    await panel.getByRole('heading',{name:'何に使う？'}).waitFor();
    assert.match(await panel.locator('.fundamental-purpose').innerText(),/価値の保有と送金/);
    assert.equal(await panel.locator('[data-metric="market-cap"]').count(),1);
    const savedTicker=fundamentalTicker(market,'BTC');
    if(savedTicker){
      assert.notEqual(await panel.locator('[data-metric="market-cap"] dd').innerText(),'—');
      assert.notEqual(await panel.locator('[data-metric="circulating"] dd').innerText(),'—');
    }
    assert.equal(await panel.locator('details[open]').count(),0);
    assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    await assetSignals.selectOption('CI-S03');
    const usageCoverage = market.signals.coverage['CI-S03'];
    const verifyUsage = async (symbol, source) => {
      await page.locator('#signal-asset').selectOption(symbol);
      await assetSignals.selectOption('CI-S03');
      await page.waitForURL(url => url.hash === '#signals/' + symbol + '/fundamentals/CI-S03');
      const usage = panel.locator('#asset-CI-S03');
      await usage.waitFor();
      const method = usage.locator('.signal-evidence-method > summary').last();
      await method.click();
      if (source) {
        const chart = usage.locator('.signal-evidence-data svg.price-plot').first();
        await chart.waitFor();
        assert.doesNotMatch(await chart.innerHTML(), /NaN|Infinity/);
        assert.match(await usage.locator('.asset-signal-status').innerText(), /判定済み・該当なし|条件に該当|過去の判定のみ/);
        assert.match(await usage.innerText(), /判定.*検出/);
        const rendered = await usage.innerText();
        assert(rendered.includes(new Intl.NumberFormat('ja-JP', {maximumSignificantDigits:7}).format(source.values.active_addresses_count)));
        for (const url of source.sources) {
          const entry = market.sources[url];
          if (entry) assert(await usage.getByRole('link', {name:entry.publisher + ' · ' + entry.license, exact:true}).first().isVisible());
        }
      } else {
        assert.match(await usage.locator('.asset-signal-status').innerText(), /データ不足|参考値のみ/);
        assert.equal(await usage.locator('.signal-evidence-data svg').count(), 0);
        assert.match(await usage.innerText(), /必要な入力.*30日分/);
      }
    };
    await verifyUsage('BTC', usageCoverage.BTC);
    const observedUsage = Object.keys(usageCoverage).find(symbol => symbol !== 'BTC' &&
      usageCoverage[symbol].observations?.filter(point => point.values.scope === usageCoverage[symbol].values.scope &&
        Number.isFinite(point.values.active_addresses)).length > 1);
    if (observedUsage) await verifyUsage(observedUsage, usageCoverage[observedUsage]);
    if (market.supplies?.LINK?.recent.length > 1) {
      await page.locator('#signal-asset').selectOption('LINK');
      await assetSignals.selectOption('CI-S05');
      if (market.signals.coverage['CI-S05'].LINK) await panel.locator('#asset-CI-S05 .signal-evidence-method > summary').last().click();
      const supply = panel.getByRole('group', {name:'焼却先を除くEthereum上の供給量 · LINK'});
      await supply.waitFor();
      assert.match(await supply.locator('path').getAttribute('d'), /^M[0-9.]+ [0-9.]+/);
      assert.doesNotMatch(await supply.locator('path').getAttribute('d'), /NaN|Infinity/);
    }
    if (market.chain_activity?.ARB?.daily.length > 1) {
      await page.locator('#signal-asset').selectOption('ARB');
      await assetSignals.selectOption('CI-S03');
      await panel.locator('#asset-CI-S03 .signal-evidence-method > summary').last().click();
      const chain = panel.getByRole('group', {name:'Arbitrum One · 日次の送信アドレス数 · アドレス'});
      await chain.waitFor();
      assert.match(await chain.locator('path').getAttribute('d'), /^M[0-9.]+ [0-9.]+/);
      await panel.locator('#asset-CI-S03').getByRole('link', {name:'Source: growthepie · CC BY 4.0'}).waitFor();
      const forward = market.signals.forward?.by_asset?.ARB?.['CI-S03'];
      if (forward) {
        const usage = panel.locator('#asset-CI-S03');
        await usage.locator('.signal-results-details > summary').click();
        await usage.getByRole('heading', {name:'銘柄別の前向き検証'}).waitFor();
        assert((await usage.innerText()).includes('事前登録 ' + forward.registered));
      }
      await assetSignals.selectOption('');
      const recent = market.chain_activity.ARB.daily.slice(-14);
      if (recent.length === 14 && recent.every((row, i) => Date.parse(row.time) === Date.parse(recent[0].time) + i * 86400000)) {
        const card=panel.locator('[data-metric="weekly-1"]').filter({has:page.getByText('7日間の取引件数 前週比',{exact:true})});
        await card.waitFor();
        const total=recent.slice(7).reduce((sum,row)=>sum+row.transactions,0);
        const prior=recent.slice(0,7).reduce((sum,row)=>sum+row.transactions,0);
        const pct=new Intl.NumberFormat('ja-JP',{style:'percent',maximumFractionDigits:2});
        const expected=prior>0?pct.format(total/prior-1):'—';
        assert.equal(await card.locator('dd').innerText(),expected);
        const detail=panel.locator('details.signal-evidence-method');
        assert.equal(await detail.locator('table:visible').count(),0);
        await detail.locator('summary').click();
        const rows=await detail.locator('tbody tr').evaluateAll(trs=>trs.map(tr=>Array.from(tr.cells,cell=>{
          const clean=cell.cloneNode(true);clean.querySelectorAll('.mobile-field').forEach(x=>x.remove());return clean.textContent.trim();
        })));
        const format=new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:7});
        assert.deepEqual(rows.find(row=>row[0]==='7日間の取引件数'),['7日間の取引件数',format.format(total),format.format(prior),expected]);
        await detail.locator('summary').click();
      }
    }
    await page.locator('#signal-asset').selectOption('XRP');
    await page.locator('#analysis-sections').getByRole('button', {name:'最新ニュース'}).click();
    await panel.getByRole('heading', {name:/2027年の優先事項/}).waitFor();
    const assetHeadlines = panel.locator('.asset-headlines article');
    const symbolsInNews = async () => assetHeadlines.evaluateAll(rows => rows.map(row => row.dataset.newsSymbols.split(' ')));
    assert((await symbolsInNews()).every(symbols => symbols.includes('XRP')));
    const dates = await assetHeadlines.evaluateAll(rows => rows.map(row => Date.parse(row.dataset.published)));
    assert(dates.every((stamp,i) => i === 0 || stamp <= dates[i-1]));
    await page.locator('#signal-asset').selectOption('ETH');
    await panel.getByRole('heading', {name:'ETH · 最新ニュース', exact:true}).waitFor();
    assert((await symbolsInNews()).every(symbols => symbols.includes('ETH')));
    assert.equal(await panel.getByRole('heading', {name:/2027年の優先事項/}).count(), 0);
    await page.locator('#signal-asset').selectOption('XRP');
    await panel.getByRole('heading', {name:/2027年の優先事項/}).waitFor();
    assert.equal(await panel.locator('.asset-signal-result').count(), 0);
    assert.equal(new URL(page.url()).hash, '#signals/XRP/news');
    await page.locator('#analysis-views a[href="#signals/market"]').click();
    const rules = page.locator('#market-signal-choice');
    await rules.waitFor();
    assert.equal(await rules.locator('option[value^="CI-"]').count(), 8);
    assert.equal(await page.locator('#signal-lead .signal-metrics').count(), 0);
    const volumeRank = page.locator('.signal-card').filter({has:page.getByRole('heading', {name:'出来高急増ランキング'})});
    assert.doesNotMatch(await volumeRank.innerText(), /\$[\d,.]+\s*\/\s*\$/);
    if (await volumeRank.getByRole('heading', {name:'参考・30日中央値比'}).count()) {
      const detail = volumeRank.getByText('参考出来高の詳細・出典', {exact:true});
      await detail.click();
      assert(await volumeRank.getByRole('columnheader', {name:'30日中央値（USD）'}).isVisible());
      await detail.click();
    }
    const study = page.locator('#spike-analysis');
    const studyStats = study.locator('details').filter({hasText:'検証の詳細・統計表'});
    assert.equal(await studyStats.locator('table:visible').count(), 0);
    await studyStats.locator('summary').click();
    assert.equal(await studyStats.locator('table:visible').count(),2);
    assert.equal(await study.locator('table').first().locator('tbody tr').count(), 4);
    await study.getByLabel('評価期間').selectOption('24');
    assert.equal(await study.locator('table').first().locator('tbody tr').count(), 4);
    await study.getByLabel('方向').selectOption('down');
    await study.getByLabel('値幅').selectOption('50');
    assert.equal(await study.locator('table').nth(1).locator('tbody tr').count(), 2);
    await study.getByLabel('評価期間').selectOption('2160');
    await study.getByText(/全損・価格のない廃止銘柄は評価不能/).waitFor();
    // The expanded table persists through choice changes.
    assert.equal(await studyStats.locator('table:visible').count(),2);
    await studyStats.locator('summary').click();
    assert.equal(await studyStats.locator('table:visible').count(),0);
    const balanceRank = page.locator('.signal-card').filter({has:page.getByRole('heading', {name:'大口残高の7日間変化'})});
    await balanceRank.getByRole('link', {name:'GRAM', exact:true}).waitFor();
    assert.match(await balanceRank.innerText(), /比較先なし/);
    const valuationRank = page.locator('.signal-card').filter({has:page.getByRole('heading', {name:'利用実績に対する評価額ランキング'})});
    // The dashboard must not present a group older than the existing seven-day
    // freshness cutoff. Independently calculate the exact group membership and
    // order from the same public market input, even when all observations expire.
    const valuationGroups = new Map();
    const cutoff = Date.parse(market.built_at) / 1000 - 7 * 86400;
    for (const [symbol, row] of Object.entries(market.signals.coverage['CI-S04'] ?? {})) {
      const ratio = row.values.multiple / row.values.peer_median;
      if (row.latest < cutoff || !Number.isFinite(ratio)) continue;
      const key = (row.values.scope ?? 'CI-S04') + ':' + (row.observed_end ?? row.latest);
      if (!valuationGroups.has(key)) valuationGroups.set(key, []);
      valuationGroups.get(key).push({symbol, ratio});
    }
    const actualValuation = valuationRank.locator(':scope > ol.signal-rank');
    assert.equal(await actualValuation.count(), valuationGroups.size);
    if (!valuationGroups.size) {
      assert.equal(await valuationRank.locator(':scope > .signal-empty').count(), 1);
      assert.equal(await valuationRank.locator(':scope > ol.signal-rank .signal-number').count(), 0);
    }
    for (const [i, group] of [...valuationGroups.values()].entries()) {
      group.sort((a,b) => a.ratio - b.ratio || a.symbol.localeCompare(b.symbol));
      const list = actualValuation.nth(i);
      assert.deepEqual(await list.locator('.signal-rank-name a').allTextContents(),group.map(row => row.symbol));
      const formatted = await page.evaluate(values => values.map(value => new Intl.NumberFormat(undefined,
        {maximumFractionDigits:2}).format(value) + '×'),group.map(row => row.ratio));
      assert.deepEqual(await list.locator('.signal-number').allTextContents(),formatted);
    }
    const selected = page.locator('.signal-rule-selected');
    await rules.selectOption('CI-S01');
    await selected.getByRole('heading', {name:/GRAM\/USDT/}).waitFor();
    assert(await selected.locator('svg rect').count() >= 21);
    for (const id of ['CI-S02', 'CI-S03', 'CI-S04', 'CI-S05', 'CI-S06', 'CI-S07', 'CI-S08']) {
      await rules.selectOption(id);
      assert(await selected.locator('h3').first().isVisible());
    }
    if (market.large_transfers) {
      await rules.selectOption('CI-S02');
      await selected.getByText('データ・出典の詳細', {exact:true}).click();
      await selected.getByRole('heading', {name:'1億ドル以上のオンチェーン移転'}).waitFor();
      const days = selected.getByRole('button', {name:'30日', exact:true});
      await days.click();
      assert.equal(await days.getAttribute('aria-pressed'), 'true');
      assert((await selected.innerText()).includes(market.large_transfers.windows['30'].from_day));
    }
    await rules.selectOption('CI-S04');
    if (market.token_valuation?.rows?.length) {
      const chosen = market.token_valuation.rows.find(row => market.token_valuation.history?.[row.symbol]?.length > 1);
      assert.equal(await selected.locator('.signal-scatter-key button').count(), market.token_valuation.rows.length);
      if (chosen) {
        await selected.getByRole('button', {name:chosen.symbol, exact:true}).click();
        assert((await selected.locator('output').first().innerText()).includes(chosen.symbol + ' · '));
        await selected.getByRole('heading', {name:chosen.symbol + ' · 同種銘柄との比較推移'}).waitFor();
        await selected.locator('.plot-threshold').waitFor({state:'attached'});
      }
    } else {
      // A complete six-token cohort is required; do not expect a fixed symbol when source observations are absent.
      await selected.getByText('検証できる観測値がまだ揃っていません。', {exact:true}).waitFor();
      assert.equal(await selected.locator('.signal-scatter').count(), 0);
      assert(await selected.locator('.signal-coverage-reasons').isVisible());
    }
    await rules.selectOption('CI-S06');
    const historical24 = market.signals.performance['CI-S06'].find(row => row.hours===24);
    if (historical24?.count) {
      const quick = selected.locator('.market-analysis-at-a-glance');
      assert.deepEqual(await quick.locator('dt').allTextContents(), ['検出24時間後の平均','検証件数']);
      assert.equal(await quick.locator('dd:visible').count(),2);
      assert((await quick.textContent()).includes(new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:7}).format(historical24.count)));
    }
    await selected.locator('.plot-threshold').waitFor({state:'attached'});
    assert(await selected.locator('.plot-detection').count());
    await rules.selectOption('CI-S07');
    assert.match(await selected.innerText(), /データ不足/);
    assert.equal(await selected.locator('table:visible').count(), 0);
    assert.equal(await selected.getByRole('link', {name:'国内取扱は銘柄一覧へ'}).getAttribute('href'), '#directory');
    await page.waitForSelector('#rule-list > article');
    const allRules=page.locator('#rule-list > article');
    assert.equal(await allRules.count(),8);
    assert.equal(await allRules.locator('.rule-criterion:visible').count(),8);
    assert.equal(await allRules.locator('.rule-status:visible').count(),8);
    assert.equal(await allRules.locator('.rule-quick-figures dd:visible').count(),24);
    assert.equal(await allRules.locator('details[open]').count(),0);
    for(const id of Object.keys(market.signals.rules)){
      const row=page.locator('#rule-list > article[data-rule="'+id+'"]');
      const sample=market.signals.performance[id].find(x=>x.hours===24);
      const f=new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:7});
      const percent=new Intl.NumberFormat('ja-JP',{style:'percent',maximumFractionDigits:2});
      assert.equal(await row.locator('[data-metric="count"] dd').innerText(),f.format(sample?.count??0));
      assert.equal(await row.locator('[data-metric="mean"] dd').innerText(),sample?.count?(sample.mean>0?'+':'')+percent.format(sample.mean):'—');
    }
    await page.locator('#analysis-views a').first().click();
    await page.locator('#analysis-sections').getByRole('button', {name:'チャート分析'}).click();
    await page.locator('#signal-asset').selectOption('ZPGPT');
    await panel.getByRole('heading', {name:'ZPGPT · チャート分析'}).waitFor();
    await assetSignals.selectOption('CI-S07');
    const spread = panel.locator('#asset-CI-S07');
    assert.match(await spread.locator('.asset-signal-status').innerText(), /データ不足/);
    assert.equal(await spread.locator('svg').count(), 0);
    const dexRule = page.locator('#rule-list > article[data-rule="CI-S01"] > details');
    if (await dexRule.getAttribute('open') === null) await dexRule.locator(':scope > summary').click();
    await dexRule.getByRole('heading', {name:'GRAM/USDT 日足出来高', exact:true}).waitFor();
    assert(await dexRule.locator('svg rect').count() >= 21);
    await dexRule.getByRole('heading', {name:'2DEXの直接約定 · GRAM/USDT', exact:true}).waitFor();
    const holderRule = page.locator('#rule-list > article[data-rule="CI-S02"] > details');
    await holderRule.locator('summary').click();
    await holderRule.locator('.holder-result').first().waitFor();
    assert(await holderRule.locator('.holder-result').first().evaluate(element =>
      element.clientWidth >= element.scrollWidth));
    const emptyRule = page.locator('#rule-list > article[data-rule="CI-S07"] > details');
    await emptyRule.locator(':scope > summary').click();
    await emptyRule.getByText(/判定条件を満たす入力が揃っていません/).waitFor();
    assert.equal(await emptyRule.locator('table').count(), 0);
    await page.locator('#language').click();
    await panel.getByText('Insufficient data', {exact:true}).waitFor();
    await assetSignals.selectOption('');
    await panel.getByRole('heading', {name:'ZPGPT · Chart analysis'}).waitFor();
    await page.waitForSelector('#rule-list > article');
    assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    assert.equal(new URL(page.url()).hash, '#signals/ZPGPT/chart');
    await page.locator('#navigation a[href="#profiles"]').click();
    assert.equal(await page.locator('#onchain:visible').count(), 0);
    const registry = await page.evaluate(async () => {
      const response = await fetch('/market.json');
      if (!response.ok) throw new Error('Unable to read FSA candidate scope');
      const {operators, supplemental_assets} = (await response.json()).registry;
      return [...new Set([...operators.flatMap(operator => Object.keys(operator.assets)),
        ...Object.keys(supplemental_assets ?? {})])].sort();
    });
    await page.locator('#profiles article.asset-guide').first().waitFor();
    const profiles = await page.locator('#profiles article.asset-guide').evaluateAll(items =>
      items.map(item => item.dataset.symbol).sort());
    assert(registry.length >= 118);
    assert.deepEqual(registry.filter(symbol => !profiles.includes(symbol)), []);
    await page.locator('#navigation a[href="#signals"]').click();
    const listing = page.locator('#rule-list > article[data-rule="CI-S08"] > details');
    if (!(await listing.getAttribute('open') !== null)) await listing.locator('summary').click();
    await listing.getByRole('row').filter({hasText: 'SNPT'}).getByRole('link', {name: 'Official announcement'}).waitFor();
    await listing.getByRole('row').filter({hasText: 'SUI'}).getByRole('link', {name: 'Price-index source'}).waitFor();
    assert((await listing.textContent()).includes('SNPT'));
    const recovery = page.locator('#rule-list > article[data-rule="CI-S06"] > details');
    if (await recovery.getAttribute('open') === null) await recovery.locator('summary').click();
    await recovery.getByRole('heading', {name:'Recovery outcomes by prior BTC trend'}).waitFor();
    await recovery.locator('.recovery-group').filter({hasText: 'BTC flat or down'}).first().waitFor();
    const unlock = page.locator('#rule-list > article[data-rule="CI-S05"] > details');
    if (await unlock.getAttribute('open') === null) await unlock.locator('summary').click();
    await unlock.getByRole('row').filter({hasText: 'ARB'}).getByRole('link', {name: 'Dated primary source'}).waitFor();

    await page.locator('#navigation a[href="#profiles"]').click();
    const portraits = page.locator('#profiles .asset-portrait');
    const expectedArt = production.filter(symbol => registry.includes(symbol)).sort();
    assert.deepEqual(await portraits.evaluateAll(items => items.map(item => item.dataset.character).sort()), expectedArt);
    await page.locator('#profile-asset').selectOption('BTC');
    const figure = page.locator('#profile-list .asset-portrait[data-character="BTC"]');
    await figure.scrollIntoViewIfNeeded();
    const blink = figure.locator('svg.portrait-blink');
    const jump = figure.locator('.portrait-jump-frame');
    await blink.waitFor();
    await jump.waitFor();
    assert.equal(await page.locator('#profile-list [data-portrait-play]').count(), 0);
    await page.waitForFunction(() => getComputedStyle(document.querySelector(
      '#profile-list [data-character="BTC"] .portrait-blink-closed')).visibility === 'visible');
    await page.emulateMedia({reducedMotion:'reduce'});
    await jump.waitFor({state:'detached'});
    assert.equal(await page.locator('.portrait-blink, .portrait-jump-frame').count(), 0);
    assert(await figure.locator('img').isVisible());
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.locator('#profile-asset').selectOption('ZPGPT');
    const other = page.locator('#profile-list [data-character="ZPGPT"]');
    await other.waitFor();
    await other.scrollIntoViewIfNeeded();
    await other.locator('.portrait-jump-frame').waitFor();
    assert.equal(await jump.count(), 0);
    await page.locator('#navigation a[href="#home"]').click();
    await page.waitForSelector('#home', {state: 'visible'});
    assert.equal(await page.locator('.asset-portrait:visible').count(),
      await page.locator('#market-gainers .asset-portrait:visible').count());
    await page.locator('#privacy-page').click();
    await page.waitForURL('**/en/privacy/');
    assert(await page.getByRole('heading', {level:1, name:'Privacy policy'}).isVisible());
    await page.locator('a[lang="ja"]').click();
    await page.waitForURL(url => url.pathname === '/privacy/');
    assert.equal(await page.locator('html').getAttribute('lang'), 'ja');
    await page.goto(new URL('/japan-crypto-listings/', process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
    await verifyOperatorBreadth(page,viewport,'ja');
    await page.evaluate(()=>window.scrollTo(0,0));
    if(viewport.width===390){
      const enListing=await newQaPage(browser,{viewport,isMobile:true,hasTouch:true});const listingErrors=[];enListing.on('pageerror',error=>listingErrors.push(error.message));
      try{await enListing.goto(new URL('/en/japan-crypto-listings/',process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);await enListing.waitForLoadState('networkidle');await verifyOperatorBreadth(enListing,viewport,'en');assert.deepEqual(listingErrors,[]);}finally{await enListing.close();}
    }
    const compare = page.locator('#listing-compare');
    assert(await compare.isVisible());
    const comparisonData = JSON.parse(await compare.getAttribute('data-evidence'));
    const comparisonCount = page.locator('#listing-compare-count');
    const comparisonResults = page.locator('#listing-compare-results > li > details > summary > strong');
    const selectedCompare = ['BTC','ETH','XRP'];
    const expectedNames = mode => matchingOperators(comparisonData,selectedCompare,mode).map(row => row.name);
    assert.deepEqual(await comparisonResults.allTextContents(),expectedNames('book'));
    const planStats=page.locator('#listing-selection-plan-result [data-selection-coverage]');
    async function verifyPlan(selected,mode){
      const expected=selectedCoveragePlan(comparisonData,selected,mode);
      assert.equal(Number(await planStats.getAttribute('data-complete')),expected.complete);
      assert.equal(Number(await planStats.getAttribute('data-pairs')),expected.pair_count);
      assert.equal(Number(await planStats.getAttribute('data-selection-coverage')),expected.symbols.length);
      assert.equal(await page.locator('#listing-selection-plan-result > ul > li').count(),expected.examples.length);
    }
    await verifyPlan(selectedCompare,'book');
    await page.locator('#listing-compare-mode').selectOption('all');
    assert.deepEqual(await comparisonResults.allTextContents(),expectedNames('all'));
    await verifyPlan(selectedCompare,'all');
    await page.locator('#listing-compare-1').selectOption('BTC');
    await page.locator('#listing-compare-2').selectOption('');
    assert.equal(await comparisonResults.count(),0);
    assert((await comparisonCount.textContent()).includes('2'));
    await page.locator('#listing-compare-1').selectOption('ETH');
    await page.locator('#listing-compare-2').selectOption('XRP');
    await page.locator('#listing-compare-mode').selectOption('book');
    assert.deepEqual(await comparisonResults.allTextContents(),expectedNames('book'));

    // Find a genuine two-symbol case in the published registry: no one operator,
    // but different operators document the two assets.
    const supported=[...new Set(comparisonData.flatMap(op=>Object.keys(op.assets).filter(s=>op.assets[s].order_book?.length)))].sort();
    let chosen=null;
    for(let i=0;i<supported.length&&!chosen;i++)for(let j=i+1;j<supported.length&&!chosen;j++){
      const p=selectedCoveragePlan(comparisonData,[supported[i],supported[j]],'book');
      if(!p.complete&&p.pair_count)chosen=p.symbols;
    }
    if(chosen){
      await page.locator('#listing-compare-0').selectOption(chosen[0]);
      await page.locator('#listing-compare-1').selectOption(chosen[1]);
      await page.locator('#listing-compare-2').selectOption('');
      await verifyPlan(chosen,'book');
      const sample=page.locator('#listing-selection-plan-result > ul > li').first();
      await sample.locator('summary').click();
      assert(await sample.locator('a[href^="https://"]').first().isVisible());
      await page.locator('#listing-compare-0').selectOption('BTC');
      await page.locator('#listing-compare-1').selectOption('ETH');
      await page.locator('#listing-compare-2').selectOption('XRP');
    }
    assert(await compare.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
    const lookup = page.locator('#listing-query');
    await lookup.waitFor();
    const projected=page.locator('#planned-access-projection');
    if(await projected.count()){
      assert(await projected.locator('tbody tr').count()>0);
      assert.equal(await projected.locator('thead th').count(),3);
      assert(await projected.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      assert(await page.locator('a[href="#planned-access-projection"]').count());
    }
    const delist=page.locator('#planned-delisting-2027');
    assert.equal(await delist.locator('tbody tr').count(),5);
    assert.equal(await delist.locator('a[href="https://corp.zaif.jp/info/20261225-1"]').count(),4);
    assert.equal(await delist.locator('a[href*="65452597037849"]').count(),1);
    assert(await page.locator('a[href="#planned-delisting-2027"]').count());
    assert(await delist.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    const holiday=page.locator('#year-end-withdrawals-2026');
    assert.equal(await holiday.locator('tbody tr').count(),8);
    assert.equal(await holiday.locator('a[href="https://corp.zaif.jp/info/-new-year-schedule-2026-2027"]').count(),1);
    assert.equal(await holiday.locator('a[href*="support.bittrade.co.jp/hc/ja/articles/64655471932185"]').count(),1);
    assert.equal(await holiday.locator('a[href="https://blog.btcbox.jp/?p=18966"]').count(),1);
    assert.equal(await holiday.locator('a[href="https://bitbank.cc/blog/articles/544215134"]').count(),1);
    assert(await page.locator('a[href="#year-end-withdrawals-2026"]').count());
    assert(await holiday.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    const listingRows = page.locator('#listing-assets tbody tr');
    const listingTotal = await listingRows.count();
    assert(listingTotal > 100);
    await lookup.fill('ＢＴＣ');
    assert(await listingRows.filter({has:page.getByRole('link', {name:'BTC', exact:true})}).isVisible());
    assert((await page.locator('#listing-count').textContent() ?? '').includes('/'));
    await lookup.fill('zzzz-no-such-asset-12345');
    assert.equal(await page.locator('#listing-assets tbody tr:visible').count(), 0);
    await lookup.fill('');
    assert.equal(await page.locator('#listing-assets tbody tr:visible').count(), listingTotal);
    const modeFilter = page.locator('#listing-mode');
    await modeFilter.waitFor();
    const groups = await listingRows.evaluateAll(rows => rows.map(row => row.dataset.listingMode));
    for (const category of ['book','both','book_only','dealer_only','unconfirmed']) {
      await modeFilter.selectOption(category);
      const actual = await page.locator('#listing-assets tbody tr:visible').evaluateAll(rows =>
        rows.map(row => row.dataset.listingMode));
      assert.deepEqual(actual, groups.filter(group => matchesListingMode(category, group)));
    }
    await modeFilter.selectOption('book');
    await lookup.fill('ＢＴＣ');
    assert(await listingRows.filter({has:page.getByRole('link', {name:'BTC', exact:true})}).isVisible());
    await lookup.fill('zzzz-no-such-asset-12345');
    assert.equal(await page.locator('#listing-assets tbody tr:visible').count(), 0);
    await lookup.fill('');
    await modeFilter.selectOption('all');
    assert.equal(await page.locator('#listing-assets tbody tr:visible').count(), listingTotal);
    const venueFilter=page.locator('#listing-operator');
    assert(await venueFilter.isVisible());
    const venueChoices=await venueFilter.locator('option').evaluateAll(rows=>rows.map(r=>r.value).filter(Boolean));
    const venueRows=await listingRows.evaluateAll(rows=>rows.map(row=>({symbol:row.dataset.listingSymbol,global:row.dataset.listingMode,operators:Object.fromEntries([...row.querySelectorAll('details[data-listing-operators] li[data-listing-operator-id]')].map(item=>[item.dataset.listingOperatorId,item.dataset.listingOperatorMode]))})));
    const distinguishing=venueRows.find(r=>['both','book_only'].includes(r.global)&&Object.values(r.operators).includes('dealer_only'));
    assert(distinguishing,'Need a real asset where global book evidence differs from one dealer-only operator');
    const operator=Object.keys(distinguishing.operators).find(k=>distinguishing.operators[k]==='dealer_only');
    assert(venueChoices.includes(operator));await venueFilter.selectOption(operator);
    for(const category of ['all','book','both','book_only','dealer_only','unconfirmed']){
      await modeFilter.selectOption(category);
      const actual=await page.locator('#listing-assets tbody tr:visible').evaluateAll(rows=>rows.map(r=>r.dataset.listingSymbol));
      const expected=venueRows.filter(r=>matchesOperatorListingMode(category,r.operators[operator]||'unconfirmed')).map(r=>r.symbol);
      assert.deepEqual(actual,expected);
    }
    await modeFilter.selectOption('book');await lookup.fill(distinguishing.symbol);
    assert(!await listingRows.filter({has:page.getByRole('link',{name:distinguishing.symbol,exact:true})}).isVisible());
    await modeFilter.selectOption('dealer_only');
    const selectedVenueEvidence=page.locator('#listing-assets tbody tr:visible [data-selected-listing-evidence]').first();assert(await selectedVenueEvidence.locator('a[href^="https://"]').count()>0);
    await lookup.fill('');await venueFilter.selectOption('');await modeFilter.selectOption('all');
    assert.equal(await page.locator('#listing-assets tbody tr:visible').count(),listingTotal);
    assert.equal(await page.locator('[data-selected-listing-evidence]').count(),0);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    for (const language of ['ja','en']) {
      const route = (language === 'en' ? '/en' : '') + '/price-move-research/';
      await page.goto(new URL(route, process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
      const volumeCase=page.locator('#volume-direction-case');
      if(await volumeCase.count()){
        assert.equal(await volumeCase.locator('table').count(),2);
        assert.equal(await volumeCase.locator('table').first().locator('tbody tr').count(),2);
        assert.match(await volumeCase.textContent(),/STON\.fi v2/);
        assert.match(await volumeCase.textContent(),/GRAM\/USDT/);
        assert(await volumeCase.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      }
      const quick=page.locator('#surge-quick-answer');
      assert(await page.title().then(value=>language==='ja'?value.includes('急騰・急落の前兆'):value.includes('Crypto Surge Signals')));
      if(await quick.count()){
        assert(await quick.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        assert(await quick.locator('h2').isVisible());
        assert(await quick.evaluate(section=>!document.querySelector('#research-report-jumps')||Boolean(section.compareDocumentPosition(document.querySelector('#research-report-jumps'))&Node.DOCUMENT_POSITION_FOLLOWING)));
        if(viewport.width===390)assert(await quick.locator('h2').evaluate(h=>h.getBoundingClientRect().top<innerHeight),'Surge answer is not discoverable in the first viewport');
        const study=market.signals.spike_research;
        const cards=await quick.locator('[data-surge-rule]').evaluateAll(rows=>rows.map(row=>({rule:row.dataset.surgeRule,status:row.dataset.surgeStatus,periods:[...row.querySelectorAll('[data-surge-period]')].map(p=>({period:p.dataset.surgePeriod,matched:[Number(p.dataset.matchedHits),Number(p.dataset.matchedCount)],comparison:[Number(p.dataset.comparisonHits),Number(p.dataset.comparisonCount)]}))})));
        assert(cards.length>=1&&cards.length<=3);
        for(const card of cards){
          assert(['insufficient','unverified','reversed','not_replicated','replicated'].includes(card.status));
          const window=study.patterns.find(pattern=>pattern.rules.length===1&&pattern.rules[0]===card.rule)?.horizons.find(row=>row.hours===168);
          assert(window);assert.deepEqual(card.periods.map(p=>p.period),['early','late']);
          for(const period of card.periods){
            for(const key of ['matched','comparison'])assert.deepEqual(period[key],[window[period.period][key].tails['10'].up.hits,window[period.period][key].count]);
          }
        }
        const links=await quick.locator('a[href^="#"]').evaluateAll(rows=>rows.map(a=>a.getAttribute('href')));
        for(const link of links)assert.equal(await page.locator(link).count(),1);
        assert.equal(await quick.locator('a[href="/spike-research.json"]').count(),1);
      }
      const researchJumps=page.locator('#research-report-jumps');
      if(await researchJumps.count()){
        assert(await researchJumps.evaluate(nav=>nav.scrollWidth<=nav.clientWidth+1));
        const fragments=await researchJumps.locator('a[href^="#"]').evaluateAll(links=>links.map(a=>a.getAttribute('href')));
        assert(fragments.length>0);
        for(const fragment of fragments)assert.equal(await page.locator(fragment).count(),1);
        if(fragments.includes('#return-windows')){
          await researchJumps.locator('a[href="#return-windows"]').first().click();
          assert(await page.locator('#return-windows').evaluate(section=>section.getBoundingClientRect().top<innerHeight));
        }
      }
      const description=await page.locator('meta[name="description"]').getAttribute('content');
      assert(description.length<=160);
      const drawdown = page.locator('#drawdown-study');
      if (await drawdown.count()) {
        const coverage = drawdown.locator('#drawdown-coverage');
        const measured = Number(await coverage.getAttribute('data-measured'));
        const eligible = Number(await coverage.getAttribute('data-eligible'));
        assert(measured >= 10 && measured <= eligible);
        assert.equal(await drawdown.locator('#drawdown-table tbody tr').count(),measured);
        assert.equal(await drawdown.locator('#drawdown-table thead th').count(),4);
        const caseBox=drawdown.locator('#drawdown-case');
        const casePick=caseBox.locator('select');
        assert.equal(await casePick.locator('option').count(),measured);
        assert.equal(await caseBox.locator('[data-case-field]').count(),6);
        const alternative=await casePick.locator('option').last().getAttribute('value');
        await casePick.selectOption(alternative);
        const actualFields=await caseBox.locator('[data-case-field]').evaluateAll(nodes=>Object.fromEntries(nodes.map(n=>[n.dataset.caseField,n.textContent])));
        const expectedFields=await casePick.locator('option:checked').evaluate(node=>({...node.dataset}));
        assert.deepEqual(actualFields,expectedFields);
        const selectedRow=drawdown.locator('#drawdown-table tr[data-drawdown-symbol="'+alternative+'"]');
        const metrics=await selectedRow.locator('td').allTextContents();
        assert.equal(actualFields.drawdown,metrics[1]);
        assert.equal(actualFields.recovery,metrics[2]);
        assert(await caseBox.evaluate(e=>e.scrollWidth<=e.clientWidth+1));
        await drawdown.locator('#drawdown-results summary').click();
        await drawdown.locator('#drawdown-filter').waitFor();
        const symbol=await drawdown.locator('#drawdown-table tbody tr').first().getAttribute('data-drawdown-symbol');
        await drawdown.locator('#drawdown-query').fill(symbol);
        assert(await drawdown.locator('#drawdown-table tbody tr[data-drawdown-symbol="'+symbol+'"]').isVisible());
        await drawdown.locator('#drawdown-query').fill('NOT-A-CRYPTO-ASSET-123');
        assert.equal(await drawdown.locator('#drawdown-table tbody tr:visible').count(),0);
        await drawdown.locator('#drawdown-query').fill('');
        assert.equal(await drawdown.locator('#drawdown-table tbody tr:visible').count(),measured);
        assert(await drawdown.evaluate(section=>section.scrollWidth <= section.clientWidth+1));
        await drawdown.locator('#drawdown-results summary').click();
      }
      const btcCorr=page.locator('#btc-altcoin-correlation');
      if(await btcCorr.count()){
        const n=Number(await btcCorr.locator('[data-btc-correlation-count]').getAttribute('data-btc-correlation-count'));
        assert.equal(await btcCorr.locator('tbody tr').count(),n);
        assert.equal(await btcCorr.locator('[data-btc-correlation-symbol="BTC"],[data-btc-correlation-symbol="WBTC"]').count(),0);
        assert.match(await btcCorr.locator('h2').innerText(),language==='ja'?/BTCとの30日・60日相関/:/BTC 30- and 60-day correlations/);
        assert(await researchJumps.locator('a[href="#btc-altcoin-correlation"]').count());
        assert.match(await btcCorr.locator('[data-co-up]').getAttribute('data-co-up'),/^\d+\/\d+$/);
        await btcCorr.locator('summary').click();
        assert(await btcCorr.locator('tbody tr').first().isVisible());
        assert(await btcCorr.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
        await btcCorr.locator('summary').click();
      }
      const comovement = page.locator('#market-comovement');
      if (await comovement.count()) {
        const n=Number(await comovement.locator('[data-comovement-count]').getAttribute('data-comovement-count'));
        assert(n>=10);
        const breadthHistorical=comovement.locator('#shared-down-days');
        const cohort=Number(await breadthHistorical.locator('[data-breadth-cohort]').getAttribute('data-breadth-cohort'));
        assert(cohort>=n);
        assert.equal(await breadthHistorical.locator('tbody tr').count(),30);
        await breadthHistorical.locator('summary').click();
        assert.equal(await breadthHistorical.locator('tbody tr:visible').count(),30);
        for(const row of await breadthHistorical.locator('tbody tr').all()){
          const cells=await row.locator('td').allTextContents();
          assert.equal(cells.slice(0,3).map(Number).reduce((a,b)=>a+b,0),cohort);
        }
        assert(await breadthHistorical.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        await breadthHistorical.locator('summary').click();
        assert.equal(await comovement.locator('#market-comovement-table tbody tr').count(),n);
        await comovement.locator('#market-comovement-results summary').click();
        await comovement.locator('#market-comovement-filter').waitFor();
        const symbol=await comovement.locator('#market-comovement-table tbody tr').first().getAttribute('data-comovement-symbol');
        await comovement.locator('#market-comovement-query').fill(symbol);
        assert(await comovement.locator('#market-comovement-table tbody tr[data-comovement-symbol="'+symbol+'"]').isVisible());
        await comovement.locator('#market-comovement-query').fill('NOT-A-CRYPTO-ASSET-123');
        assert.equal(await comovement.locator('#market-comovement-table tbody tr:visible').count(),0);
        await comovement.locator('#market-comovement-query').fill('');
        assert.equal(await comovement.locator('#market-comovement-table tbody tr:visible').count(),n);
        assert(await comovement.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        await comovement.locator('#market-comovement-results summary').click();
      }
      const activity = page.locator('#activity-price');
      if (await activity.count()) {
        const n=Number(await activity.locator('[data-activity-count]').getAttribute('data-activity-count'));
        assert(n>=10);assert.equal(await activity.locator('tbody tr').count(),n);
        await activity.locator('summary').click();
        await activity.locator('#activity-price-filter').waitFor();
        const symbol=await activity.locator('tbody tr').first().getAttribute('data-activity-symbol');
        await activity.locator('#activity-price-query').fill(symbol);
        assert(await activity.locator('tbody tr[data-activity-symbol="'+symbol+'"]').isVisible());
        await activity.locator('#activity-price-query').fill('NOT-A-CRYPTO-ASSET-123');
        assert.equal(await activity.locator('tbody tr:visible').count(),0);
        await activity.locator('#activity-price-query').fill('');
        assert.equal(await activity.locator('tbody tr:visible').count(),n);
        assert(await activity.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        await activity.locator('summary').click();
      }
      const windows = page.locator('#return-windows');
      if (await windows.count()) {
        const n=Number(await windows.locator('[data-return-window-count]').getAttribute('data-return-window-count'));
        assert(n>=10);
        const btcComparison=windows.locator('#btc-altcoin-return-compare');
        if(await btcComparison.count()){
          assert.equal(await btcComparison.locator('tbody tr').count(),3);
          assert.equal(await btcComparison.locator('thead th').count(),4);
          assert(Number(await btcComparison.locator('[data-non-btc-count]').getAttribute('data-non-btc-count'))>=10);
          assert.equal(await btcComparison.locator('a[href="https://www.coinlore.com/"]').count(),1);
          assert(await btcComparison.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        }
        const compare=windows.locator('#return-asset-compare');
        await compare.locator('#return-compare-controls').waitFor();
        const picks=compare.locator('[data-return-pick]');
        assert.equal(await picks.count(),3);
        assert.equal(await compare.locator('[data-return-selected]').count(),3);
        const initialValues=await picks.evaluateAll(inputs=>inputs.map(input=>input.value));
        assert.equal(new Set(initialValues).size,3);
        assert(await picks.nth(1).locator('option[value="'+initialValues[0]+'"]').isDisabled());
        await picks.nth(2).selectOption('');
        assert.equal(await compare.locator('[data-return-selected]').count(),2);
        const alternative=await picks.nth(1).locator('option:not(:disabled)').evaluateAll(opts=>opts.find(o=>o.value&&o.value!==opts[0].parentElement.value)?.value);
        if(alternative)await picks.nth(1).selectOption(alternative);
        for(const row of await compare.locator('[data-return-selected]').all()){
          const symbol=await row.getAttribute('data-return-selected');
          const original=windows.locator('#return-windows-table tr[data-return-window-symbol="'+symbol+'"]');
          assert.deepEqual(await row.locator('td').allTextContents(),await original.locator('td').allTextContents());
        }
        await picks.nth(1).selectOption(initialValues[1]);
        await picks.nth(2).selectOption(initialValues[2]);
        assert(await compare.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        assert.equal(await windows.locator('#return-windows-table tbody tr').count(),n);
        await windows.locator('summary').click();
        await windows.locator('#return-windows-filter').waitFor();
        const symbol=await windows.locator('#return-windows-table tbody tr').first().getAttribute('data-return-window-symbol');
        await windows.locator('#return-windows-query').fill(symbol);
        assert(await windows.locator('#return-windows-table tbody tr[data-return-window-symbol="'+symbol+'"]').isVisible());
        await windows.locator('#return-windows-query').fill('NOT-A-CRYPTO-ASSET-123');
        assert.equal(await windows.locator('#return-windows-table tbody tr:visible').count(),0);
        await windows.locator('#return-windows-query').fill('');
        assert.equal(await windows.locator('#return-windows-table tbody tr:visible').count(),n);
        assert(await windows.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        await windows.locator('summary').click();
      }
      const closingRecords=page.locator('#close-extremes');
      if(await closingRecords.count()){
        const counts=await closingRecords.locator('[data-extreme-days]').evaluateAll(rows=>rows.map(r=>({total:['high','low','tie','inside'].reduce((n,k)=>n+Number(r.dataset[k]),0),changed:Number(r.dataset.high)+Number(r.dataset.low)})));
        const n=Number(await closingRecords.getAttribute('data-extreme-count'));
        assert.deepEqual(counts.map(r=>r.total),[n,n]);
        assert.equal(await closingRecords.locator('[data-extreme-symbol]').count(),counts.reduce((n,r)=>n+r.changed,0));
        assert(await closingRecords.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      }
      const volatility = page.locator('#volatility');
      if (await volatility.count()) {
        const n=Number(await volatility.locator('[data-volatility-count]').getAttribute('data-volatility-count'));
        assert(n>=10);assert.equal(await volatility.locator('tbody tr').count(),n);
        await volatility.locator('summary').click();
        await volatility.locator('#volatility-filter').waitFor();
        const symbol=await volatility.locator('tbody tr').first().getAttribute('data-volatility-symbol');
        await volatility.locator('#volatility-query').fill(symbol);
        assert(await volatility.locator('tbody tr[data-volatility-symbol="'+symbol+'"]').isVisible());
        await volatility.locator('#volatility-query').fill('NOT-A-CRYPTO-ASSET-123');
        assert.equal(await volatility.locator('tbody tr:visible').count(),0);
        await volatility.locator('#volatility-query').fill('');
        assert.equal(await volatility.locator('tbody tr:visible').count(),n);
        assert(await volatility.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        const riskLink=volatility.locator('a[href$="/#historical-price-risk"]').first();
        assert(await riskLink.count(),'historical observations link to existing asset guidance');
        const riskPage=await newQaPage(browser,{viewport,isMobile:viewport.width<1000,hasTouch:viewport.width<1000});
        try {
          const destination=new URL(await riskLink.getAttribute('href'),page.url());
          await riskPage.goto(destination.href,{waitUntil:'domcontentloaded'});
          const risk=riskPage.locator('#historical-price-risk');
          assert(await risk.isVisible());
          assert.equal(await risk.getAttribute('data-risk-cohort'),String(n));
          assert(await risk.locator('a[href$="/price-move-research/#volatility"]').count());
          assert(await risk.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        } finally {await riskPage.close();}

        await volatility.locator('summary').click();
      }
      const recovery = page.locator('#recovery-holdout-evidence');
      if (await recovery.count()) {
        assert(await recovery.isVisible());
        assert.equal(await recovery.locator('thead th').count(), 3);
        assert.equal(await recovery.locator('tbody tr').count(), 8);
        assert.equal(await recovery.locator('a[href="/spike-research.json"]').count(), 1);
        assert(await researchJumps.locator('a[href="#recovery-holdout-evidence"]').isVisible());
        if(await quick.locator('[data-surge-rule="CI-S06"] a[href="#recovery-holdout-evidence"]').count())assert(await quick.locator('[data-surge-rule="CI-S06"] a[href="#recovery-holdout-evidence"]').isVisible());
        assert(await recovery.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      }
    }
    for (const prefix of ['', '/en']) {
      const directory = prefix + '/assets/';
      await page.goto(new URL(directory, process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
      const compareCore = page.locator('#asset-purpose-compare');
      if (await compareCore.count()) {
        const cards = compareCore.locator('[data-compare-asset]');
        assert.equal(await cards.count(),6);
        const tickers = await cards.evaluateAll(rows=>rows.map(row=>row.dataset.compareAsset));
        assert.deepEqual(tickers,['BTC','ETH','XRP','SOL','ADA','DOGE']);
        const quickCompare = compareCore.locator('#core-quick-table');
        assert.deepEqual(await quickCompare.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.dataset.quickAsset)),tickers);
        await page.evaluate(()=>scrollTo(0,0));
        assert(await quickCompare.evaluate(table=>{
          const b=table.getBoundingClientRect();return b.top>=0 && (innerHeight<700 || b.bottom<=innerHeight) && table.scrollWidth<=table.clientWidth+1;
        }));
        for (const symbol of tickers) {
          assert.equal(await quickCompare.locator('a[href="#compare-'+symbol.toLowerCase()+'"]').count(),1);
        }
        await quickCompare.locator('a[href="#compare-xrp"]').click();
        assert.equal(await page.evaluate(()=>location.hash),'#compare-xrp');
        assert(await compareCore.locator('#compare-xrp').isVisible());
        assert(await page.locator('#all-assets').count());
        for (const symbol of tickers) {
          const card = cards.filter({has:page.locator('a[href="'+prefix+'/assets/'+symbol.toLowerCase()+'/"]')});
          assert.equal(await card.count(),1);
          assert.equal(await card.locator('dl dt').count(),3);
          assert.equal(await card.locator('img').count(),1);
          assert.equal(await card.locator('details summary').count(),1);
        }
        const staking=compareCore.locator('#staking-release-comparison');
        assert.equal(await staking.locator('tbody tr').count(),3);
        assert.equal(await staking.locator('a[href^="https://"]').count(),4);
        assert(await staking.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
        assert(await compareCore.evaluate(section=>section.scrollWidth <= section.clientWidth+1));
      }
      for(const symbol of ['eth','sol','ada']){
        await page.goto(new URL(prefix+'/assets/'+symbol+'/', process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);
        const stakingLink=page.locator('#staking-release-link a');
        assert.equal(await stakingLink.count(),1);
        assert.equal(await stakingLink.getAttribute('href'),prefix+'/assets/#staking-release-comparison');
        await stakingLink.click();
        assert.equal(new URL(page.url()).pathname,prefix+'/assets/');
        assert.equal(new URL(page.url()).hash,'#staking-release-comparison');
        assert.equal(await page.locator('#staking-release-comparison').count(),1);
      }
      const guideSearch=page.locator('#asset-directory-query');
      await guideSearch.waitFor();
      const guideRows=page.locator('#asset-directory-list li[data-directory-symbol]');
      const guideTotal=await guideRows.count();
      assert(guideTotal>100);
      // Same normalizer used by the market search; names work cross-language.
      for(const [query,expected] of [['ＢＴＣ',['BTC']],['りっぷる',['XRP']],['ビットコインキャッシュ',['BCC','BCH']],['NOT-A-CRYPTO-ASSET-123',[]]]){
        await guideSearch.fill(query);
        const shown=await page.locator('#asset-directory-list li[data-directory-symbol]:visible').evaluateAll(rows=>rows.map(r=>r.dataset.directorySymbol).sort());
        assert.deepEqual(shown,expected);
      }
      await page.locator('#asset-directory-clear').click();
      assert.equal(await guideSearch.inputValue(),'');
      assert.equal(await page.locator('#asset-directory-list li[data-directory-symbol]:visible').count(),guideTotal);
      assert.equal(await guideRows.count(),guideTotal);
      assert(await page.locator('#all-assets').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      const archive = await page.evaluate(async () => {
        const response = await fetch('/reference-observations.json');
        if (!response.ok) throw Error('Reference archive missing');
        return response.json();
      });
      if (archive.observations.length) {
        const section = page.locator('#reference-archive-coverage');
        assert(await section.isVisible());
        const counts = {};
        for (const row of archive.observations) {
          for (const symbol of Object.keys(row.prices)) counts[symbol] = (counts[symbol] ?? 0) + 1;
        }
        const items = await page.locator('.market-directory li').evaluateAll(rows => rows.map(row => ({
          symbol: row.querySelector('a').getAttribute('href').split('/').at(-2).toUpperCase(),
          slots: row.querySelector('[data-reference-slots]')?.dataset.referenceSlots
        })));
        assert(items.length > 100);
        for (const item of items) assert.equal(item.slots, String(counts[item.symbol] ?? 0));
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        // Verify a covered asset and an asset not retained by this archive.
        for (const item of [items.find(item => Number(item.slots) > 0), items.find(item => item.slots === '0')].filter(Boolean)) {
          await page.goto(new URL(directory + item.symbol.toLowerCase() + '/', process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
          const history = page.locator('#reference-history-coverage');
          assert(await history.isVisible());
          assert.equal(await history.locator('a[href="' + directory + '#reference-archive-coverage"]').count(), 1);
          assert.equal(await history.locator('a[href="/reference-observations.json"]').count(), 1);
          assert.equal(await history.locator('a[href$="/chart"]').count(), Number(item.slots) > 0 ? 1 : 0);
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        }
      }
    }
    if(viewport.width===390){
      const missingAsset=Object.entries(market.quote_audit?.by_asset??{}).find(([symbol,row])=>row.price==='unavailable'&&/^[A-Z0-9][A-Z0-9.-]*$/.test(symbol));
      if(missingAsset){
        const [symbol,receipt]=missingAsset;
        const dataPage=await newQaPage(browser,{viewport,isMobile:true,hasTouch:true});
        try{
          for(const prefix of ['/assets/','/en/assets/']){
            await dataPage.goto(new URL(prefix+symbol.toLowerCase()+'/',process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);
            const box=dataPage.locator('#asset-data-status');
            assert(await box.isVisible());
            assert.equal(await box.getAttribute('data-spectrum-price'),receipt.price);
            assert.equal(await box.locator('[data-source-field="live"]').getAttribute('data-source-state'),receipt.live);
            assert(await box.evaluate(e=>e.scrollWidth<=e.clientWidth+1));
            assert.match(await box.textContent(),prefix.startsWith('/en/')?/do not mean a zero price/:/価格0・取引停止/);
          }
        }finally{await dataPage.close();}
      }
    }
    await page.goto(new URL('/assets/btc/', process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
    await page.getByRole('heading', {name:/^ビットコイン \(BTC\)/}).waitFor();
    assert.equal(await page.locator('a[href^="/?lang=ja"],a[href^="/en/?lang=en"]').count(),0);
    const quickAccess=page.locator('#asset-access-quick');
    if(await quickAccess.count()){
      const btcNotices=market.registry.venue_notices.filter(n=>n.symbol==='BTC'&&n.state==='spot_modes_listed'&&n.source_url&&n.retail_account_source_url&&n.modes.some(m=>['order_book','dealer','brokered_dealer'].includes(m)));
      const uniqueOperators=new Set(btcNotices.map(n=>n.operator_id));
      assert.equal(Number(await quickAccess.getAttribute('data-confirmed')),uniqueOperators.size);
      assert(await quickAccess.isVisible());
      assert(await quickAccess.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      if(uniqueOperators.size){
        await quickAccess.locator('summary').click();
        assert.equal(await quickAccess.locator('[data-operator-id]:visible').count(),uniqueOperators.size);
        await quickAccess.locator('summary').click();
      }
    }
    const priceRef=page.locator('#asset-price-reference');
    const hasPriceRef=await priceRef.count();
    if(hasPriceRef){
      assert(await priceRef.isVisible());
      assert.equal(await priceRef.locator('tbody tr').count(),3);
      assert.equal(await priceRef.locator('time').count(),3);
      assert(await priceRef.locator('a[href$="#signals/BTC/chart"]').count());
      assert(await priceRef.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      assert.match(await page.title(),/参考円価格/);
      const converter=priceRef.locator('#asset-reference-converter');
      await converter.waitFor({state:'visible'});
      const rate=Number(await converter.getAttribute('data-rate'));
      const amount=converter.locator('#asset-convert-amount'),direction=converter.locator('#asset-convert-direction'),result=converter.locator('#asset-convert-result');
      const qty=new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:6}).format(10000/rate);
      assert.equal(await result.textContent(),'≈ '+qty+' BTC');
      await amount.fill('２，０００');
      assert.equal(await result.textContent(),'≈ '+new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:6}).format(2000/rate)+' BTC');
      await direction.selectOption('asset');await amount.fill('0.001');
      assert.equal(await result.textContent(),'≈ ¥'+new Intl.NumberFormat('ja-JP',{maximumSignificantDigits:6}).format(rate*.001));
      await amount.fill('invalid');assert.match(await result.textContent(),/数値を入力/);
      assert.equal(await priceRef.locator('[data-yen-example]').count(),3);
      assert(await converter.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    const btcDaily=page.locator('#btc-independent-daily');
    if(await btcDaily.count()){
      assert(await btcDaily.isVisible());
      assert.equal(await btcDaily.locator('dl dt').count(),6);
      assert.equal(await btcDaily.locator('a[href="https://www.coinlore.com/"]').count(),1);
      assert.equal(await btcDaily.locator('a[href="/price-move-research/#return-windows"]').count(),1);
      assert(await btcDaily.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }

    await page.locator('#cite > summary').click();
    await page.locator('#cite a[href="/market-brief.json"]').waitFor();
    await page.locator('a[lang="en"]').click();
    await page.waitForURL('**/en/assets/btc/');
    const quickAccessEnglish=page.locator('#asset-access-quick');
    if(await quickAccessEnglish.count()){
      assert.match(await quickAccessEnglish.textContent(),/Unverified does not mean unavailable/);
      assert(await quickAccessEnglish.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    const englishPriceRef=page.locator('#asset-price-reference');
    assert.equal(await englishPriceRef.count(),hasPriceRef);
    if(await englishPriceRef.count()){
      assert.equal(await englishPriceRef.locator('tbody tr').count(),3);
      assert(await englishPriceRef.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      assert.match(await page.title(),/Indicative JPY Price/);
      const converter=englishPriceRef.locator('#asset-reference-converter');
      await converter.waitFor({state:'visible'});
      const rate=Number(await converter.getAttribute('data-rate'));
      assert.equal(await converter.locator('#asset-convert-result').textContent(),'≈ '+new Intl.NumberFormat('en-US',{maximumSignificantDigits:6}).format(10000/rate)+' BTC');
      await converter.locator('#asset-convert-amount').fill('-1');
      assert.match(await converter.locator('#asset-convert-result').textContent(),/Enter a number/);
      assert(await converter.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    const btcDailyEnglish=page.locator('#btc-independent-daily');
    if(await btcDailyEnglish.count()){
      assert.equal(await btcDailyEnglish.locator('dl dt').count(),6);
      assert(await btcDailyEnglish.locator('a[href="/en/price-move-research/#volatility"]').count());
      assert(await btcDailyEnglish.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }

    await page.getByText(/A 2008 paper/).waitFor();
    assert.equal(await page.locator('link[rel="canonical"]').getAttribute('href'),
      'https://crypto-intelligence.pages.dev/en/assets/btc/');
    if (viewport.width === 390) {
      const site = process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/';
      await page.goto(new URL('/en/quantum-readiness/#quantum-evidence', site).href);
      await page.locator('#quantum-evidence a[href="https://ethereum.org/roadmap/security/quantum-resistance/"]').waitFor();
      const dedicated = page.locator('.quantum-summary');
      assert.equal(await dedicated.locator('th[scope="col"]').count(), 3);
      assert(await dedicated.evaluate(box => box.scrollWidth <= box.clientWidth + 1));
      const symbols = ['LTC', 'LSK', 'XLM'];
      const feed = 'https://api.alternative.me/v2/ticker/?limit=0';
      const observed = Math.floor(Date.now() / 1000) - 60;
      const time = new Date(observed * 1000).toISOString();
      const slugs = {LTC:'litecoin', LSK:'lisk', XLM:'stellar'};
      const quoteRows = Object.fromEntries(symbols.map((symbol, i) => [symbol,
        {source_url:feed, change_24h:(3 - i) / 100, time, retrieved_at:time, name:symbol}]));
      const expired = new Date((observed - 7200) * 1000).toISOString();
      const staleRows = Object.fromEntries(symbols.map(symbol => [symbol,
        {...quoteRows[symbol], time:expired, retrieved_at:expired}]));
      const direct = Object.fromEntries(symbols.map((symbol, i) => [i + 1, {
        id:i + 1, symbol, website_slug:slugs[symbol], last_updated:observed,
        quotes:{USD:{price:1, percent_change_24h:3 - i, percentage_change_24h:3 - i}}, name:symbol,
      }]));
      let state = 'schedule';
      const savedFixture={version:1,state:'saved_observation',checked_at:expired,index:{version:1,checked_at:expired,sources:{},edition:[],
        last_scheduled:{trigger:'schedule',run_id:'1431',checked_at:expired,retrieved:['FSA']}}};
      await page.route('**/market.json', route => route.fulfill({json:{...market,saved_news_receipt:savedFixture,
        ticker_slugs:slugs, refresh:{...market.refresh, trigger:state},
        latest_tickers:state === 'schedule' || state === 'workflow_dispatch' ? quoteRows : staleRows,
      }}));
      const newsIndex = 'https://raw.githubusercontent.com/Mike05102/crypto-intelligence/refs/heads/news-index/official-news.json';
      const postsIndex = newsIndex.replace('official-news.json', 'market-posts.json');
      await page.route('**/news/?format=index', route => route.fulfill({status:503,json:{}}));
      let obsoleteSavedRequests=0;
      await page.route('**/news-index-saved.json',route=>{obsoleteSavedRequests++;return route.abort();});
      // WebKit can consume an early preload before request routing sees the fetch.
      await page.addInitScript(({address, payload}) => {
        const fixture = new URL(location.href).searchParams.get('ci_gainer_fixture');
        if (!fixture) return;
        const actualFetch = window.fetch.bind(window);
        window.fetch = (input, options) => String(input) === address
          ? Promise.resolve(fixture === 'opening'
            ? new Response(JSON.stringify(payload), {headers:{'content-type':'application/json'}})
            : new Response(null, {status:503}))
          : actualFetch(input, options);
      }, {address:postsIndex, payload:{version:1, generated_at:time, items:symbols.map(symbol => ({
          symbol, name:{ja:symbol,en:symbol}, source:feed, observed_at:time, retrieved_at:time,
          expires_at:new Date((observed + 3600) * 1000).toISOString(), change_24h:quoteRows[symbol].change_24h,
      }))}});
      await page.route('https://api.alternative.me/**', route => state === 'direct' ? route.fulfill({
        headers:{'access-control-allow-origin':'*'}, json:{metadata:{error:null}, data:direct},
      }) : route.abort());
      const base = process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/';
      for (const [fixture, path] of [['opening','/'], ['schedule','/'], ['workflow_dispatch','/en/'], ['direct','/'], ['missing','/']]) {
        state = fixture;
        const view = new URL(path, base);
        if (path === '/') view.searchParams.set('lang', 'ja');
        view.searchParams.set('ci_gainer_fixture', fixture);
        await page.goto(view.href);
        await page.getByRole('heading', {name:path === '/' ? '24時間上昇率 TOP3' : 'Top 3 24-hour gainers'}).waitFor();
        const cards = page.locator('#gainers-list > a[data-asset]');
        if (state === 'missing') {
          await page.waitForFunction(()=>/保存観測|直近1時間に表示できる/.test(document.querySelector('#gainers-note').textContent));
          await assertSavedGainers(page,market);
          if(await cards.count()) assert.match(await page.locator('#gainers-note').textContent(),/保存観測/);
        } else {
          await page.waitForFunction(expected=>JSON.stringify([...document.querySelectorAll('#gainers-list > a[data-asset]')].map(item=>item.dataset.asset))===JSON.stringify(expected),symbols);
          assert.deepEqual(await cards.evaluateAll(items => items.map(item => item.dataset.asset)), symbols);
          await page.waitForFunction(() => [...document.querySelectorAll('#gainers-list img')]
            .filter(image => image.closest('.asset-portrait')).every(image => image.complete && image.naturalWidth > 0));
          assert.equal(await page.locator('#gainers-list .asset-portrait').count(), 3);
          await page.locator('#gainers-list .portrait-blink').first().waitFor({state:'attached'});
          assert.match(await cards.first().getAttribute('href'), /#signals\/LTC\/chart$/);
          assert.match(await cards.first().innerText(), /\+3%/);
        }
        if (state !== 'missing') assert.equal(await page.locator('#gainers-list > *').count(), 3);
        assert(await page.locator('#gainers-list').evaluate(list => getComputedStyle(list).gridTemplateColumns.split(' ').length === 3));
      }
      await page.goto(new URL('/#about/monitoring',base).href);
      await page.locator('a[href="https://github.com/Mike05102/crypto-intelligence/actions/runs/1431"]').waitFor();
      assert.equal(obsoleteSavedRequests,0);
      await page.unroute('**/market.json');
      await page.goto(new URL('/#news',base).href);
      await page.waitForFunction(()=>/配信元情報を取得できません|最新確認に失敗|更新が遅れています/.test(document.querySelector('#news-status')?.textContent??''));
      assert(await page.locator('#news-status').isVisible());
      await page.unroute('**/news/?format=index');
      assert.equal(obsoleteSavedRequests,0);
      await page.unroute('**/news-index-saved.json');
      await page.unroute('https://api.alternative.me/**');
      const fixtureIndex = (checked_at, run_id) => ({version:1, checked_at, sources:{},
        last_scheduled:{trigger:'schedule', run_id, checked_at, retrieved:['FSA']}});
      await page.route('**/news/?format=index', route => route.fulfill({headers:{'X-CI-News-Checked':time},
        json:fixtureIndex(time, '1433')}));
      await page.goto(new URL('/en/#about/monitoring', base).href);
      await page.locator('#monitoring[open]').waitFor();
      await page.locator('a[href="https://github.com/Mike05102/crypto-intelligence/actions/runs/1433"]').waitFor();
      assert.equal(await page.locator('a[href="https://github.com/Mike05102/crypto-intelligence/actions/runs/1432"]').count(), 0);
      await page.unroute('**/news/?format=index');
      await page.goto('about:blank');
      let releaseMarket;
      const pendingMarket = new Promise(resolve => { releaseMarket = resolve; });
      await page.route('**/market.json', async route => {
        await pendingMarket;
        await route.continue();
      });
      try {
        await page.goto(new URL('/en/#signals/XRP/news', base).href, {waitUntil:'domcontentloaded'});
        await page.locator('#analysis-views a[href="#signals/market"]').click();
        assert.equal(await page.locator('#market-signal-choice').count(), 0);
        assert.equal(await page.locator('#rule-list > article').count(), 0);
      } finally { releaseMarket(); }
      await page.locator('#market-signal-choice').waitFor();
      await page.locator('#rule-list > article').first().waitFor();
    }
    // This is initial-HTML evidence, so check the English page with scripting
    // disabled in an isolated context. Avoid abandoning the dynamic news
    // requests mid-navigation; the existing interactive English routes above
    // still exercise and audit the application with scripting enabled.
    const englishHome = await newQaPage(browser,{viewport, javaScriptEnabled:false,
      isMobile: viewport.width < 1000, hasTouch: viewport.width < 1000});
    try {
      const homeURL = new URL('/en/', process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/');
      const result = await englishHome.request.get(new URL('/market.json', homeURL).href);
      assert(result.ok());
      const englishMarket = await result.json();
      await englishHome.goto(homeURL.href);
      await verifyFirstScreenPulse(englishHome,viewport);
      // Static HTML must retain the compact home, and the explicit fragment
      // must expose the detailed readings even if JavaScript is disabled.
      await openMarketDetail(englishHome);
      assert(await englishHome.locator('#home:has(#home-details:target)').isVisible());
      await verifyMarketCapExample(englishHome, englishMarket, 'en');
      const englishFeeds=englishHome.locator('#price-feed-comparison');
      if(await englishFeeds.count()){
        assert.equal(await englishFeeds.locator('tbody tr').count(),Number(await englishFeeds.getAttribute('data-feed-count')));
        assert.match(await englishFeeds.textContent(),/not a current price/);
        assert(await englishFeeds.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      }

      const saved=englishHome.locator('#saved-market-prices');
      if(await saved.count()){
        assert(await saved.isVisible());
        assert.equal(await saved.locator('table').count(),1);
        assert.equal(await saved.locator('thead th').count(),4);
        assert.equal(await saved.locator('tbody tr').count(),Number(await saved.getAttribute('data-saved-count')));
        assert.match(await saved.textContent(),/not current quotes/);
      }
    } finally { await englishHome.close(); }
    if(viewport.width===390){
      const noMarket=await newQaPage(browser,{viewport,isMobile:true,hasTouch:true});
      try{
        const homeUrl=new URL(process.env.CI_TEST_URL??'http://127.0.0.1:3000/');
        await noMarket.route(url=>url.pathname==='/market.json'||url.origin!==homeUrl.origin,route=>route.abort());
        await noMarket.goto(homeUrl.href);
        const fallback=noMarket.locator('#saved-market-prices');
        if(await fallback.count()){
          assert(await fallback.isVisible());
          await noMarket.locator('#load.load-error').waitFor();
          assert(await fallback.isVisible());
          assert.equal(await fallback.locator('table').count(),1);
          assert.equal(await fallback.locator('thead th').count(),4);
          assert(await fallback.locator('.saved-observation-label time').isVisible());
          assert.equal(await noMarket.locator('#market-table table[data-order]').count(),0);
          assert(await fallback.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
          assert.equal(await fallback.locator('tbody tr').count(),Number(await fallback.getAttribute('data-saved-count')));
          await assertSavedGainers(noMarket,market);
          if (expectedSavedGainers(market).length) assert(await noMarket.locator('#gainers-list img').first().isVisible());
        }
      }finally{await noMarket.close();}
    }

    for (const language of ['ja','en']) {
      await page.goto(new URL((language==='en'?'/en':'')+'/assets/xrp/',process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);
      const escrowCase=page.locator('#protocol-case-study');
      assert.equal(await escrowCase.count(),1);
      assert.match(await escrowCase.textContent(),/80%/);
      assert.equal(await escrowCase.locator('a[href*="q1-2022-xrp-markets-report"]').count(),1);
      assert(await escrowCase.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await page.goto(new URL((language==='en'?'/en':'')+'/assets/bat/',process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);
      const batCase=page.locator('#protocol-case-study');
      assert.equal(await batCase.count(),1);
      assert.match(await batCase.textContent(),language==='ja'?/個人がBATを貯められません/:/cannot accumulate BAT personally/);
      assert.equal(await batCase.locator('a[href*="42904749586445"]').count(),1);
      assert(await batCase.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await page.goto(new URL((language==='en'?'/en':'')+'/assets/link/',process.env.CI_TEST_URL??'http://127.0.0.1:3000/').href);
      const oracleCase=page.locator('#protocol-case-study');
      assert.equal(await oracleCase.count(),1);
      assert.match(await oracleCase.textContent(),/updatedAt/);
      assert.match(await oracleCase.textContent(),language==='ja'?/架空/:/hypothetical/);
      assert.equal(await oracleCase.locator('a[href="https://data.chain.link/"]').count(),1);
      assert(await oracleCase.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      const volumeGuide = new URL((language === 'en' ? '/en' : '') + '/guides/crypto-volume-spike/',
        process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/');
      await page.goto(volumeGuide.href);
      const turnoverRanking=page.locator('#turnover-ratio-ranking');
      if(await turnoverRanking.count()){
        const total=Number(await turnoverRanking.getAttribute('data-turnover-count'));
        const rows=turnoverRanking.locator('tbody tr[data-turnover-symbol]');
        const rankCount=Math.min(total,5);
        assert(Number.isInteger(total)&&total>0);
        assert.equal(await rows.count(),rankCount);
        assert.equal(await turnoverRanking.locator('thead th').count(),4);
        assert.equal(await turnoverRanking.locator('tbody a[href*="#turnover"]').count(),rankCount);
        assert.equal(await turnoverRanking.locator('a[href="/market.json"]').count(),1);
        assert.equal(await turnoverRanking.locator('a[href="/crypto-turnover-ranking.csv"][download]').count(),1);
        assert(await turnoverRanking.locator('time').isVisible());
        const breadth=turnoverRanking.locator('#turnover-direction-breadth');
        assert.equal(await breadth.count(),1);
        assert(await breadth.isVisible());
        const value=async name=>Number(await breadth.getAttribute('data-'+name));
        const paired=await value('paired'), hi=await value('high-count'), lo=await value('other-count');
        assert(Number.isInteger(paired)&&paired>=0&&paired<=total&&hi+lo===paired);
        assert((await value('high-up'))+(await value('high-down'))<=hi);
        assert((await value('other-up'))+(await value('other-down'))<=lo);

        const ratios=await rows.evaluateAll(rs=>rs.map(r=>Number(r.querySelectorAll('td')[1].textContent.replace('×',''))));
        assert(ratios.every((x,i)=>Number.isFinite(x)&&(!i||x<=ratios[i-1])));
        assert(await turnoverRanking.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
        const remaining=page.locator('#turnover-remaining');
        if(total>5){
          assert.equal(await remaining.count(),1);
          assert(!(await remaining.locator('table').isVisible()));
          await remaining.locator('summary').click();
          assert(await remaining.locator('table').isVisible());
          const otherRows=remaining.locator('tbody tr[data-turnover-all-symbol]');
          assert.equal(await otherRows.count(),total-5);
          const tail=await otherRows.evaluateAll(rs=>rs.map(r=>Number(r.querySelectorAll('td')[1].textContent.replace('×',''))));
          assert(tail.every((x,i)=>Number.isFinite(x)&&x<=(i?tail[i-1]:ratios.at(-1))));
          assert.equal(await remaining.locator('tbody a[href*="#turnover"]').count(),total-5);
          assert(await remaining.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
          await remaining.locator('summary').click();
        }else assert.equal(await remaining.count(),0);
        const assetURL=await rows.first().locator('a').getAttribute('href');
        await page.goto(new URL(assetURL,volumeGuide.href).href);
        const assetTurnover=page.locator('#turnover');
        if(!(await assetTurnover.evaluate(el=>el.open)))await assetTurnover.locator('summary').click();
        const position=assetTurnover.locator('#turnover-relative-position');
        assert.equal(await position.getAttribute('data-rank'),'1');
        assert.equal(await position.getAttribute('data-count'),String(total));
        assert(await position.isVisible());
        assert.equal(await position.locator('a[href*="#turnover-ratio-ranking"]').count(),1);
        await page.goto(volumeGuide.href);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      }
      const guide = new URL((language === 'en' ? '/en' : '') + '/guides/japan-crypto-spot-check/#round-trip-cost',
        process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/');
      await page.goto(guide.href);
      const historical=page.locator('#historical-spread-evidence');
      assert.equal(await historical.count(),1);
      assert.match(await historical.textContent(),/0\.54[–〜]12\.85%/);
      assert.match(await historical.textContent(),/1\.05[–〜]20\.00%/);
      assert.equal(await historical.locator('a[href$="tokei_20260930.pdf#page=35"]').count(),1);
      assert(await historical.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const fees = page.locator('#official-spot-fees');
      assert.equal(await fees.locator('tbody tr').count(), 6);
      assert.equal(await fees.locator('thead th').count(), 4);
      assert.equal(await fees.locator('a').count(), 5);
      assert.equal(await fees.locator('#gmo-sol-fee-change a[href$="/16895/"]').count(), 1);
      assert.match(await fees.locator('#gmo-sol-fee-change').textContent(), /2027.*1月23日|January 23, 2027/);
      assert.equal(await page.locator('#gmo-passkey-change a[href$="/16886/"]').count(), 1);
      assert.equal(await page.locator('#gmo-passkey-change a[href$="/security/passkey/"]').count(), 1);
      assert.match(await fees.textContent(), /10–150/);
      assert(await fees.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
      const quantities=page.locator('#minimum-spot-order');
      assert.equal(await quantities.locator('tbody tr').count(),3);
      assert.equal(await quantities.locator('thead th').count(),4);
      assert.match(await quantities.textContent(),/0\.00000001 BTC/);
      assert.match(await quantities.textContent(),/0\.0001 ETH/);
      assert(await quantities.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const minimumValues=page.locator('#observed-minimum-order-values');
      if(await minimumValues.count()){
        assert.equal(await minimumValues.locator('tbody tr').count(),3);
        assert.equal(await minimumValues.locator('thead th').count(),4);
        assert.match(await minimumValues.textContent(),/ECB/);
        assert.match(await minimumValues.textContent(),/CoinSpectrum/);
        assert(await minimumValues.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      }
      const yenFees=page.locator('#jpy-bank-withdrawal-fees');
      assert.equal(await yenFees.locator('tbody tr').count(),5);
      assert.equal(await yenFees.locator('thead th').count(),3);
      assert.match(await yenFees.textContent(),/407.*4\.07%/s);
      assert.match(await yenFees.textContent(),/770.*0\.77%/s);
      assert.equal(await yenFees.locator('a[href*="year-end-withdrawals-2026"]').count(),1);
      assert(await yenFees.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const transfers=page.locator('#crypto-transfer-fees');
      const transferTables=transfers.locator('table');
      assert.equal(await transferTables.count(),3);
      assert.equal(await transferTables.nth(0).locator('tbody tr').count(),3);
      assert.equal(await transferTables.nth(0).locator('thead th').count(),4);
      assert.equal(await transferTables.nth(1).locator('tbody tr').count(),3);
      assert.equal(await transferTables.nth(1).locator('thead th').count(),3);
      assert.equal(await transferTables.nth(2).locator('tbody tr').count(),3);
      assert.equal(await transferTables.nth(2).locator('thead th').count(),4);
      for (const value of ['0.1 SOL','0.002 SOL','0.000000001 SOL','0.01 DOT','0.1 DOT','1 LINK']) assert((await transferTables.nth(2).textContent()).includes(value));
      assert.equal(await transfers.locator('a[href^="https://"]').count(),5);
      assert.equal(await transfers.locator('a[href*="info-2026111901"]').count(),1);
      assert.equal(await transfers.locator('a[href="#network-fee-observations"]').count(),1);
      const additionalFees=await transferTables.nth(1).textContent();
      for (const value of ['0.02 BCH','0.1 LTC','0.0002 BCH','0.001 BCH','0.001 LTC','0.00000547 BCH','0.0000547 LTC']) {
        assert(additionalFees.includes(value),value);
      }
      assert.match(await transfers.textContent(),/20%.*100%/s);
      assert.match(await transfers.textContent(),/0\.00000547 BTC/);
      assert.match(await transfers.textContent(),/0\.0004 BTC/);
      assert.match(await transfers.textContent(),/0\.016 BTC/);
      assert.match(await transfers.textContent(),/40%/);
      assert(await transfers.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const transferCalc=page.locator('#transfer-cost-calculator');
      const quickFees=page.locator('#fee-quick-links');
      assert.deepEqual(await quickFees.locator('a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),[
        '#transfer-cost-calculator','#crypto-transfer-fees','#jpy-price-sources','#official-spot-fees','#annual-trade-records',
      ]);
      await quickFees.locator('a[href="#annual-trade-records"]').click();
      assert.equal(new URL(page.url()).hash,'#annual-trade-records');
      const annualPath=(language==='en'?'/en':'')+'/guides/crypto-annual-trade-records/';
      const stableFees=page.locator('#stablecoin-transfers');
      assert.match(await stableFees.textContent(),/0\.000000000000000001 JPYSC/);
      assert.equal(await stableFees.locator('a[href$="manual-ex_electric-payment-instrument.pdf#page=12"]').count(),1);
      assert(await stableFees.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const oldRecords=page.locator('#annual-trade-records');
      assert.equal(await oldRecords.locator('table').count(),0);
      await oldRecords.locator('a[href="'+annualPath+'"]').click();
      assert.equal(new URL(page.url()).pathname,annualPath);
      assert.equal(new URL(await page.locator('link[rel="canonical"]').getAttribute('href')).pathname,annualPath);
      const annualRecords=page.locator('#annual-trade-records');
      assert.equal(await annualRecords.locator('tbody tr').count(),14);
      assert.equal(await annualRecords.locator('a[href^="https://"]').count(),23);
      assert(await annualRecords.locator('tbody tr').evaluateAll(rows=>rows.every(row=>row.querySelector('a[href^="https://"]'))));
      assert.match(await annualRecords.textContent(),language==='ja'?/楽天ウォレット/:/Rakuten Wallet/);
      assert.match(await annualRecords.textContent(),/Zaif/);
      assert.match(await annualRecords.textContent(),/OKJ/);
      assert.match(await annualRecords.textContent(),/LINE BITMAX/);
      assert.match(await annualRecords.textContent(),/BitTrade/);
      assert.match(await annualRecords.textContent(),/BTCBOX/);
      const binanceRecords=annualRecords.locator('tbody tr').filter({hasText:'Binance Japan'});
      assert.equal(await binanceRecords.count(),1);
      assert.match(await binanceRecords.textContent(),language==='ja'?/7日間/:/seven days/);
      assert.equal(await binanceRecords.locator('a[href*="990afa0a0a9341f78e7a9298a9575163"]').count(),1);
      const mercariRecords=annualRecords.locator('tbody tr').filter({hasText:language==='ja'?'メルコイン':'Mercoin'});
      assert.equal(await mercariRecords.count(),1);
      assert.match(await mercariRecords.textContent(),language==='ja'?/取引なし月/:/months without trades/);
      assert.equal(await mercariRecords.locator('a[href="https://help.jp.mercari.com/guide/articles/1369/"]').count(),1);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      await page.locator('a[href="'+guide.pathname+'#annual-trade-records"]').click();
      assert.equal(new URL(page.url()).pathname,guide.pathname);
      assert.equal(new URL(page.url()).hash,'#annual-trade-records');
      assert(await transferCalc.evaluate(el=>Boolean(el.compareDocumentPosition(document.querySelector('#jpy-price-sources'))&Node.DOCUMENT_POSITION_FOLLOWING)));
      await page.locator('#fee-quick-links a[href="#transfer-cost-calculator"]').click();
      assert.equal(new URL(page.url()).hash,'#transfer-cost-calculator');
      await transferCalc.locator('[data-transfer-controls]').waitFor();
      assert.equal(await transferCalc.locator('tbody tr').count(),3);
      assert.match(await transferCalc.locator('tbody tr').nth(1).textContent(),/40%/);
      await transferCalc.locator('#transfer-asset').selectOption('LTC');
      await transferCalc.locator('#transfer-quantity').fill('0.001');
      assert.match(await transferCalc.locator('tbody tr').nth(1).textContent(),/100%/);
      await transferCalc.locator('#transfer-quantity').fill('0.0001');
      assert.match(await transferCalc.locator('tbody tr').nth(1).textContent(),language==='ja'?/最小未満/:/Below min/);
      await transferCalc.locator('#transfer-asset').selectOption('SOL');
      await transferCalc.locator('#transfer-quantity').fill('0.01');
      assert.match(await transferCalc.locator('tbody tr').nth(0).textContent(),language==='ja'?/最小未満/:/Below min/);
      assert.match(await transferCalc.locator('tbody tr').nth(1).textContent(),/0%/);
      assert(await transferCalc.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      const calculator = page.locator('#round-trip-cost');
      await calculator.locator('[data-cost-controls]').waitFor();
      const output = calculator.locator('[data-cost-result]');
      assert.match(await output.textContent(), /599\.55/);
      assert.match(await output.textContent(), /400\.45/);
      const sellB = calculator.locator('[data-cost-route="B"] [data-cost-field="sell"]');
      await sellB.fill('99000');
      assert.match(await output.textContent(), /1,298\.50/);
      await sellB.fill('');
      assert.match(await output.textContent(), language === 'ja' ? /入力を確認/ : /Check your entries/);
      await sellB.fill('99700');
      assert.match(await output.textContent(), /599\.55/);
      assert(await calculator.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
      const alignedFX=page.locator('#aligned-fx-returns');
      if(await alignedFX.count()){
        const count=Number(await alignedFX.locator('[data-fx-aligned-count]').getAttribute('data-fx-aligned-count'));
        assert(count>=2&&count<=3);
        assert.equal(await alignedFX.locator('tbody tr').count(),count);
        assert.equal(await alignedFX.locator('thead th').count(),3);
        assert.equal(await alignedFX.locator('a[href="/reference-fx.json"]').count(),1);
        assert(await alignedFX.evaluate(section=>section.scrollWidth<=section.clientWidth+1));
      }
      const currencyExample = page.locator('#observed-fx-comparison');
      if (await currencyExample.count()) {
        const observed = currencyExample.locator('table');
        assert.equal(await observed.locator('thead th').count(), 3);
        assert.equal(await observed.locator('tbody tr').count(), 4);
        assert.equal(await currencyExample.locator('a[href="/reference-fx.json"]').count(), 1);
        assert(await currencyExample.evaluate(section => section.scrollWidth <= section.clientWidth + 1));
        assert.match(await observed.locator('thead th').nth(1).innerText(), /^\d{4}-\d{2}-\d{2}$/);
        assert.match(await observed.locator('thead th').nth(2).innerText(), /^\d{4}-\d{2}-\d{2}$/);
      }
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }
    assert.deepEqual(rawIndexRequests,[]);
    assert.deepEqual(errors, []);
    await page.close();
    console.log('Passed', viewport);
  }
} finally {
  await browser.close();
  console.log('QA RUM isolation totals (local synthetic probe included):',JSON.stringify(analyticsGuardTotals()));
}
