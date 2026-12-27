import {newestVerified, renderFreshnessTimes} from './market-freshness.mjs';
import {coverageReason} from './market-data.mjs';
import {updateCoinlore} from './coinlore-view.mjs';
import {compareIndices} from './compare.mjs';
import {DAY} from './price-chart.mjs';
import {renderHomeQuotes} from './home-market.mjs';
import {mountMarketTable} from './market-table.mjs';
import {availableModes,retailSpotSymbols} from './market-access.mjs';
import {rankGainers, requestDirectTickers, marketBreadth, renderMarketBreadth, renderMarketPulse} from './market-gainers.mjs';
import {url, english, t, locale, $, missing, format, percent, jpy, pct, date, node, link} from './app-ui.mjs';
import {initialMarket, makePortrait, showGainers} from './home-opening.mjs';
import {mergeAssetNews} from './asset-news.mjs';
import {featuredHeadlines, jstDay, newsAvailability, recentHeadlines} from './today-news.mjs';

if (document.documentElement.lang !== t('ja', 'en')) {
  document.documentElement.lang = t('ja', 'en');
  document.title = t('仮想通貨・暗号資産の価格一覧（参考円）・時価総額・騰落ランキング | Crypto Intelligence',
    'Crypto Prices in Japan (Indicative JPY), Market Cap & Returns | Crypto Intelligence');
}
$('asset-guide-index').href = t('/assets/', '/en/assets/');
$('research-policy-link').href = t('/terms/#research-policy', '/en/terms/#research-policy');
$('quantum-evidence-link').href = t('/quantum-readiness/#quantum-evidence', '/en/quantum-readiness/#quantum-evidence');
$('asset-guide-index').textContent = t('通貨解説一覧', 'Crypto asset guides');
for (const page of ['privacy', 'terms']) {
  $(page + '-page').href = t('/', '/en/') + page + '/';
}
for (const node of document.querySelectorAll('[data-ja]')) node.textContent = t(node.dataset.ja, node.dataset.en);
$('language').addEventListener('click', () => {
  const next = t('en', 'ja');
  try { localStorage.setItem('ci-language', next); } catch {}
  url.pathname = next === 'en' ? '/en/' : '/';
  url.searchParams.delete('lang');
  url.hash = location.hash;
  location.assign(url);
});

const routes = [...$('navigation').querySelectorAll('a')].map(anchor => anchor.hash.slice(1));

let activeRoute;
function route() {
  const fragment = location.hash.slice(1).split('/')[0];
  const active = routes.includes(fragment) ? fragment : 'home';
  for (const id of routes) $(id).hidden = id !== active;
  for (const anchor of $('navigation').children) {
    if (anchor.hash === '#' + active) anchor.setAttribute('aria-current', 'page');
    else anchor.removeAttribute('aria-current');
  }
  if (activeRoute && activeRoute !== active) window.scrollTo(0, 0);
  activeRoute = active;
}
route();
addEventListener('hashchange', route);

// The table and balance-column renderer follow GCFI web/world.mjs.
function table(headers, rows) {
  const wrapper = node('div', null, 'world-scroll ci-data-table');
  const grid = node('table');
  const stacked = headers.length > 3;
  const thead = grid.createTHead();
  const head = thead.insertRow();
  const body = grid.createTBody();
  if (stacked) {
    wrapper.classList.add('ci-stacked-table');
    grid.setAttribute('role', 'table');
    thead.setAttribute('role', 'rowgroup');
    body.setAttribute('role', 'rowgroup');
    head.setAttribute('role', 'row');
  }
  for (const label of headers) {
    const cell = node('th', label);
    cell.scope = 'col';
    if (stacked) cell.setAttribute('role', 'columnheader');
    head.append(cell);
  }
  for (const values of rows) {
    const row = body.insertRow();
    if (stacked) row.setAttribute('role', 'row');
    values.forEach((value, index) => {
      const cell = row.insertCell();
      if (stacked) {
        cell.setAttribute('role', 'cell');
        const label = node('span', headers[index], 'mobile-field');
        label.setAttribute('aria-hidden', 'true');
        cell.append(label);
      }
      cell.append(value instanceof Node ? value : String(value ?? missing));
    });
  }
  wrapper.append(grid);
  return wrapper;
}

const axisFormat = new Intl.NumberFormat(locale, {notation:'compact', maximumSignificantDigits:5});
const axisDay = new Intl.DateTimeFormat(locale, {month:'numeric', day:'numeric', timeZone:'UTC'});
const periods = [
  [7, t('1週', '1W')], [30, t('1か月', '1M')], [90, t('3か月', '3M')],
  [180, t('6か月', '6M')], [365, t('1年', '1Y')], [Infinity, t('全期間', 'All')],
];
function periodControl(container, selected, onSelect) {
  const controls = node('div', null, 'chart-periods');
  controls.setAttribute('aria-label', t('表示期間', 'Chart period'));
  for (const [days, label] of periods) {
    const button = node('button', label);
    button.type = 'button';
    button.setAttribute('aria-pressed', String(days === selected));
    button.onclick = () => onSelect(days);
    controls.append(button);
  }
  container.replaceChildren(controls);
}
function chartLabels(title, unit, value) {
  return {title, unit, value, date: seconds => date(seconds * 1000), axis: number => number !== 0 && Math.abs(number) < .00001 ? number.toExponential(2) : axisFormat.format(number),
    day: seconds => axisDay.format(seconds * 1000)};
}

function render(market, openingTickers, initialDirect) {
  $('gainers-list').dataset.dashboardReady = 'true';
  const {quotes, history, registry, signals} = market;
  const names = new Map(registry.operators.flatMap(operator => Object.entries(operator.assets)));
  const supplemental = registry.supplemental_assets ?? {};
  for (const [symbol, evidence] of Object.entries(supplemental)) names.set(symbol, evidence.name);
  const reported = new Map();
  for (const operator of registry.operators) {
    for (const symbol of Object.keys(operator.assets)) {
      if (!reported.has(symbol)) reported.set(symbol, []);
      reported.get(symbol).push(operator);
    }
  }
  const venues = new Map(registry.operators.map(operator => [operator.id, operator.name]));
  const symbols = [...new Set([...names.keys(), ...quotes.map(row => row.symbol)])].sort();
  const current = quotes.filter(row => row.status === 'fresh' && Date.now() - Date.parse(row.observed_at) <= 900000);
  const recent = Date.now() / 1000 - 86400;
  let liveMarket;
  let officialIndex;
  let officialIndexFailed = false;
  const retailGainers = now => retailSpotSymbols(registry.venue_notices??[],now);
  function hourlyTickers() {
    const tickers = {...market.latest_tickers};
    for (const [symbol, quote] of Object.entries(liveMarket?.table ?? {})) {
      if (!tickers[symbol] || Date.parse(quote.time) >= Date.parse(tickers[symbol].time)) tickers[symbol] = quote;
    }
    return tickers;
  }
  const freshnessClock = new Intl.DateTimeFormat(locale, {
    year:'numeric', month:'numeric', day:'numeric', hour:'2-digit', minute:'2-digit', hourCycle:'h23', timeZone:'Asia/Tokyo',
  });
  function updateMarketFreshness() {
    const now = Date.now();
    const price = newestVerified([...Object.values(market.indicative_usd ?? {}), ...Object.values(liveMarket?.price ?? {}),
      ...Object.values(hourlyTickers()).filter(ticker => ticker.value > 0), ...Object.values(directTickers)].map(row => row.time),now);
    const feeds = Object.values(officialIndex?.sources ?? {});
    const news = newestVerified(feeds.map(feed => feed.last_success),now);
    const analysis = newestVerified([market.refresh?.recorded_at],now);
    renderFreshnessTimes($('observed'),{price,news,analysis},t('ja','en')==='ja',freshnessClock);
    const alerts = [];
    if (!price || now - price > 3600000) alerts.push(price ? t('価格更新が遅れています', 'Price updates delayed') : t('価格の更新時刻は未確認', 'Price update time unverified'));
    if (officialNewsDelayed(now)) {
      alerts.push(t('ニュースの更新が遅れています', 'News updates delayed'));
    }
    if (!analysis || now - analysis > 7 * 3600000) alerts.push(analysis ?
      t('分析更新が遅れています', 'Analysis update delayed') : t('分析の更新時刻は未確認', 'Analysis update time unverified'));
    const alert = $('market-refresh-alert');
    alert.hidden = !alerts.length;
    alert.textContent = alerts.join(' · ');
  }
  function yenAt(value, time) {
    const day = new Date(time).toISOString().slice(0,10);
    const rates = market.home_market?.fx ?? {};
    const rateDay = Object.keys(rates).filter(item => item < day).sort().at(-1);
    return rateDay && Date.parse(day) - Date.parse(rateDay) <= 7 * DAY * 1000 ? value * rates[rateDay] : null;
  }
  const newer = rows => rows.filter(row => row?.value > 0 && Number.isFinite(Date.parse(row.time)))
    .sort((a,b) => Date.parse(b.time) - Date.parse(a.time))[0];
  const iso = seconds => new Date(seconds * 1000).toISOString();
  function presentQuote(symbol, row) {
    const raw = market.indicative_usd?.[symbol];
    const saved = market.reference_archive?.previous?.[symbol];
    const daily = market.reference_jpy?.[symbol]?.rows.at(-1);
    const last = row?.price.at(-1);
    return newer([liveMarket?.price?.[symbol], raw && {...raw,value:market.indicative_jpy?.[symbol]?.amount_jpy},
      saved && {...saved,value:yenAt(saved.amount_usd, saved.time)},
      daily && {value:daily.close,time:iso(daily.end),retrieved_at:market.reference_jpy[symbol].price_retrieved_at,
        source_url:market.reference_jpy[symbol].source_urls[0]},
      last && {value:last.value,time:iso(last.end + DAY),retrieved_at:row.price_retrieved_at,source_url:row.price_source}]);
  }
  const refreshMarketTable = mountMarketTable({
    node, link, t, names, symbols, market, presentQuote, newer, yenAt, jpy, $,
  }, hourlyTickers);
  let recentBreadth = marketBreadth(market.latest_tickers,retailGainers(Date.parse(market.built_at)),Date.parse(market.built_at));
  let directTickers = initialDirect?.rows ?? {};
  let directRequest = Boolean(initialDirect && !initialDirect.rows);
  let directAttemptedAt = initialDirect?.attemptedAt ?? -Infinity;
  function applyDirect(request) {
    request.then(rows => {
      for (const [symbol, quote] of Object.entries(rows)) {
        if (!directTickers[symbol] || Date.parse(quote.time) >= Date.parse(directTickers[symbol].time)) directTickers[symbol] = quote;
      }
    }).finally(() => {
      directRequest = false;
      updateMarketFreshness();
      refreshGainers();
    });
  }
  if (directRequest) applyDirect(initialDirect.request);
  function refreshGainers() {
    const tickers = hourlyTickers();
    const now = Date.now();
    if ((!officialIndex || officialIndexFailed) && rankGainers(tickers, retailGainers(now), now).length < 3) {
      for (const [symbol, quote] of Object.entries(openingTickers)) {
        if (!tickers[symbol] || Date.parse(quote.time) > Date.parse(tickers[symbol].time)) tickers[symbol] = quote;
      }
    }
    for (const [symbol, quote] of Object.entries(directTickers)) {
      if (!tickers[symbol] || Date.parse(quote.time) >= Date.parse(tickers[symbol].time)) tickers[symbol] = quote;
    }
    // The opening news post can contain only the winners. The breadth sample
    // uses complete market-table and direct-ticker responses, not those picks.
    const breadthTickers = hourlyTickers();
    for (const [symbol, quote] of Object.entries(directTickers)) {
      if (!breadthTickers[symbol] || Date.parse(quote.time) >= Date.parse(breadthTickers[symbol].time)) breadthTickers[symbol] = quote;
    }
    // Independent source display: never feed CoinLore into rankings, primary quotes or research.
    if (!$('home').hidden) updateCoinlore($('coinlore-comparison'),liveMarket?.coinlore,hourlyTickers(),!english);
    const breadth = marketBreadth(breadthTickers, retailGainers(now), now);
    if (breadth && (!recentBreadth || breadth.end >= recentBreadth.end)) recentBreadth = breadth;
    if (recentBreadth && !$('home').hidden) {
      const fresh=Boolean(breadth && recentBreadth === breadth);
      renderMarketBreadth($('market-breadth-data'),recentBreadth,!english,fresh);
      renderMarketPulse($('market-pulse'),recentBreadth,!english,fresh);
    }
    const ranked = rankGainers(tickers, retailGainers(now), now);
    if (!$('home').hidden && ranked.length < 3 && !directRequest && now - directAttemptedAt >= 300000) {
      directRequest = true;
      directAttemptedAt = now;
      applyDirect(requestDirectTickers(market.ticker_slugs ?? {}));
    }
    if (!$('home').hidden) showGainers(ranked, directRequest && ranked.length < 3, names);
  }
  function presentVolume(row) {
    const raw = market.rolling_turnover?.[row.symbol];
    const saved = row.volume_latest ?? row.volume.at(-1);
    const daily = row.volume_kind === 'daily';
    return newer([!daily && liveMarket?.volume?.[row.symbol], !daily && raw &&
      {...raw,value:yenAt(raw.volume_usd_24h, raw.time)}, saved && {value:saved.value,
      unit:daily ? row.symbol : 'JPY',time:iso(saved.end + (daily ? DAY : 0)),
      retrieved_at:typeof row.volume_retrieved_at === 'number' ? iso(row.volume_retrieved_at) : row.volume_retrieved_at,
      source_url:row.volume_source}]);
  }
  function latestReading(quote, metric, sharedTiming) {
    const group = node('div', null, 'compact-reading');
    const label = metric === 'price' ? t('参考円価格', 'Indicative JPY price') : t('最新出来高', 'Latest volume');
    group.append(node('span', label, 'market-meta'));
    if (!quote) {
      group.append(node('strong', missing));
      return group;
    }
    const limit = quote.source_url?.endsWith('/live.json') ? 3600000 :
      quote.source_url?.endsWith('/assets.json') || metric === 'volume' ? 7 * 3600000 : 36 * 3600000;
    group.append(node('strong', quote.unit && quote.unit !== 'JPY' ? format.format(quote.value) + ' ' + quote.unit : jpy(quote.value)));
    if (Date.now() - Date.parse(quote.time) > limit) group.append(node('small', t('更新遅れ', 'Delayed'), 'market-meta'));
    const timing = sharedTiming ?? node('details', null, 'reading-source');
    if (!sharedTiming) {
      timing.append(node('summary', t('時点・出典', 'Timing and source')));
      group.append(timing);
    }
    const observed = node('p', label + ' · ' + date(quote.time), 'market-meta');
    timing.append(observed);
    const source = market.sources[quote.source_url];
    if (source) observed.append(' · ', link(source.publisher + (source.license === 'CC BY 4.0' ? ' · CC BY 4.0' : ''),
      source.attribution ?? quote.source_url));
    return group;
  }
  const updateReadings = renderHomeQuotes(market.home_market, {node,link,t,date,format,jpy,names,sources:market.sources,
    presentQuote,presentVolume,latestReading,chartLabels,
    day:seconds => new Date(seconds * 1000).toISOString().slice(0,10),$});
  const fullHistory = new Map();
  const priceSeriesSymbol = symbol => market.price_series_aliases?.[symbol]?.symbol ?? symbol;
  function loadHistory(symbol) {
    symbol = priceSeriesSymbol(symbol);
    const entry = history[symbol] ?? market.chart_history?.[symbol];
    if (!entry?.history_path) return Promise.resolve(entry?.rows ?? []);
    if (!fullHistory.has(symbol)) {
      fullHistory.set(symbol, fetch(new URL(entry.history_path, import.meta.url)).then(response => {
        if (!response.ok) throw new Error('History unavailable');
        return response.json();
      }).then(series => series.rows).catch(error => {
        fullHistory.delete(symbol);
        throw error;
      }));
    }
    return fullHistory.get(symbol);
  }
  const references = market.reference_jpy ?? {};
  const referenceFor = symbol => references[symbol]?.rows.at(-1);
  function indicativePrice(symbol, {includeTurnover = true} = {}) {
    const quote = market.indicative_usd?.[symbol];
    if (!quote) {
      const audit = market.quote_audit?.by_asset?.[symbol];
      const reason = coverageReason(t, audit?.live === 'catalog_unavailable' ? audit.snapshot : audit?.live);
      const saved = market.reference_archive?.previous?.[symbol];
      if (!saved) return node('small', reason);
      const archived = node('span', null, 'operator-links');
      archived.append(node('small', t('現在の参考価格は未収録。', 'Current reference unavailable. ') + reason),
        node('strong', t('最終保存 ', 'Last saved ') + '$' + format.format(saved.amount_usd)),
        node('small', t('観測 ', 'Observed ') + date(saved.time)),
        node('small', t('取得 ', 'Retrieved ') + date(saved.retrieved_at)),
        link('CoinSpectrum · CC BY 4.0', market.sources[saved.source_url].attribution));
      return archived;
    }
    const item = node('span', null, 'operator-links');
    const isCatalog = quote.source_url.endsWith('/assets.json');
    const age = Date.now() - Date.parse(quote.time);
    item.append(node('strong', '$' + format.format(quote.amount_usd)),
      node('small', date(quote.time) + ' · ' + t('参考USD中央値 ', 'Indicative USD median ') +
        t('参加市場 ', 'Venues ') + quote.venues),
      ...(isCatalog ? [node('small',
        t('銘柄別スナップショット', 'Asset-specific snapshot'))] : []),
      ...(age > (isCatalog ? 86400000 : 900000) ? [node('small',t('表示時点で鮮度基準超過', 'Older than the freshness threshold'))] : []),
      link('CoinSpectrum · CC BY 4.0', market.sources[quote.source_url]?.attribution ?? quote.source_url));
    const turnover = market.rolling_turnover?.[symbol];
    if (includeTurnover && turnover && !history[symbol]) item.append(node('small',
      t('直近24時間の現物出来高 ', 'Rolling 24-hour spot turnover ') + '$' + format.format(turnover.volume_usd_24h)));
    if (market.indicative_jpy?.[symbol]) {
      const converted = market.indicative_jpy[symbol];
      item.append(node('strong', t('参考円換算 ', 'Indicative JPY ') + jpy(converted.amount_jpy)),
        link(t('ECB為替 ', 'ECB rate ') + converted.fx_day, converted.source_url));
    }
    return item;
  }
  function selectOptions(element, entries, first) {
    const options = [['', first], ...entries];
    element.replaceChildren(...options.map(([value, label]) => {
      const option = node('option', label);
      option.value = value;
      return option;
    }));
  }
  const compared = new Set();
  let compareDays = 30;
  let compareRevision = 0;
  $('compare-scale').addEventListener('change', compare);
  async function compare() {
    const revision = ++compareRevision;
    $('comparison').hidden = !compared.size;
    $('comparison-table').replaceChildren(table([
      t('銘柄', 'Asset'), t('取扱記載の業者数', 'Reported operators'), t('参考円換算', 'Indicative JPY'),
      t('ECB為替の公表日', 'ECB rate date'), t('時価総額（USD）', 'Market cap (USD)'), t('国内購入可否', 'Domestic purchase availability'),
    ], [...compared].map(symbol => {
      const reference = referenceFor(symbol);
      const indicative = market.indicative_jpy?.[symbol];
      return [symbol, reported.get(symbol)?.length ?? 0, jpy(indicative?.amount_jpy ?? reference?.close),
        indicative?.fx_day ?? reference?.day, marketCap(symbol), venueEvidence(symbol)];
    })));
    periodControl($('compare-period'), compareDays, days => { compareDays = days; compare(); });
    const chartRecord = symbol => history[symbol] ?? market.chart_history?.[symbol];
    const selected = [...compared].filter(symbol => chartRecord(symbol));
    let records = Object.fromEntries(selected.map(symbol => [symbol, chartRecord(symbol)]));
    if (compareDays > 90 && selected.length) {
      $('comparison-chart').replaceChildren(node('p', t('比較用の日足を取得中', 'Loading price histories')));
      const results = await Promise.allSettled(selected.map(loadHistory));
      if (revision !== compareRevision) return;
      records = Object.fromEntries(selected.map((symbol, index) => [symbol, {...chartRecord(symbol),
        rows:results[index].status === 'fulfilled' ? results[index].value : chartRecord(symbol).rows}]));
    }
    const indexed = $('compare-scale').value === 'indexed';
    const title = indexed ? t('USD指数比較', 'Rebased USD comparison') : t('USD価格比較', 'USD price comparison');
    const usd = number => '$' + format.format(number);
    const latest = Math.max(0, ...selected.map(symbol => records[symbol]?.rows.at(-1)?.end ?? 0));
    compareIndices($('comparison-chart'), selected, records, latest, compareDays, indexed, {
      ...chartLabels(title, indexed ? t('初日=100', 'First day = 100') : 'USD', indexed ? format.format : usd), usd,
      excluded: indexed ? t('初日の終値がない銘柄は表示対象外です。', 'Assets without a close on the first day are omitted.')
        : t('期間内のUSD終値がない銘柄は表示対象外です。', 'Assets without USD closes in the period are omitted.'),
      missing,
    });
    const archived = selected.filter(symbol => records[symbol]?.display_only);
    if (archived.length) {
      const notice = node('div', null, 'caption');
      notice.setAttribute('id', 'comparison-saved-history');
      notice.append(node('p', t('保存済の日足または別の公開日足を含むチャートです。現在価格やシグナルの評価ではありません。',
        'Chart includes saved or separately sourced daily closes, not current prices or signal evaluations.')));
      for (const symbol of archived) {
        const series = records[symbol];
        const row = node('p', symbol + ' · ');
        row.setAttribute('data-display-only-symbol', symbol);
        row.append(t('最終日足終了 ', 'Last daily close ') + date(series.rows.at(-1).end * 1000),
          ' · ' + t('取得 ', 'Retrieved ') + date(Date.parse(series.retrieved_at)), ' · ',
          link(series.publisher + ' · ' + series.license, series.attribution));
        notice.append(row);
      }
      $('comparison-chart').prepend(notice);
    }
  }
  function marketCap(symbol) {
    const record = market.market_caps?.[symbol];
    if (!record) return missing;
    const box = node('span', null, 'operator-links');
    box.append(node('span', (record.estimated ? t('推計 ', 'Est. ') : '') + '$' + format.format(record.amount_usd)),
      ...(symbol === 'FET' ? [node('small', t('Ethereum上の対象残高を基準', 'Based on measured Ethereum balances'))] : []),
      node('small', date(record.time)),
      link(t('CryptoKeyhole 出典', 'CryptoKeyhole source'), record.attribution));
    if (record.quote_terms) box.append(link('Data from Alternative.me', record.quote_terms));
    else if (record.estimated) box.append(link(t('終値の出典', 'Closing price source'), record.price_source));
    return box;
  }
  function operatorLinks(operators) {
    const group = node('span', null, 'operator-links');
    for (const operator of operators) {
      const entry = operator.official_url ? link(operator.name, operator.official_url) : node('span', operator.name);
      if (operator.historical_notice?.kind === 'halt_announced') {
        const record = node('span');
        record.append(entry, document.createTextNode(t('（日本事業の取引停止発表 ', ' (Japan trading halt announced ') +
          operator.historical_notice.published_date + ')'));
        group.append(record);
      } else {
        group.append(entry);
      }
    }
    return operators.length ? group : missing;
  }
  const cutoffPassed = notice => notice.scheduled_end && Date.parse(notice.scheduled_end) <= Date.now();
  const plannedPassed = notice => Object.values(notice.planned_mode_ends ?? {}).some(end => Date.parse(end) <= Date.now());

  function venueEvidence(symbol) {
    const entries = (registry.venue_notices ?? []).filter(notice => notice.symbol === symbol);
    if (!entries.length) return t('未確認', 'Unverified');
    const evidence = node('span', null, 'operator-links');
    for (const notice of entries) {
      const name = registry.operators.find(operator => operator.id === notice.operator_id)?.name;
      const labels = {
        dealer: t('販売所', 'Dealer'), order_book: t('現物板取引', 'Spot order book'),
        onramp: t('連携サービスでの購入', 'Purchase through an OnRamp partner'),
        brokered_dealer: t('Coincheck販売所（連携口座）', 'Coincheck dealer (linked account)'),
        cash_machine: t('現金両替機・設置場所により取扱いが異なる', 'Cash machine; supported assets vary by location'),
        otc: t('大口取引', 'OTC block trading'),
      };
      const states = {
        delisted: t('取扱廃止', 'Delisted'),
        dealer_paused: t('販売所の売買を停止中', 'Dealer trading paused'),
        order_book_paused: t('板取引の休止告知・再開未確認', 'Order-book pause announced; resumption unverified'),
        spot_paused: t('現物売買を休止中', 'Spot trading suspended'),
        atm_locations_unverified: t('BTC対応の案内あり・稼働場所未確認', 'BTC support announced; active ATM locations unverified'),
        not_started_in_disclosure: t('当時の開示では交換業未開始・現在の購入可否未確認',
          'Exchange business not launched as of the disclosure; current availability unverified'),
        modes_unverified: t('公式取扱一覧に掲載・現在の取引方式未確認', 'Listed by the operator; current trading modes unverified'),
        not_in_spot_disclosure: t('現行の公式取扱一覧に記載なし・購入可否未確認',
          'Absent from the operator’s current asset list; purchase availability unverified'),
        institutional_provider: t('法人・機関向けの業者。銘柄別の購入可否は未確認。',
          'Institutional provider. Asset-specific purchase availability is unverified.'),
        uses_jasmy: t('業者の現物表記はJASMY', 'The operator lists the spot asset as JASMY'),
        uses_pol: t('Polygon PoSのPOLを取扱い', 'Supports POL on Polygon PoS'),
        custody_only: t('保管・送金のみ', 'Custody and withdrawal only'),
        web_exchange_paused: t('WEB両替を一時停止', 'Online exchange temporarily paused'),
        cutoff_passed: t('売買停止予定時刻を経過・実施未確認', 'Scheduled trading cutoff passed; pending confirmation'),
      };
      const passed = cutoffPassed(notice);
      const modes = availableModes(notice);
      const hasModes = Boolean(modes?.length);
      const review = notice.date && modes ? t('公式表 ', 'Official table ') + notice.date
        : notice.date ?? notice.reviewed_at;
      const state = hasModes ? modes.map(mode => labels[mode] + (mode === 'order_book' && notice.quote_asset
        ? ' (' + symbol + '/' + notice.quote_asset + ')' : '')).join(' / ') : states[passed || plannedPassed(notice) ? 'cutoff_passed' : notice.state];
      evidence.append(link([name, notice.service, state, review].filter(Boolean).join(' · '),
        plannedPassed(notice) && !hasModes ? notice.planned_mode_source_url : passed && !hasModes ? notice.schedule_source_url : notice.source_url));
      if (hasModes && notice.retail_account_source_url) {
        evidence.append(link(t('国内居住者の個人口座条件', 'Individual account eligibility in Japan'),
          notice.retail_account_source_url));
      }
      if (hasModes && notice.institutional_only) {
        evidence.append(link(t('法人対象・個人対象外', 'Institutional clients only'), notice.eligibility_source_url));
      }
      if (hasModes && notice.limit_order_only_source) {
        evidence.append(link(t('指値のみ・価格制限あり・成行とAPIを停止',
          'Limit orders within a price band; market orders and API suspended'), notice.limit_order_only_source));
      }
      if (hasModes && notice.restricted) {
        evidence.append(node('small', modes.includes('onramp')
          ? t('購入可否は連携先による', 'Availability depends on the connected service')
          : t('既存口座のみ・日本円入金終了', 'Existing accounts only; JPY deposits closed')));
      }
      if (notice.paused_modes?.length) evidence.append(link(notice.paused_modes.map(mode => labels[mode]).join(' / ') + ' · ' + t('停止中', 'Suspended'), notice.source_url));
      for (const [mode,end] of Object.entries(notice.planned_mode_ends ?? {})) {
        const label=Date.parse(end)<=Date.now() ? t('停止予定時刻を経過・実施未確認 ', 'Announced cutoff passed; completion unverified ') : t('売買終了予定 ', 'Trading scheduled to end ');
        evidence.append(link(labels[mode] + ' · ' + label + date(end),notice.planned_mode_source_url));
      }
      if (notice.scheduled_end && (!passed || (hasModes && notice.ending_modes))) {
        const channel = notice.ending_modes?.map(mode => labels[mode]).join(' / ');
        const label = passed ? t('停止予定時刻を経過 ', 'Scheduled cutoff passed ') :
          t('売買終了予定 ', 'Trading scheduled to end ');
        evidence.append(link([channel, label + date(notice.scheduled_end)].filter(Boolean).join(' · '),
          notice.schedule_source_url));
      }
    }
    evidence.append(node('small', t('他業者の購入可否は未確認', 'Availability at other venues is unverified')));
    return evidence;
  }
  function renderOperatorCoverage() {
    const coverage = $('operator-coverage');
    const retail = registry.retail_evidence;
    const selected = $('source-asset').value;
    coverage.replaceChildren(link(t('金融庁の登録資料', 'FSA registry'), registry.source_url));
    if (retail) coverage.append(' · ' + t('個人口座条件・現物取扱を照合した組数 ', 'Pairs with individual account and spot evidence ') +
      retail.documented_reported_pairs + '/' + retail.reported_pairs);
    $('source-venue').replaceChildren(venueEvidence(selected), node('p', t('届出先 ', 'Reported operators ')), operatorLinks(reported.get(selected) ?? []));
  }
  function renderDataCoverage() {
    const data = market.data_coverage;
    if (!data) return;
    const metrics = [
      [t('参考USD価格', 'USD reference quote'), data.observations.usd],
      [t('参考円換算', 'Indicative JPY conversion'), data.observations.jpy_reference],
      [t('24時間出来高', '24-hour turnover'), data.observations.turnover],
      [t('時価評価', 'Market valuation'), data.observations.capitalization],
      [t('確定日足', 'Confirmed daily close series'), data.observations.daily],
      [t('同一資産の旧名称で参照できる日足', 'Daily series under a former name'), data.observations.identity_linked_daily],
      [t('現在欠測・7日以内に保存', 'Missing now, saved within seven days'), data.observations.previous],
    ];
    const percentOf = (count, total) => total ? count + '/' + total + ' · ' + pct(count / total) : '—';
    const host = $('data-coverage-body');
    host.replaceChildren(table([t('データ', 'Field'), t('国内候補', 'Registry and supplemental candidates'),
      t('個人取扱を資料で照合', 'Documented individual access')], metrics.map(([title, count]) =>
      [title, percentOf(count.candidates, data.candidates), percentOf(count.retail, data.retail)])),
      node('p', t('許諾済み国内円価格 ', 'Licensed domestic JPY quotes ') +
        percentOf(new Set(current.map(quote => quote.symbol)).size, data.candidates) + ' · ' +
        t('集計時点 ', 'Coverage as of ') + date(market.built_at), 'caption'),
      node('p', t('候補は金融庁の届出銘柄と新しい業者資料の補足。個人取扱は口座条件と現物資料の照合で、注文受付の実測は未収録です。',
        'Candidates comprise the FSA filing and additional operator disclosures. Individual access reflects documented account terms and spot availability. Order acceptance is unverified.'), 'caption'));
    for (const [id, feed] of Object.entries(market.quote_audit?.feeds ?? {})) {
      const names = {live:t('速報配信', 'Live feed'),catalog:t('銘柄別配信', 'Asset catalog')};
      const states = {fresh:t('鮮度基準内', 'Fresh'),stale:t('鮮度基準超過', 'Stale'),
        transport_error:t('接続失敗', 'Connection failed'),rate_limited:t('取得制限', 'Rate limited'),
        license_unverified:t('許諾未確認', 'License unverified'),invalid_time:t('時刻不正', 'Invalid timestamp'),
        invalid_response:t('応答を検証できず', 'Invalid response')};
      const line = node('p', `${names[id] ?? id} · ${t('生成時の判定 ', 'At build time ')}${states[feed.state] ?? missing}`, 'caption');
      if (feed.observed_at) line.append(' · ', t('観測 ', 'Observed '), date(feed.observed_at));
      if (feed.retrieved_at) line.append(' · ', t('取得 ', 'Retrieved '), date(feed.retrieved_at));
      host.append(line);
    }
  }
  let guideNames = {};
  let guidesRequest;
  const getGuides = () => guidesRequest ??= import('./guides.mjs');
  const assetTitle = symbol => t(names.get(symbol), guideNames[symbol]?.name ?? names.get(symbol)) ?? symbol;
  function directoryChoices() {
    const selected = $('directory-asset').value || 'BTC';
    const ordered = [...symbols].sort((a,b) => assetTitle(a).localeCompare(assetTitle(b), locale));
    selectOptions($('directory-asset'), ordered.map(symbol => [symbol, assetTitle(symbol) + ' (' + symbol + ')']),
      t('銘柄を選択', 'Select an asset'));
    $('directory-asset').value = symbols.includes(selected) ? selected : ordered[0];
  }
  directoryChoices();
  for (const id of ['compare-first','compare-second','source-asset']) {
    selectOptions($(id), symbols.map(symbol => [symbol, symbol]), t('銘柄を選択', 'Select an asset'));
  }
  $('compare-first').value = 'BTC';
  $('compare-second').value = 'ETH';
  $('source-asset').value = 'BTC';
  $('source-asset').addEventListener('change', renderOperatorCoverage);
  function updateComparison() {
    compared.clear();
    for (const id of ['compare-first','compare-second']) {
      if ($(id).value) compared.add($(id).value);
    }
    void compare();
  }
  $('compare-first').addEventListener('change', updateComparison);
  $('compare-second').addEventListener('change', updateComparison);
  let portraitMotion;
  let disposePortrait;
  function showDirectory(changePortrait = false) {
    const symbol = $('directory-asset').value;
    if (!symbol) return;
    const card = $('quotes');
    const venuesOpen = card.dataset.asset === symbol && card.querySelector('.directory-venues')?.open;
    card.dataset.asset = symbol;
    const reference = presentQuote(symbol);
    const links = node('ul');
    const checkedOperators = new Map();
    const modes = {dealer:t('販売所', 'Dealer'), order_book:t('現物板取引', 'Spot order book'),
      brokered_dealer:t('連携販売所', 'Linked dealer'), onramp:t('連携サービス', 'On-ramp')};
    for (const row of registry.venue_notices ?? []) {
      if (row.symbol !== symbol || !row.retail_account_source_url || row.institutional_only) continue;
      const checked = availableModes(row)?.filter(mode => Object.hasOwn(modes, mode));
      if (!checked?.length) continue;
      const references = checkedOperators.get(row.operator_id) ?? new Map();
      for (const mode of checked) references.set(mode, row.source_url);
      checkedOperators.set(row.operator_id, references);
    }
    for (const [id, references] of checkedOperators) {
      const item = node('li');
      item.append(node('span', venues.get(id) ?? id), ' · ');
      for (const [mode, source] of references) item.append(link(modes[mode], source), ' ');
      links.append(item);
    }
    card.replaceChildren(node('h2', assetTitle(symbol) + ' · ' + symbol), latestReading(reference, 'price'),
      link(t('価格グラフ・分析', 'Price charts and analysis'), '#signals/' + encodeURIComponent(symbol) + '/chart'));
    if (links.childElementCount) {
      const details = node('details', null, 'directory-venues source-details');
      details.open = Boolean(venuesOpen);
      const count = format.format(links.childElementCount);
      details.append(node('summary', t('個人向け現物取扱 · ', 'Retail spot access · ') + count + t('業者', ' operators')), links);
      card.append(details);
    } else card.append(node('p', t('個人向け現物取扱は未確認です。', 'Individual spot access is unverified.'), 'caption'));
    if (changePortrait) {
      disposePortrait?.();
      const portrait = makePortrait(symbol);
      $('directory-portrait').replaceChildren(...(portrait ? [portrait] : []));
      disposePortrait = portrait ? portraitMotion?.($('directory-portrait')) : undefined;
    }
  }
  $('directory-asset').addEventListener('change', () => showDirectory(true));
  const news = market.news ?? {feed_state: 'unavailable', items: []};
  const choices = symbols.map(symbol => [symbol, symbol]);
  selectOptions($('news-asset'), choices, t('すべて', 'All'));
  selectOptions($('profile-asset'), choices, t('すべての通貨', 'All assets'));
  const concernsAsset = (entry, symbol) => entry.symbol === symbol || (entry.symbols ?? []).includes(symbol);
  const newsClock = new Intl.DateTimeFormat(locale, {year:'numeric',month:'short',day:'numeric',
    hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'Asia/Tokyo'});
  function newsDate(item) {
    const value = item.published_at;
    return item.date_kind === 'date' || value.length === 10 ? value.slice(0,10) : newsClock.format(Date.parse(value)) + ' JST';
  }
  function newsCards(parent, entries, empty) {
    const opened = new Set([...parent.querySelectorAll('article details[open]')].map(detail => detail.parentElement.dataset.url));
    parent.replaceChildren();
    for (const entry of entries) {
      const card = node('article', null, 'news-note');
      card.dataset.url = entry.url;
      const details = node('details');
      details.open = opened.has(entry.url);
      const summary = node('summary');
      const headline = Array.isArray(entry.title) ? t(...entry.title) : entry.headline;
      const published = node('time', newsDate(entry));
      published.dateTime = entry.date_kind === 'date' ? entry.published_at.slice(0,10) : entry.published_at;
      const meta = node('span', null, 'caption news-byline');
      if (entry.date_kind === 'observed') meta.append(t('確認 ', 'Observed '));
      if (entry.date_kind === 'reported') meta.append(t('報道 ', 'Reported '));
      meta.append(published);
      const publisher = entry.publisher || entry.symbol || entry.symbols?.join(' / ');
      if (publisher) meta.append(' · ' + publisher);
      summary.append(node('h2', headline), meta);
      const body = node('div', null, 'news-details');
      const preview = [];
      for (const note of [entry.change, entry.why]) {
        if (!note) continue;
        const sentences = t(...note).split(/(?<=。)|(?<=[.!?])\s+/u).filter(Boolean);
        preview.push(sentences[0]);
        if (sentences.length > 1) body.append(node('p', sentences.slice(1).join(english ? ' ' : '')));
      }
      if (preview.length) summary.append(node('span', preview.join(english ? ' ' : ''), 'news-preview'));
      const states = {
        resolved:t('復旧を公表', 'Resolution announced'),
        scheduled:entry.event_at && Date.parse(entry.event_at) <= Date.now()
          ? t('予定時刻を経過・実施未確認', 'Scheduled time passed; pending confirmation') : t('予定', 'Scheduled'),
        pre_activation_review:t('有効化前の再検証・新日程未確認', 'Pre-activation re-verification; new date unconfirmed'),
      };
      const event = entry.event_at ? date(entry.event_at) : entry.event_date;
      const eventLabel = event && t('発生日 ', 'Event ') + event;
      const status = [states[entry.state], eventLabel].filter(Boolean).join(' · ');
      if (status) body.append(node('p', status, 'caption'));
      if (entry.retrieved_at && Number.isFinite(Date.parse(entry.retrieved_at))) {
        const acquired = node('time', date(entry.retrieved_at));
        acquired.dateTime = entry.retrieved_at;
        const line = node('p', t('取得日時 ', 'Retrieved '), 'caption');
        line.append(acquired);
        body.append(line);
      }
      if (entry.next) body.append(node('p', t(...entry.next)));
      const sources = node('p', null, 'news-links');
      sources.append(link(t('公式資料・出典（外部）', 'Official sources (external)'), entry.url));
      if (entry.credit === 'https://bitminer.io/ledger/enforcement/') sources.append(' · ', link('Bitminer.io', entry.credit));
      if (names.has(entry.price_context)) sources.append(' · ', link(
        entry.price_context + t('の価格チャート', ' price chart'), '#signals/' + encodeURIComponent(entry.price_context) + '/chart'));
      for (const reference of entry.references ?? []) sources.append(' · ', link(reference.label, reference.url));
      if (entry.related) sources.append(' · ', link('XLS-66', entry.related));
      if (entry.amendments) sources.append(' · ', link(t('公式改正一覧（外部）', 'Official amendments (external)'), entry.amendments));
      body.append(sources);
      details.append(summary, body);
      card.append(details);
      parent.append(card);
    }
    if (!entries.length && empty) parent.append(node('p', empty, 'caption'));
  }
  function renderNews(parent, entries, empty) {
    const updatesOpen = parent.querySelector('details.news-releases')?.open ?? false;
    newsCards(parent, entries.filter(entry => !entry.technical_log), empty);
    const logs = entries.filter(entry => entry.technical_log);
    if (!logs.length) return;
    const section = node('details', null, 'motion-panel news-releases');
    section.open = updatesOpen;
    section.append(node('summary', t('技術更新ログ', 'Software release log')));
    const list = node('ul');
    for (const entry of logs) {
      const item = node('li');
      const title = Array.isArray(entry.title) ? t(...entry.title) : entry.headline;
      item.append(link(title, entry.url), node('small', ' · ' + newsDate(entry)));
      list.append(item);
    }
    section.append(list);
    parent.append(section);
  }
  function topicComparison(host, symbol) {
    for (const topic of news.topics ?? []) {
      if (symbol && !topic.rows.some(row => row.symbol === symbol)) continue;
      const section = node('section', null, 'topic-comparison');
      const quantum = topic.id === 'post-quantum';
      const base = t('/', '/en/');
      const comparison = table([t('銘柄', 'Asset'), t('対応段階', 'Stage'), t('今後の予定', 'What’s next')],
        topic.rows.map(row => {
          const stage = node('span', t(...(row.short_stage ?? row.stage)));
          const age = Date.now() - Date.parse(row.change_on);
          if (Number.isFinite(age) && age >= 0 && age <= 14 * DAY * 1000) {
            const release = node('time', row.change_on + t(' 公表', ' announced'), 'quantum-edition');
            release.dateTime = row.change_on;
            stage.append(release);
          }
          const source = quantum ? base + 'assets/' + row.symbol.toLowerCase() + '/#quantum' : row.url;
          return [link(row.symbol, source), stage, t(...(row.short_target ?? row.target))];
        }));
      comparison.classList.add('quantum-summary');
      comparison.querySelector('table').classList.add('quantum-table');
      section.append(node('h2', t(...topic.title)), comparison);
      if (quantum) {
        section.append(link(t('根拠・出典', 'Evidence and sources'), base + 'quantum-readiness/#quantum-evidence'));
      } else if (topic.context) {
        const note = node('p', t(...topic.context.text), 'caption');
        note.append(document.createTextNode(' '), link(topic.context.label, topic.context.url));
        section.append(note);
      }
      host.append(section);
    }
  }
  let officialIndexRequest;
  let officialIndexAttemptedAt = 0;
  let publicEdition;
  let editionAttemptedAt = 0;
  let officialAssetHost;
  let officialProfileHost;
  const officialSources = news.official_feeds ?? [];
  function officialNewsDelayed(now = Date.now()) {
    return ['delayed', 'unavailable', 'retained'].includes(newsAvailability(officialIndex, officialIndexFailed, now));
  }
  function newsUpdateNotice(state) {
    if (state === 'pending') return t('最新ニュースを確認中です。', 'Checking for new stories.');
    if (state === 'unavailable') return t('ニュースの配信元情報を取得できません。確認済み記事を表示しています。', 'News source records are unavailable. Previously verified stories are shown.');
    if (state === 'retained') return t('配信元の最新確認に失敗したため、前回取得した記事・時刻を表示しています。', 'The latest source check failed. Previous articles and observation times are retained.');
    if (state === 'delayed') return t('ニュースの更新が遅れています。取得済みの記事を表示しています。', 'The news refresh is delayed. Previously retrieved stories are shown.');
    if (state === 'partial') return t('一部の情報源を取得できていません。', 'Some news sources could not be retrieved.');
    return '';
  }
  function renderQuantumDiagnostics(host) {
    const assets = officialIndex?.quantum?.assets ?? {};
    const states = {unchanged:t('監視対象の公式資料に新規発表なし', 'No new announcement in monitored sources'),
      changed:t('公式資料の更新あり・段階は確認中', 'Official source updated; stage under review'),
      baseline:t('初回確認済み', 'Initial check complete'),
      unavailable:t('取得失敗', 'Fetch failed')};
    host.replaceChildren(table([t('銘柄', 'Asset'), t('毎日の確認結果', 'Daily check'),
      t('前回の差分', 'Last change')], Object.entries(assets).map(([symbol, row]) => {
      const update = row?.change;
      return [symbol, states[row?.state] ?? t('未確認', 'Unverified'),
        update && /^https:\/\/github\.com\//.test(update[0]) ? link(date(update[1]), update[0]) : '—'];
    })));
  }
  function officialKey(url) {
    const key = new URL(url);
    key.hash = '';
    for (const name of [...key.searchParams.keys()]) if (name.toLowerCase().startsWith('utm_')) key.searchParams.delete(name);
    key.searchParams.sort();
    key.pathname = key.pathname.replace(/\/$/, '') || '/';
    if (key.host === 'blog.ethereum.org') key.pathname = key.pathname.replace(/^\/en\//, '/');
    return key.href;
  }
  function collectOfficialItems(feed) {
    const source = officialIndex?.sources?.[feed.id];
    return (source?.items ?? []).flatMap(row => {
      let address;
      try { address = new URL(row.url); } catch { return []; }
      if (address.origin !== 'https://' + feed.host) return [];
      return [{...row, url:address.href, symbol:feed.asset, symbols:(row.symbols ?? []).filter(symbol => names.has(symbol)),
        category:row.category ?? feed.category, publisher:t(...feed.name), technical_log:row.technical_log ?? (feed.host === 'github.com'),
        headline:!english && row.title_ja ? row.title_ja : row.title}];
    });
  }
  function renderAssetNews(host, symbol) {
    const open = new Set([...host.querySelectorAll('details[open]')].map(item => item.dataset.group));
    const indexed = officialSources.flatMap(collectOfficialItems);
    const items = mergeAssetNews(symbol, news.items, indexed, officialKey);
    const main = items.filter(item => !item.technical_log);
    const releases = items.filter(item => item.technical_log);
    const all = link(t('全体のニュース', 'All market news'), '#news');
    all.onclick = () => {
      $('news-asset').value = $('news-category').value = $('news-date').value = '';
      filterNews();
    };
    const list = node('div', null, 'asset-headlines');
    host.replaceChildren(all, list);
    if (!main.length) list.append(node('p', t('この銘柄の編集記事・公式発表は未収録です。',
      'No editorial articles or official announcements are indexed for this asset.'), 'caption'));
    for (const item of main) {
      const card = node('article');
      card.dataset.newsSymbols = [item.symbol, ...(item.symbols ?? [])].filter(Boolean).join(' ');
      card.dataset.published = item.published_at;
      const metadata = [newsDate(item), item.publisher || (item.edited ? t('編集記事', 'Editorial') : ''),
        item.retrieved_at && Number.isFinite(Date.parse(item.retrieved_at)) ? t('取得 ', 'Retrieved ') + date(item.retrieved_at) : ''].filter(Boolean);
      card.append(node('p', metadata.join(' · '), 'caption'));
      const headline = node('h3');
      headline.append(link(item.edited ? t(...item.title) : item.headline, item.url));
      card.append(headline);
      if (item.change) card.append(node('p', t(...item.change)));
      if (item.why && !item.edited) card.append(node('p', t(...item.why)));
      list.append(card);
    }
    if (officialNewsDelayed()) {
      host.append(node('p', t('一部の公式ニュースに更新遅れがあります。', 'Some official news feeds are delayed.'), 'caption'));
    }
    if (releases.length) {
      const group = node('details', null, 'motion-panel');
      group.dataset.group = 'releases';
      group.open = open.has('releases');
      group.append(node('summary', t('技術リリース', 'Software releases') + ' · ' + releases.length));
      const entries = node('ul');
      for (const item of releases) {
        const entry = node('li');
        entry.append(link(item.edited ? t(...item.title) : item.headline, item.url), ' · ', date(item.published_at));
        entries.append(entry);
      }
      group.append(entries);
      host.append(group);
    }
    const comparison = node('div');
    topicComparison(comparison, symbol);
    if (comparison.childElementCount) {
      const group = node('details', null, 'motion-panel');
      group.dataset.group = 'quantum';
      group.open = open.has('quantum');
      group.append(node('summary', t('量子耐性比較', 'Post-quantum comparison')), comparison);
      host.append(group);
    }
  }
  function renderToday() {
    if ($('home').hidden) return;
    const now = Date.now();
    const items = featuredHeadlines(latestNews(), now).slice(0, 8);
    const list = $('today-news');
    list.replaceChildren();
    for (const item of items) {
      const symbols = item.symbol ? [item.symbol] : item.symbols ?? [];
      const who = symbols.map(symbol => (names.get(symbol) && !english ? names.get(symbol) + ' ' : '') + symbol).join(' / ');
      const label = item.edited ? t(...item.title) : item.headline;
      const headline = link('', item.url);
      headline.title = label;
      headline.append(node('span', label));
      const dateLabel = item.date_kind === 'reported' ? t('報道 ', 'Reported ') : '';
      const published = node('time', dateLabel + newsDate(item));
      published.dateTime = item.date_kind === 'date' ? item.published_at.slice(0,10) : item.published_at;
      const row = node('article', null, 'today-story');
      const heading = node('h3');
      heading.append(headline);
      row.append(node('div', who || item.publisher || t('市場全体', 'Market-wide'), 'today-asset'), published, heading);
      list.append(row);
    }
    const health = newsAvailability(officialIndex, officialIndexFailed);
    if (!items.length || !recentHeadlines(items, now).length || ['delayed','unavailable','retained','partial'].includes(health)) {
      list.append(node('p', newsUpdateNotice(health) ||
        t('直近24時間に発表時刻を確認できた記事はありません。', 'No stories with verified release times in the past 24 hours.'), 'today-empty'));
    }
  }
  function renderOfficialIndex(host, symbol) {
    const expanded = new Set([...host.querySelectorAll('details[open]')].map(item => item.dataset.group));
    host.replaceChildren();
    if (!officialIndex) {
      if (officialIndexFailed) host.append(node('p', t('公式発表を一時的に取得できません。', 'Official releases are temporarily unavailable.'), 'caption'));
      return;
    }
    const seen = new Set(news.items.filter(item => item.url).map(item => officialKey(item.url)));
    const collected = officialSources.filter(feed => !symbol || !feed.asset || feed.asset === symbol)
      .flatMap(collectOfficialItems).filter(item => {
        const key = officialKey(item.url);
        if (!concernsAsset(item, symbol) || seen.has(key)) return false;
        seen.add(key);
        return true;
      }).sort((a,b) => Date.parse(b.published_at) - Date.parse(a.published_at));
    if (!collected.length) return;
    const section = node('section', null, 'official-release-list');
    section.append(node('h2', t('配信元からの発表・解説', 'Source updates and explainers')));
    if (officialNewsDelayed()) section.append(node('p', t('公式発表の更新が遅れています。', 'Official releases are delayed.'), 'caption'));
    function releaseList(entries) {
      const list = node('ul');
      for (const item of entries) {
        const row = node('li');
        row.append(link(item.headline, item.url), node('small', (item.date_kind === 'date' ? item.published_at.slice(0,10) : date(item.published_at)) + ' · ' + item.publisher));
        list.append(row);
      }
      return list;
    }
    const announcements = collected.filter(item => !item.technical_log);
    const software = collected.filter(item => item.technical_log);
    if (announcements.length) section.append(releaseList(announcements.slice(0,8)));
    function moreReleases(entries, group, label) {
      if (!entries.length) return;
      const more = node('details', null, 'source-details');
      more.dataset.group = group;
      more.open = expanded.has(group);
      more.append(node('summary', label), releaseList(entries));
      section.append(more);
    }
    moreReleases(announcements.slice(8), 'more', t('その他の公式発表', 'More official releases'));
    moreReleases(software, 'software', t('開発リリース', 'Software releases'));
    host.append(section);
  }
  function renderNewsDiagnostics() {
    const diagnostics = $('news-operations-body');
    const historyOpen = diagnostics.querySelector('details')?.open;
    diagnostics.replaceChildren();
    if (!officialIndex) {
      diagnostics.append(node('p', t('監視記録を確認できません。', 'Monitoring records are unavailable.'), 'caption'));
      return;
    }
    if(officialIndexFailed)diagnostics.append(node('p',t('最新の配信元確認ができないため、保存済みの確認記録を表示しています。','The latest source check is unavailable. Saved monitoring records are shown.'),'caption'));
    const succeeded = officialSources.filter(feed => officialIndex.sources[feed.id]?.status === 'observed').length;
    diagnostics.append(node('p', t('ニュース取得に成功した配信元 ', 'News sources retrieved ') +
      succeeded + '/' + officialSources.length + ' · ' + t('最終確認 ', 'Last check ') + date(officialIndex.checked_at)));
    if (news.feed_state !== 'observed') diagnostics.append(node('p', t('市場スナップショットの金融庁RSSは未取得です。',
      'The market snapshot has no FSA RSS result.'), 'caption'));
    if (officialIndex.run?.requested_by === 'scheduled_market_recovery') diagnostics.append(node('p',
      t('市場の定刻起動からニュースの遅延を補完しました。', 'The scheduled market job recovered a delayed news refresh.'), 'caption'));
    if (officialIndex.run?.requested_by === 'freshness_watchdog') diagnostics.append(node('p',
      t('鮮度監視からニュースの遅延を補完しました。', 'The freshness monitor recovered a delayed news refresh.'), 'caption'));
    const scheduled = officialIndex.last_scheduled;
    if (scheduled?.trigger === 'schedule' && /^\d{1,20}$/.test(scheduled.run_id)) {
      diagnostics.append(link(t('最終定刻実行 ', 'Last scheduled run ') + date(scheduled.checked_at),
        'https://github.com/Mike05102/crypto-intelligence/actions/runs/' + scheduled.run_id),
        node('p', t('取得に成功した配信元 ', 'Feeds retrieved ') + (scheduled.retrieved?.join(' / ') || missing), 'caption'));
      if (Date.now() - Date.parse(scheduled.checked_at) > 2 * 3600000) diagnostics.append(node('p',
        t('直近の毎時定刻起動は未確認です。', 'Recent scheduled hourly runs are unverified.'), 'caption'));
    } else diagnostics.append(node('p', t('定刻実行は確認待ちです。', 'Scheduled execution has yet to be verified.'), 'caption'));
    if (officialIndex.scheduled_history?.length > 1) {
      const details = node('details');
      details.open = Boolean(historyOpen);
      details.append(node('summary', t('定刻実行履歴', 'Scheduled run history')));
      const runs = node('ul');
      for (const run of officialIndex.scheduled_history.slice(-12).reverse()) {
        if (!/^\d{1,20}$/.test(run.run_id)) continue;
        const item = node('li');
        item.append(link(date(run.checked_at), 'https://github.com/Mike05102/crypto-intelligence/actions/runs/' + run.run_id),
          ' · ', t('取得成功 ', 'Retrieved ') + (run.retrieved?.length ?? 0) +
          (run.source_count ? '/' + run.source_count : ''));
        runs.append(item);
      }
      details.append(runs);
      diagnostics.append(details);
    }
    diagnostics.append(node('h3', t('量子耐性の監視履歴', 'Post-quantum monitoring')));
    const quantum = node('div');
    diagnostics.append(quantum);
    renderQuantumDiagnostics(quantum);
    diagnostics.append(link(t('配信元別の監視記録（JSON）', 'Monitoring records by source (JSON)'),
      'https://raw.githubusercontent.com/Mike05102/crypto-intelligence/news-index/official-news.json'));
  }
  function loadOfficialIndex() {
    if (officialIndexRequest || Date.now() - officialIndexAttemptedAt < 300000) return;
    officialIndexAttemptedAt = Date.now();
    officialIndexRequest = (async () => {
      const valid=data=>data?.version===1&&data.sources&&typeof data.sources==='object'&&!Array.isArray(data.sources)
        &&Number.isFinite(Date.parse(data.checked_at))&&Date.parse(data.checked_at)<=Date.now();
      async function read(address, timeout){
        const controller=new AbortController();
        const timer=setTimeout(()=>controller.abort(),timeout);
        try{
          const response=await fetch(address,{signal:controller.signal,cache:'no-cache',credentials:'omit'});
          if(!response.ok)return null;
          return {body:await response.json(),header:response.headers.get('X-CI-News-Checked')};
        }catch{return null;}finally{clearTimeout(timer);}
      }
      const fresh=await read('/news/?format=index',12000);
      if(valid(fresh?.body)&&fresh.header===fresh.body.checked_at)return {data:fresh.body,saved:false};
      // Only a same-origin, already saved build receipt; not another upstream
      // attempt and never a claim that the latest index was fetched.
      if(officialIndex)return {data:officialIndex,saved:true};
      const saved=(await read('/news-index-saved.json',5000))?.body;
      if(saved?.version===1&&saved.state==='saved_observation'&&valid(saved.index)&&saved.checked_at===saved.index.checked_at)
        return {data:saved.index,saved:true};
      return null;
    })().then(result => {
      if (!result) throw Error('News index unavailable');
      const {data,saved}=result;
      const checkedAt = Date.parse(data.checked_at);
      if (officialIndex && checkedAt < Date.parse(officialIndex.checked_at)) {officialIndexFailed=true;return;}
      officialIndex = data;
      if (!saved && data.market?.price && !Array.isArray(data.market.price)) liveMarket = data.market;
      officialIndexFailed = saved;
    }).catch(() => { officialIndexFailed = true; }).finally(() => {
      officialIndexRequest = null;
      updateMarketFreshness();
      updateReadings?.();
      refreshMarketTable();
      refreshGainers();
      if ($('monitoring').open) renderNewsDiagnostics();
      if (!$('directory').hidden) showDirectory();
      renderToday();
      if (!$('news').hidden) renderNewsList();
      if (officialAssetHost?.isConnected) renderAssetNews(officialAssetHost, officialAssetHost.dataset.asset);
      if (officialProfileHost?.isConnected) renderOfficialIndex(officialProfileHost, officialProfileHost.dataset.asset);
      document.dispatchEvent(new Event('ci-market-observations'));
    });
  }
  function refreshVisibleNews() {
    if (document.hidden) return;
    if (!$('home').hidden || !$('news').hidden) loadNewsEdition();
    if (!$('home').hidden) {
      updateMarketFreshness();
      refreshGainers();
      renderToday();
    }
    if (!$('news').hidden) renderNewsList();
    if (!$('home').hidden || !$('directory').hidden || !$('news').hidden || !$('signals').hidden ||
        (!$('profiles').hidden && officialProfileHost?.isConnected) || (!$('about').hidden && $('monitoring').open)) {
      loadOfficialIndex();
    }
  }
  setInterval(refreshVisibleNews, 60000);
  document.addEventListener('visibilitychange', refreshVisibleNews);
  function publicationDay(value) {
    if (!value) return '';
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
    const timestamp = Date.parse(value);
    if (!Number.isFinite(timestamp)) return '';
    return jstDay(timestamp);
  }
  function latestNews() {
    const edition = editionItems();
    return edition ?? mergeAssetNews('', news.items, [], officialKey);
  }
  function editionItems() {
    const canonicalPreferred=publicEdition&&(!officialIndex||Date.parse(publicEdition.checked_at)>=Date.parse(officialIndex.checked_at));
    const published = canonicalPreferred ? publicEdition.edition : officialIndex?.edition;
    if (!Array.isArray(published)) return null;
    return published.map(article => ({...article, published_at:article.date, edited:true,
      date_kind:article.date_kind ?? (article.date.length === 10 ? 'date' : undefined), publisher:t(...article.publisher)}));
  }
  async function loadNewsEdition() {
    const now = Date.now();
    if (now - editionAttemptedAt < 300000) return;
    editionAttemptedAt = now;
    try {
      const response = await fetch('/news/?format=edition', {signal:AbortSignal.timeout(5000)});
      if (!response.ok) return;
      const edition = await response.json();
      const checked = Date.parse(edition?.checked_at);
      if (!Number.isFinite(checked) || checked > Date.now() || !Array.isArray(edition.edition)
          || (publicEdition && checked <= Date.parse(publicEdition.checked_at))) return;
      publicEdition = edition;
      renderToday();
      if (!$('news').hidden) renderNewsList();
    } catch {
      // Keep the last served edition or the local snapshot while the endpoint recovers.
    }
  }
  let newsDisplay;
  function renderNewsList() {
    const asset = $('news-asset').value;
    const category = $('news-category').value;
    const after = $('news-date').value;
    const health = newsAvailability(officialIndex, officialIndexFailed);
    const state = JSON.stringify([asset, category, after, officialIndex?.checked_at, publicEdition?.checked_at, health]);
    if (state === newsDisplay) return;
    newsDisplay = state;
    const entries = mergeAssetNews(asset, [...news.items, ...(editionItems() ?? [])], officialSources.flatMap(collectOfficialItems), officialKey)
      .filter(entry => (!category || entry.category === category) && (!after || publicationDay(entry.published_at) >= after));
    const recent = recentHeadlines(entries.filter(entry => !entry.technical_log), Date.now(), 72);
    const notice = $('news-status');
    notice.textContent = newsUpdateNotice(health) || ((!recent.length && !(asset || category || after))
      ? t('直近72時間に公表された時刻付きの新着は確認できていません。', 'No stories with a verified publication time in the past 72 hours were found.') : '');
    notice.hidden = !notice.textContent;
    renderNews($('news-list'), entries, t('条件に合うニュースはありません。', 'No news matches these filters.'));
  }
  topicComparison($('news-themes'), '');
  $('news-quantum-jump').hidden = !$('news-themes').childElementCount;
  $('news-quantum-jump').onclick = () => {
    $('news-themes').focus({preventScroll:true});
    $('news-themes').scrollIntoView({block:'start'});
  };
  function filterNews() {
    renderNewsList();
    if (!$('news').hidden) {
      loadOfficialIndex();
      loadNewsEdition();
    }
  }
  for (const id of ['news-asset', 'news-category', 'news-date']) $(id).addEventListener('input', filterNews);
  filterNews();
  const onchain = market.onchain;
  if (onchain?.status === 'observed') {
    const panel = $('onchain');
    panel.append(node('p', t('収録されたstaleブロック ', 'Recorded stale blocks ') + format.format(onchain.count)));
    panel.append(table([t('高さ', 'Height'), t('ブロックヘッダー記載時刻', 'Block header time')], onchain.recent.map(row => [
      format.format(row.height), date(row.header_time),
    ])));
    panel.append(node('p', t('取得 ', 'Retrieved ') + date(onchain.retrieved_at), 'caption'),
      link('bitcoin-data · CC0 1.0', onchain.source_url));
  } else {
    $('onchain').append(node('p', missing));
  }
  if (market.supply?.status === 'historical') {
    const supply = market.supply;
    const box = $('onchain');
    box.append(node('h3', t('BTC UTXO供給量', 'BTC UTXO supply')));
    box.append(node('p', format.format(supply.utxo_supply_btc) + ' BTC · ' + supply.observed_date + ' UTC'),
      node('p', t('対象UTXOの残高を集計した過去値。現在の流通量とは区別します。',
        'Historical balance of eligible UTXOs, distinct from current circulating supply.'), 'caption'),
      link('BitcoinVero / Kirill Kiselev · CC BY 4.0', supply.attribution));
  }
  const cap = market.capitalization;
  const etherSupply = market.ether_supply;
  const nativeNetworks = Object.values(market.network_activities ?? {})
    .filter(row => row.scope !== 'ethereum_token_transfers');
  if (nativeNetworks.length || cap || etherSupply) {
    const panel = node('section', null, 'motion-panel');
    panel.append(node('h2', t('ネットワーク観測', 'Network observations')));
    if (nativeNetworks.length) {
      panel.append(table([t('通貨', 'Asset'), t('観測終了', 'Period end'), t('活動アドレス', 'Active addresses'),
        t('取引数', 'Transactions'), t('出典', 'Sources')],
      nativeNetworks.map(activity => {
        const sources = node('span', null, 'operator-links');
        for (const source of activity.source_urls) {
          sources.append(link(market.sources[source].title, market.sources[source].attribution));
        }
        return [activity.chain ? activity.symbol + ' · ' + activity.chain : activity.symbol,
          date(activity.latest.time), format.format(activity.latest.active_addresses),
          format.format(activity.latest.transactions), sources];
      })));
    }
    if (cap) {
      panel.append(node('p', t('ETH 時価総額（米ドル） ', 'ETH market cap (USD) ') + '$' +
        format.format(cap.amount_usd) + ' · ' + date(cap.time)),
        link(t('時価総額の出典', 'Market-cap source'), cap.attribution));
    }
    if (etherSupply) {
      panel.append(node('p', t('ETH 流通供給量 ', 'ETH circulating supply ') +
        format.format(etherSupply.amount_eth) + ' ETH · ' + date(etherSupply.time)),
        link(t('供給量の定義・出典', 'Supply definition and source'), etherSupply.attribution));
    }
    panel.append(node('p', 'Source: CryptoKeyhole · CC BY 4.0', 'caption'));
    $('onchain').after(panel);
  }
  const samples = market.samples ?? {};
  for (const [symbol, sample] of Object.entries(samples)) {
    const panel = node('section', null, 'motion-panel');
    panel.append(node('h2', symbol === 'ETH'
      ? t('ETH 取引手数料サンプル', 'ETH transaction fee sample')
      : t('SOL オンチェーンUSD価格サンプル', 'SOL on-chain USD price sample')));
    if (sample.status === 'historical_sample') {
      panel.append(node('p', t('過去の抽出範囲。市場全体や現在の価格・ネットワーク利用を表しません。',
        'Historical sample. This does not represent the whole market, live prices or current network usage.'), 'caption'));
      if (symbol === 'ETH') {
        const row = sample.rows[0];
        panel.append(table([t('期間', 'Window'), t('取引', 'Transactions'), t('送信アドレス', 'Senders'),
          t('実行手数料（wei）', 'Execution fees (wei)')],
          [[date(row.date_from) + ' – ' + date(row.date_to), format.format(row.transactions),
            format.format(row.distinct_senders), row.execution_fee_wei]]));
      } else {
        panel.append(table([t('対象日', 'Bucket start'), t('参考価格（米ドル）', 'Reference price (USD)'),
          t('観測数', 'Observations'), t('算出方法', 'Method')],
          sample.rows.map(row => [date(row.bucket_start), format.format(row.usd_price),
            format.format(row.observations), row.price_method])));
      }
      panel.append(node('p', t('取得 ', 'Retrieved ') + date(sample.retrieved_at), 'caption'),
        link('Bit Primitive · CC BY 4.0', sample.source_url));
    } else {
      panel.append(node('p', missing));
    }
    $('onchain').after(panel);
  }
  const tokenActivity = market.token_activity ?? {};
  const fetMetrics = Object.entries(tokenActivity).filter(([metric]) => metric.startsWith('fet.'));
  if (fetMetrics.length) {
    const panel = node('section', null, 'motion-panel');
    panel.append(node('h2', t('Ethereum上のFETトークン観測', 'FET token observations on Ethereum')));
    const terms = {
      'fet.ActiveAddresses': t('活動アドレス', 'Active addresses'),
      'fet.TransferCount': t('移転イベント数', 'Transfer events'),
      'fet.CirculatingSupply': t('焼却先を除く供給量', 'Supply excluding burn addresses'),
    };
    panel.append(node('p', t('移転イベントは取引1件に複数含まれる場合があります。供給量には財務・権利確定用の保有を含みます。',
      'A transaction may contain several transfer events. Supply includes treasury and vesting balances.'), 'caption'));
    panel.append(table([t('指標', 'Metric'), t('値', 'Value'), t('UTC日足終了', 'UTC period end'), t('出典', 'Source')],
      fetMetrics.map(([metric, record]) => [terms[metric], format.format(record.value), date(record.time),
        link('CryptoKeyhole · CC BY 4.0', record.attribution)])));
    $('onchain').after(panel);
  }
  const arbSupply = tokenActivity['arb.CirculatingSupply'];
  if (arbSupply) {
    const panel = node('section', null, 'motion-panel');
    panel.append(node('h2', t('ARBの推定流通量', 'Estimated ARB circulating supply')),
      node('p', format.format(arbSupply.value) + ' ARB · ' + date(arbSupply.time)),
      node('p', t('財団の公表方式に従い、DAO金庫と未確定の割当分を除く参考値。',
        'Follows the Foundation methodology, excluding DAO treasury holdings and unvested allocations.'), 'caption'),
      link('CryptoKeyhole · CC BY 4.0', arbSupply.attribution));
    $('onchain').after(panel);
  }
  function renderProfiles(guides, mountPortraitMotion) {
    const biography = $('profile-list');
    for (const [symbol, guide] of Object.entries(guides)) {
      if (!names.has(symbol)) continue;
      const item = node('article', null, 'asset-guide');
      item.dataset.symbol = symbol;
      item.append(node('h2', symbol + (english ? '' : ' · ' + names.get(symbol))));
      const portrait = makePortrait(symbol);
      if (portrait) item.append(portrait);
      const [intro, ...paragraphs] = guide[t('ja', 'en')];
      item.append(node('p', intro));
      const background = node('details', null, 'source-details guide-background');
      background.append(node('summary', t('仕組み・用途・注意点', 'How it works, uses and risks')),
        ...paragraphs.map(paragraph => node('p', paragraph)),
        link(t('公式資料・出典（外部）', 'Official sources (external)'), guide.source));
      if (supplemental[symbol]) {
        background.append(' · ', link(t('国内業者が公開した取扱情報', 'Domestic operator’s product disclosure'),
          supplemental[symbol].source_url));
      }
      item.append(background);
      const operators = node('details', null, 'guide-operators');
      const reportedOperators = reported.get(symbol) ?? [];
      operators.append(node('summary', t('国内取扱情報', 'Domestic availability') + ' · ' + reportedOperators.length),
        node('p', t('確認済みの取引方式・廃止情報', 'Verified market types and delistings'), 'caption'),
        venueEvidence(symbol),
        node('p', t('金融庁登録への取扱記載 ', 'Handling reported to the FSA ') + registry.observed_at, 'caption'),
        operatorLinks(reportedOperators));
      item.append(operators);
      $('profile-list').append(item);
    }
    const list = node('ul', null, 'market-directory');
    for (const symbol of symbols) {
      const item = node('li');
      item.append(link(symbol + (english || !names.has(symbol) ? '' : ' · ' + names.get(symbol)),
        '#profiles/' + encodeURIComponent(symbol)));
      list.append(item);
    }
    $('profile-list').append(list);
    const guideSections = [...$('profile-list').querySelectorAll('.asset-guide')];
    function showProfile() {
      const raw = /^#profiles\/([A-Z0-9.%_-]+)$/.exec(location.hash)?.[1];
      const selected = symbols.find(symbol => encodeURIComponent(symbol) === raw);
      $('profile-asset').value = selected ?? '';
      biography.toggleAttribute('data-single', Boolean(selected));
      for (const guide of guideSections) guide.hidden = Boolean(selected && guide.dataset.symbol !== selected);
      const related = selected ? news.items.filter(entry => concernsAsset(entry, selected)) : [];
      const region = $('profile-news');
      renderNews(region, related, '');
      region.hidden = !selected;
      if (selected) {
        officialProfileHost = node('div');
        officialProfileHost.dataset.asset = selected;
        region.append(officialProfileHost);
        renderOfficialIndex(officialProfileHost, selected);
        loadOfficialIndex();
        if (related.length) region.prepend(node('h2', t('関連ニュース', 'Related news')));
        for (const migration of registry.migrations ?? []) {
          if (migration.previous !== selected && migration.current !== selected) continue;
          const notice = node('p', migration.previous === 'TON'
            ? t('同一ネイティブ通貨の名称変更 ', 'Rename of the same native asset ')
            : t('公式移行情報 ', 'Official migration information '));
          notice.append(document.createTextNode(migration.previous + ' → ' + migration.current + ' · '),
            link(t('公式資料・出典（外部）', 'Official sources (external)'), migration.official_url));
          region.append(notice);
        }
        if (!guides[selected]) region.append(node('p', t('通貨解説は編集中です。', 'The original guide is pending.')));
      }
    }
    $('profile-asset').addEventListener('change', () => {
      const symbol = $('profile-asset').value;
      location.hash = symbol ? 'profiles/' + encodeURIComponent(symbol) : 'profiles';
    });
    addEventListener('hashchange', showProfile);
    showProfile();
    mountPortraitMotion(biography);
  }
  let profilesRequested = false;
  let directoryRequested = false;
  let signalsRequested = false;
  const [assetViewLink, marketViewLink, compareViewLink] = $('analysis-views').children;
  $('analysis-views').setAttribute('aria-label', t('分析画面', 'Analysis views'));
  let marketRequested = false;
  let lastAnalysisView;
  function showAnalysisView() {
    const hash = location.hash;
    const view = hash === '#signals/market' ? 'market' : hash === '#signals/compare' ? 'compare' : 'asset';
    if (view === 'asset') assetViewLink.href = hash;
    const views = [
      ['asset', assetViewLink, $('asset-view')],
      ['market', marketViewLink, $('analysis-market')],
      ['compare', compareViewLink, $('asset-comparison')],
    ];
    for (const [id, anchor, section] of views) {
      section.hidden = id !== view;
      if (id === view) anchor.setAttribute('aria-current', 'page');
      else anchor.removeAttribute('aria-current');
    }
    if (view !== lastAnalysisView) window.scrollTo(0, 0);
    if (view === 'compare' && view !== lastAnalysisView) updateComparison();
    lastAnalysisView = view;
    return view;
  }
  const analysisUI = {node, table, link, t, date, format, pct, chartLabels, names, symbols, venues,
    $, missing, periodControl, loadHistory, priceReference:indicativePrice,
    currentTurnover:(symbol) => {
      const saved = market.rolling_turnover?.[symbol];
      const current = liveMarket?.volume?.[symbol];
      return current?.volume_usd_24h > 0 && (!saved || Date.parse(current.time) >= Date.parse(saved.time)) ? current : saved;
    },
    topicComparison,
    assetNews: (parent, symbol) => {
      officialAssetHost = node('div');
      officialAssetHost.dataset.asset = symbol;
      parent.append(officialAssetHost);
      renderAssetNews(officialAssetHost, symbol);
      loadOfficialIndex();
    }};
  $('monitoring').addEventListener('toggle', () => {
    if (!$('monitoring').open) return;
    renderNewsDiagnostics();
    loadOfficialIndex();
  });
  function activateDeferredSections() {
    refreshVisibleNews();
    if (!$('about').hidden) {
      renderOperatorCoverage();
      renderDataCoverage();
      if (location.hash === '#about/monitoring') {
        $('monitoring').open = true;
        $('monitoring').scrollIntoView({block:'start'});
      } else if (location.hash === '#about/onchain') {
        $('onchain-evidence').open = true;
        $('onchain-evidence').scrollIntoView({block:'start'});
      }
      if ($('monitoring').open) {
        renderNewsDiagnostics();
        loadOfficialIndex();
      }
    }
    if (!$('directory').hidden && !directoryRequested) {
      directoryRequested = true;
      showDirectory(true);
      Promise.all([getGuides(), import('./portrait-motion.mjs')]).then(([{guides}, motion]) => {
        guideNames = guides;
        portraitMotion = motion.mountPortraitMotion;
        directoryChoices();
        if (!$('directory').hidden) showDirectory(true);
      }).catch(() => {});
    }
    const analysisView = $('signals').hidden ? null : showAnalysisView();
    if (analysisView === 'market' && !marketRequested) {
      marketRequested = true;
      import('./signal-dashboard.mjs').then(({mountSignalDashboard}) =>
        mountSignalDashboard($('signal-lead'), market, analysisUI)).catch(() => {
          $('signal-lead').append(node('p', t('市場分析を読み込めませんでした。', 'Unable to load market analysis.')));
        });
    }
    if (analysisView === 'asset' && !signalsRequested) {
      signalsRequested = true;
      $('analysis-sections').setAttribute('aria-label', t('分析の切り替え', 'Analysis sections'));
      Promise.all([getGuides(), import('./asset-analysis.mjs')]).then(([source, view]) =>
        view.mountAssetAnalysis(market, {...analysisUI, guideNames:source.guides})).catch(() => {
          $('asset-analysis-panel').append(node('p', t('銘柄分析を読み込めませんでした。', 'Unable to load asset analysis.')));
        });
    }
    if (analysisView && !$('signal-methods').dataset.ready) {
      const methods = $('signal-methods');
      methods.dataset.ready = 'true';
      function loadMethods() {
        if (!methods.open) return;
        methods.removeEventListener('toggle', loadMethods);
        import('./signal-methods.mjs').then(({renderSignalMethods}) => {
          renderSignalMethods(market, {names, symbols, venues, t, date, chartLabels, format, node, table, missing, pct, link, $});
        }).catch(() => {
          $('rule-list').append(node('p', t('判定方法を読み込めませんでした。', 'Unable to load the methods.')));
        });
      }
      methods.addEventListener('toggle', loadMethods);
      loadMethods();
    }
    if (!$('profiles').hidden && !profilesRequested) {
      profilesRequested = true;
      Promise.all([getGuides(), import('./portrait-motion.mjs')]).then(([guide, motion]) => {
        renderProfiles(guide.guides, motion.mountPortraitMotion);
      }).catch(() => {
        $('profile-list').append(node('p', t('通貨紹介を読み込めませんでした。', 'Unable to load the asset gallery.')));
      });
    }
  }
  addEventListener('hashchange', activateDeferredSections);
  activateDeferredSections();
}

$('load').textContent = t('実データを読込中', 'Loading observations');
initialMarket.then(({market, tickers, direct}) => {
  render(market, tickers, direct);
  $('load').textContent = '';
}).catch(() => {
  $('load').classList.add('load-error');
  $('load').textContent = t('観測データを読み込めませんでした。', 'Observations could not be loaded.');
  showGainers([], false);
  $('gainers-note').textContent = t('市場データの取得に失敗しました。', 'Market data could not be loaded.');
});
