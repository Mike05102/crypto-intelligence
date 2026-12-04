import {compareIndices} from './compare.mjs';
import {DAY, pricePlot} from './price-chart.mjs';

const url = new URL(location.href);
let savedLanguage;
try { savedLanguage = localStorage.getItem('ci-language'); } catch {}
const requestedLanguage = url.searchParams.get('lang');
const english = (requestedLanguage === 'en' || requestedLanguage === 'ja' ? requestedLanguage
  : document.documentElement.lang === 'en' ? 'en' : savedLanguage) === 'en';
const t = (ja, en) => english ? en : ja;
const locale = t('ja-JP', 'en-US');
const $ = id => document.getElementById(id);
const missing = t('未収録', 'Unavailable');
const format = new Intl.NumberFormat(locale, {maximumSignificantDigits: 7});
const percent = new Intl.NumberFormat(locale, {style: 'percent', maximumFractionDigits: 2});
const jpy = value => value == null ? missing : '¥' + format.format(value);
const pct = value => value == null ? missing : percent.format(value);
const date = value => value ? new Date(value).toLocaleString(locale, {timeZone: 'Asia/Tokyo'}) + ' JST' : missing;

document.documentElement.lang = t('ja', 'en');
document.title = t('Crypto Intelligence | 国内暗号資産の市場分析', 'Crypto Intelligence | Japan crypto market research');
$('asset-guide-index').href = t('/assets/', '/en/assets/');
$('asset-guide-index').textContent = t('通貨解説一覧', 'Crypto asset guides');
for (const page of ['privacy', 'terms']) {
  $(page + '-page').href = t('/', '/en/') + page + '/';
}
for (const node of document.querySelectorAll('[data-ja]')) node.textContent = t(node.dataset.ja, node.dataset.en);
$('language').textContent = t('English', '日本語');
$('language').addEventListener('click', () => {
  const next = t('en', 'ja');
  try { localStorage.setItem('ci-language', next); } catch {}
  url.pathname = next === 'en' ? '/en/' : '/';
  url.searchParams.delete('lang');
  url.hash = location.hash;
  location.assign(url);
});

function node(tag, text, style) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (style) element.className = style;
  return element;
}

function link(text, href) {
  const anchor = node('a', text);
  anchor.href = href;
  return anchor;
}

const routes = {
  home: t('ホーム', 'Home'),
  directory: t('銘柄一覧', 'Markets'),
  signals: t('シグナル', 'Signals'),
  profiles: t('通貨紹介', 'Asset guide'),
  news: t('ニュース', 'News'),
  about: t('出典', 'Sources'),
};
for (const [id, title] of Object.entries(routes)) $('navigation').append(link(title, '#' + id));

function route() {
  const fragment = location.hash.slice(1).split('/')[0];
  const active = Object.hasOwn(routes, fragment) ? fragment : 'home';
  for (const id of Object.keys(routes)) $(id).hidden = id !== active;
  for (const anchor of $('navigation').children) {
    if (anchor.hash === '#' + active) anchor.setAttribute('aria-current', 'page');
    else anchor.removeAttribute('aria-current');
  }
}
route();
addEventListener('hashchange', route);

// The table and balance-column renderer follow GCFI web/world.mjs.
function table(headers, rows) {
  const wrapper = node('div', null, 'world-scroll');
  wrapper.tabIndex = 0;
  wrapper.setAttribute('aria-label', t('左右にスクロールできる表', 'Horizontally scrollable table'));
  const grid = node('table');
  const head = grid.createTHead().insertRow();
  for (const label of headers) {
    const cell = node('th', label);
    cell.scope = 'col';
    head.append(cell);
  }
  const body = grid.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().append(value instanceof Node ? value : String(value ?? missing));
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

function render(market) {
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
  const quotesBySymbol = Map.groupBy ? Map.groupBy(quotes, row => row.symbol) : new Map(symbols.map(symbol => [symbol, quotes.filter(row => row.symbol === symbol)]));
  const current = quotes.filter(row => row.status === 'fresh' && Date.now() - Date.parse(row.observed_at) <= 900000);
  const recent = Date.now() / 1000 - 86400;
  $('updated').textContent = t('取得処理終了 ', 'Build completed ') + date(market.built_at);
  const usdHistories = Object.entries(history).filter(([, series]) => series.currency === 'USD' && series.rows.length);
  const latestDays = usdHistories.map(([, series]) => series.rows.at(-1).end);
  const latest = latestDays.length ? Math.max(...latestDays) : null;
  const changesByDay = new Map();
  for (const [symbol, series] of usdHistories) {
    for (const [index, row] of series.rows.entries()) {
      const previous = series.rows[index - 1];
      if (!previous || row.end < latest - 2 * 86400 || row.end - previous.end !== 86400) continue;
      if (!changesByDay.has(row.end)) changesByDay.set(row.end, []);
      changesByDay.get(row.end).push({symbol, change: row.close / previous.close - 1});
    }
  }
  const [indexDay, comparable] = [...changesByDay].sort(([a, first], [b, second]) =>
    second.length - first.length || b - a)[0] ?? [null, []];
  $('map-date').textContent = indexDay
    ? t('対象日足終了 ', 'Close time ') + date(indexDay * 1000) + ' · ' +
      t('同一日で比較可能 ', 'Comparable on the same day ') + format.format(comparable.length)
    : missing;
  const ranked = comparable.sort((a, b) => b.change - a.change);
  function choose(symbol) {
    if (!Object.hasOwn(history, symbol) && !market.indicative_usd?.[symbol]) return;
    $('asset').value = symbol;
    chart();
    $('chart').scrollIntoView({block: 'start'});
  }
  const map = $('map');
  const mapList = $('map-missing');
  const latestRecovery = new Set(signals.events.filter(event => event.id === 'CI-S06' &&
    indexDay && event.time === indexDay).map(event => event.symbol));
  const capRows = ranked.flatMap(row => {
    const cap = row.symbol === 'FET' ? null : market.market_caps?.[row.symbol];
    const matched = cap?.recent?.find(observation => observation.end === indexDay);
    return matched?.amount_usd > 0 ? [{...row, cap: matched.amount_usd}] : [];
  }).sort((a, b) => b.cap - a.cap);
  const capBySymbol = new Map(capRows.map(row => [row.symbol, row.cap]));
  const majors = ['BTC', 'ETH', 'BNB', 'XRP', 'SOL', 'DOGE', 'ADA'];
  const comparableSymbols = new Set(ranked.map(row => row.symbol));
  const missingMajors = majors.filter(symbol => !capBySymbol.has(symbol));
  const majorStatus = $('map-major-status');
  if (missingMajors.length) {
    majorStatus.append(node('strong', t('主要銘柄の欠損', 'Missing major assets')));
    for (const symbol of missingMajors) {
      const entry = node('div', null, 'map-major-entry');
      entry.append(node('span', symbol + ' · ' + (comparableSymbols.has(symbol)
        ? t('同日の時価総額なし', 'No same-day market cap')
        : t('同日の騰落率なし', 'No same-day return'))));
      const series = history[symbol];
      const close = series?.currency === 'USD' ? series.rows.at(-1) : null;
      if (close) {
        const button = node('button');
        button.type = 'button';
        button.dataset.symbol = symbol;
        button.append(node('strong', t('直近日足 ', 'Latest daily close ') + '$' + format.format(close.close)),
          node('small', date(close.end * 1000) + ' · ' + t('価格履歴を表示', 'Open price history')));
        button.onclick = () => choose(symbol);
        entry.append(button);
      }
      majorStatus.append(entry);
    }
  }
  majorStatus.hidden = !missingMajors.length;
  function pickMap(row) {
    const selection = $('map-selection');
    const estimate = row.symbol === 'BTC' && market.market_caps.BTC?.estimated;
    const cap = capBySymbol.get(row.symbol);
    selection.replaceChildren(node('strong', row.symbol + ' · ' + pct(row.change)),
      node('p', indexDay ? date(indexDay * 1000) : missing),
      node('p', cap == null ? t('同日の時価総額は未収録。', 'Same-day market cap is unavailable.') :
        t('時価総額 ', 'Market cap ') + (estimate ? t('推計 ', 'estimate ') : '') + '$' + format.format(cap)));
    if (estimate) {
      selection.append(node('p', t('同じUTC日足の終値 × 累積実発行量。喪失したBTCを含む。',
        'Same UTC close × cumulative issuance, including lost BTC.'), 'caption'),
        link(t('発行量の出典', 'Issuance source'), market.market_caps.BTC.attribution),
        document.createTextNode(' · '), link(t('終値の出典', 'Closing price source'), market.market_caps.BTC.price_source));
    }
    const chartButton = node('button', t('価格履歴を表示', 'Show price history'));
    chartButton.type = 'button';
    chartButton.onclick = () => choose(row.symbol);
    selection.append(chartButton);
    selection.hidden = false;
  }
  function drawMap() {
    const recovery = $('map-mode').value === 'recovery';
    const selected = recovery ? capRows.filter(row => latestRecovery.has(row.symbol)) : capRows;
    const basis = selected[0]?.cap;
    map.replaceChildren();
    $('map-selection').hidden = true;
    mapList.replaceChildren();
    for (const row of selected) {
      const button = node('button');
      const diameter = 156 * Math.sqrt(row.cap / basis);
      if (diameter < 12) continue;
      button.style.setProperty('--diameter', diameter + 'px');
      button.style.setProperty('--tone', row.change < 0 ? 'var(--red)' : row.change > 0 ? 'var(--green)' : 'var(--cyan)');
      button.setAttribute('aria-label', row.symbol + ' · ' + pct(row.change));
      button.title = row.symbol + ' · ' + pct(row.change) + ' · $' + format.format(row.cap);
      const circle = node('span', null, 'map-circle');
      if (diameter >= 45) circle.append(node('b', row.symbol), node('small', pct(row.change)));
      button.append(circle);
      if (diameter < 45) button.append(node('b', row.symbol));
      if (row.symbol === 'BTC' && market.market_caps.BTC?.estimated) {
        button.append(node('small', t('時価総額は推計', 'Market-cap estimate')));
        button.title += t(' · 同日終値×累積発行量', ' · same-day close × issued supply');
      }
      button.dataset.symbol = row.symbol;
      button.addEventListener('click', () => pickMap(row));
      map.append(button);
    }
    if (!selected.length) map.append(node('p', recovery ? t('対象日に回復シグナルなし', 'No recovery detections on this date') : missing));
    const other = ranked.filter(row => (!recovery || latestRecovery.has(row.symbol)) &&
      (!capBySymbol.has(row.symbol) || (basis && 156 * Math.sqrt((capBySymbol.get(row.symbol) ?? 0) / basis) < 40)));
    $('map-coverage').textContent = t('同日の価格・時価総額が揃う銘柄に限定 ', 'Map limited to assets with same-day price and market cap ') +
      format.format(capRows.length) + ' / ' + format.format(ranked.length);
    for (const row of other) {
      const reason = capBySymbol.has(row.symbol) ? '' : t(' · 時価総額欠損', ' · market cap missing');
      const button = node('button', row.symbol + ' · ' + pct(row.change) + reason);
      button.addEventListener('click', () => pickMap(row));
      mapList.append(button);
    }
    $('map-other').hidden = !other.length;
  }
  $('map-mode').addEventListener('change', drawMap);
  drawMap();
  for (const [label, count, tone] of [
    [t('上昇銘柄', 'Advancing'), ranked.filter(row => row.change > 0).length, 'up'],
    [t('下落銘柄', 'Declining'), ranked.filter(row => row.change < 0).length, 'down'],
  ]) {
    const card = node('div');
    card.dataset.tone = tone;
    card.append(node('small', label), node('strong', ranked.length ? format.format(count) : missing));
    $('summary').append(card);
  }
  const important = $('important');
  const recoveryCount = latestRecovery.size;
  important.append(link(t('回復シグナル', 'Recovery signals') + ' · ' + recoveryCount, '#signals'),
    link(t('重要ニュース・上場イベント', 'Key news and listing events'), '#news'));
  if (market.dex_activity?.rows.length || market.holder_activity?.samples.length) {
    important.append(link(t('GRAMの現物DEX出来高・大口残高', 'GRAM spot DEX volume and large-address balances'),
      '#signals'));
  }
  if (!current.length) important.append(node('p', t('国内現物の実売価格と板は取得範囲外です。',
    'Domestic execution prices and order books are unavailable.'), 'caption'));
  for (const symbol of [...new Set([...Object.keys(history), ...Object.keys(market.indicative_usd ?? {})])].sort()) {
    const option = node('option', symbol);
    option.value = symbol;
    $('asset').append(option);
  }
  if (Object.hasOwn(history, 'BTC') || market.indicative_usd?.BTC) $('asset').value = 'BTC';
  const fullHistory = new Map();
  function loadHistory(symbol) {
    const entry = history[symbol];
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
  let chartDays = 90;
  let chartRevision = 0;
  async function chart() {
    const revision = ++chartRevision;
    const symbol = $('asset').value;
    const entry = history[symbol];
    const box = $('series');
    box.replaceChildren();
    if (symbol && market.indicative_usd?.[symbol] && entry) box.append(indicativePrice(symbol));
    if (!entry) {
      $('price-period').replaceChildren();
      if (symbol) box.append(indicativePrice(symbol));
      box.append(node('p', t('日足の価格履歴は未収録。', 'Daily price history is unavailable.'), 'caption'));
      return;
    }
    periodControl($('price-period'), chartDays, days => { chartDays = days; chart(); });
    let available = entry?.rows ?? [];
    if (chartDays > 90 && entry?.history_path) {
      box.append(node('p', t('価格履歴を取得中', 'Loading price history')));
      try { available = await loadHistory(symbol); }
      catch {
        if (revision === chartRevision) box.replaceChildren(node('p', t('全履歴を取得できませんでした。短い期間を選択できます。', 'Full history unavailable. Choose a shorter period.')));
        return;
      }
      if (revision !== chartRevision) return;
      box.replaceChildren();
      if (market.indicative_usd?.[symbol]) box.append(indicativePrice(symbol));
    }
    if (!available.length) { box.append(node('p', missing)); return; }
    const end = available.at(-1).end;
    const start = Math.max(available[0].end, end - (chartDays - 1) * DAY);
    const rows = available.filter(row => row.end >= start);
    const usd = entry.currency === 'USD';
    const title = usd ? t('日足終値（米ドル）', 'Daily close (USD)') : t('日足終値（円）', 'Daily close (JPY)');
    const value = usd ? number => '$' + format.format(number) : jpy;
    const last = rows.at(-1).close;
    box.append(node('h3', title), node('p', value(last), 'chart-price'),
      node('p', t('表示期間の騰落率 ', 'Return over displayed period ') +
        (rows.length > 1 ? pct(last / rows[0].close - 1) : missing), 'caption'));
    const plot = node('div', null, 'primary-price-plot');
    pricePlot(plot, [{rows: rows.map(row => ({end: row.end, value: row.close})), color:'var(--green)'}],
      {...chartLabels(title, entry.currency, value), start, end});
    box.append(plot);
    const traded = rows.filter(row => row.volume != null);
    const volumeTitle = t('日足出来高（暗号資産単位）', 'Daily volume (base units)');
    if (traded.length) {
      box.append(node('h3', volumeTitle));
      pricePlot(box, [{rows: traded.map(row => ({end: row.end, value: row.volume})), color:'var(--cyan)'}],
        {...chartLabels(volumeTitle, symbol, format.format), start, end, bars:true});
    }
    const turnover = market.rolling_turnover?.[symbol];
    if (turnover && !traded.length) box.append(node('p', t('直近24時間の現物出来高 ', 'Rolling 24-hour spot turnover ') +
      '$' + format.format(turnover.volume_usd_24h) + ' · ' +
      t('観測 ', 'Observed ') + date(turnover.time), 'caption'));
    else if (!traded.length) box.append(node('p', t('出来高は未収録。', 'Volume is unavailable.'), 'caption'));
    const reference = market.reference_jpy?.[symbol];
    const converted = reference?.rows.filter(row => row.end >= start && row.end <= end) ?? [];
    if (converted.length) {
      const heading = t('参考円換算（ECB公表日のみ）', 'Indicative JPY (ECB publication days only)');
      box.append(node('h3', heading));
      pricePlot(box, [{rows: converted.map(row => ({end: row.end, value: row.close})), color:'var(--cyan)'}],
        {...chartLabels(heading, 'JPY', jpy), start:converted[0].end, end:converted.at(-1).end});
      box.append(node('p', t('国内約定価格とは異なる参考値。USD終値 × JPY/EUR ÷ USD/EUR。為替の取得範囲内で表示。',
        'Informational conversion. USD close × JPY/EUR ÷ USD/EUR, limited to available FX dates.'), 'caption'),
        link(t('ECB為替出典（外部）', 'ECB reference rates (external)'), reference.source_urls[1]));
      if (market.reference_fx_path) box.append(document.createTextNode(' · '),
        link(t('換算に使用した為替レート', 'FX observations used'), new URL(market.reference_fx_path, import.meta.url)));
    }
    if (entry.history_path) {
      box.append(link(t('全日足（JSON、', 'Full daily series (JSON, ') + format.format(entry.row_count) +
        t('本）', ' rows)'), new URL(entry.history_path, import.meta.url)), document.createTextNode(' · '));
    }
    if (entry.attribution) box.append(link((entry.publisher ?? 'Maketo') + ' · CC BY 4.0', entry.attribution), document.createTextNode(' · '));
    box.append(link(t('日足API', 'Daily API'), entry.source_url), node('p', t('取得 ', 'Retrieved ') + date(entry.retrieved_at), 'caption'));
  }
  $('asset').addEventListener('change', chart);
  chart();

  const references = market.reference_jpy ?? {};
  const referenceFor = symbol => references[symbol]?.rows.at(-1);
  function indicativePrice(symbol) {
    const quote = market.indicative_usd?.[symbol];
    if (!quote) return missing;
    const item = node('span', null, 'operator-links');
    item.append(node('strong', '$' + format.format(quote.amount_usd)),
      node('small', date(quote.time) + ' · ' + t('参考USD中央値 ', 'Indicative USD median ') +
        t('参加市場 ', 'Venues ') + quote.venues),
      ...(quote.source_url.endsWith('/assets.json') ? [node('small',
        t('銘柄別スナップショット', 'Asset-specific snapshot'))] : []),
      link('CoinSpectrum · CC BY 4.0', market.sources[quote.source_url]?.attribution ?? quote.source_url));
    const turnover = market.rolling_turnover?.[symbol];
    if (turnover && !history[symbol]) item.append(node('small',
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
  selectOptions($('operator'), registry.operators.map(operator => [operator.id, operator.name]),
    t('すべての業者', 'All operators'));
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
    const selected = [...compared].filter(symbol => history[symbol]);
    let records = history;
    if (compareDays > 90 && selected.length) {
      $('comparison-chart').replaceChildren(node('p', t('比較用の日足を取得中', 'Loading price histories')));
      const results = await Promise.allSettled(selected.map(loadHistory));
      if (revision !== compareRevision) return;
      records = Object.fromEntries(selected.map((symbol, index) => [symbol, {...history[symbol],
        rows:results[index].status === 'fulfilled' ? results[index].value : history[symbol].rows}]));
    }
    const indexed = $('compare-scale').value === 'indexed';
    const title = indexed ? t('USD指数比較', 'Rebased USD comparison') : t('USD価格比較', 'USD price comparison');
    const usd = number => '$' + format.format(number);
    compareIndices($('comparison-chart'), selected, records, indexDay, compareDays, indexed, {
      ...chartLabels(title, indexed ? t('初日=100', 'First day = 100') : 'USD', indexed ? format.format : usd), usd,
      note: indexed ? t('初日を100に換算。初日の価格がない銘柄は対象外。タップで実際のUSD終値も表示。',
        'Rebased to 100 on the first day. Assets without that close are omitted. Tap to see the actual USD close too.')
        : t('同じ縦軸でUSD終値を比較。欠測日は線を切断。', 'USD closes share one vertical scale. Lines break on missing days.'),
      missing,
    });
  }
  function marketCap(symbol) {
    const record = market.market_caps?.[symbol];
    if (!record) return missing;
    const box = node('span', null, 'operator-links');
    box.append(node('span', (record.estimated ? t('推計 ', 'Est. ') : '') + '$' + format.format(record.amount_usd)),
      ...(symbol === 'FET' ? [node('small', t('Ethereum上の対象残高を基準', 'Based on measured Ethereum balances'))] : []),
      node('small', date(record.time)),
      link(t('CryptoKeyhole 出典', 'CryptoKeyhole source'), record.attribution));
    if (record.estimated) box.append(link(t('終値の出典', 'Closing price source'), record.price_source));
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
  const availableModes = notice => cutoffPassed(notice)
    ? notice.modes?.filter(mode => notice.ending_modes && !notice.ending_modes.includes(mode))
    : notice.modes;
  function venueEvidence(symbol) {
    const entries = (registry.venue_notices ?? []).filter(notice => notice.symbol === symbol);
    if (!entries.length) return t('未確認', 'Unverified');
    const evidence = node('span', null, 'operator-links');
    for (const notice of entries) {
      const name = registry.operators.find(operator => operator.id === notice.operator_id)?.name;
      const labels = {
        dealer: t('販売所', 'Dealer'), order_book: t('現物板取引', 'Spot order book'),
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
        custody_only: t('保管・送金のみ', 'Custody and withdrawal only'),
        web_exchange_paused: t('WEB両替を一時停止', 'Online exchange temporarily paused'),
        cutoff_passed: t('売買停止予定時刻を経過・実施未確認', 'Scheduled trading cutoff passed; pending confirmation'),
      };
      const passed = cutoffPassed(notice);
      const modes = availableModes(notice);
      const hasModes = Boolean(modes?.length);
      const review = notice.date && modes ? t('公式表 ', 'Official table ') + notice.date
        : notice.date ?? notice.reviewed_at;
      const state = hasModes ? modes.map(mode => labels[mode]).join(' / ') : states[passed ? 'cutoff_passed' : notice.state];
      evidence.append(link([name, notice.service, state, review].filter(Boolean).join(' · '),
        passed && !hasModes ? notice.schedule_source_url : notice.source_url));
      if (hasModes && notice.institutional_only) {
        evidence.append(link(t('法人対象・個人対象外', 'Institutional clients only'), notice.eligibility_source_url));
      }
      if (hasModes && notice.limit_order_only_source) {
        evidence.append(link(t('指値のみ・価格制限あり・成行とAPIを停止',
          'Limit orders within a price band; market orders and API suspended'), notice.limit_order_only_source));
      }
      if (hasModes && notice.restricted) {
        evidence.append(node('small', t('既存口座のみ・日本円入金終了', 'Existing accounts only; JPY deposits closed')));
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
    const selected = registry.operators.find(row => row.id === $('operator').value);
    const reference = registry.source_url;
    coverage.replaceChildren();
    if (!selected) {
      const listed = new Set((registry.venue_notices ?? []).filter(row => !row.institutional_only && availableModes(row)?.length)
        .map(row => row.operator_id));
      coverage.append(t('公式資料で現物取引方式を確認した業者 ', 'Operators with publicly documented spot trading '),
        `${listed.size} / ${registry.operators.length} · `, link(t('金融庁の登録資料', 'FSA registry'), reference));
      return;
    }
    if (selected.historical_notice && !Object.keys(selected.assets).length) {
      const notice = selected.historical_notice;
      const label = notice.kind === 'service_ended' ? t('旧取引所の終了告知 ', 'Former exchange closure notice ')
        : t('日本事業の停止発表 ', 'Japan operations halt announcement ');
      coverage.append(t('金融庁資料の取扱記載なし。 ', 'No assets listed in the FSA registry. '),
        link(label + (notice.event_date ?? notice.published_date), notice.source_url));
      return;
    }
    const listed = (registry.venue_notices ?? []).filter(row => row.operator_id === selected.id && availableModes(row)?.length);
    const institutional = listed.length > 0 && listed.every(row => row.institutional_only);
    const count = new Set(listed.map(row => row.symbol)).size;
    coverage.append(t('公式資料で取引方式を照合 ', 'Trading modes checked against official disclosures '),
      `${count} · `, t('金融庁への取扱記載 ', 'Assets reported to the FSA '), `${Object.keys(selected.assets).length}`);
    if (institutional) coverage.append(' · ', t('法人対象・個人対象外', 'Institutional clients only'));
  }
  let guideNames = {};
  let guidesRequest;
  const getGuides = () => guidesRequest ??= import('./guides.mjs');
  function search() {
    const term = $('search').value.trim().toLowerCase();
    const operator = $('operator').value;
    const rows = symbols.filter(symbol => (symbol + ' ' + (names.get(symbol) ?? '') + ' ' + (guideNames[symbol]?.name ?? '')).toLowerCase().includes(term) &&
      (!operator || reported.get(symbol)?.some(venue => venue.id === operator) || supplemental[symbol]?.operator_id === operator));
    if ($('market-sort').value === 'venues') {
      rows.sort((a, b) => (reported.get(b)?.length ?? 0) - (reported.get(a)?.length ?? 0) || a.localeCompare(b));
    }
    $('quotes').replaceChildren(table([
      t('銘柄', 'Asset'), t('取扱記載の業者', 'Reported operators'), t('国内現物価格', 'Domestic spot price'),
      t('参考価格', 'Indicative price'), t('時価総額（USD）', 'Market cap (USD)'), t('購入可否・取引方式', 'Availability and market type'), t('比較', 'Compare'),
    ], rows.map(symbol => {
      const reference = referenceFor(symbol);
      const checkbox = node('input');
      checkbox.type = 'checkbox';
      checkbox.setAttribute('aria-label', t(symbol + 'を比較', 'Compare ' + symbol));
      checkbox.checked = compared.has(symbol);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) compared.add(symbol);
        else compared.delete(symbol);
        compare();
      });
      const domestic = quotesBySymbol.get(symbol)?.find(quote => current.includes(quote));
      return [link(symbol, '#profiles/' + encodeURIComponent(symbol)),
        operatorLinks(reported.get(symbol) ?? []), jpy(domestic?.price),
        reference ? jpy(reference.close) + ' · ' + reference.day : indicativePrice(symbol), marketCap(symbol), venueEvidence(symbol), checkbox];
    })));
  }
  $('search').addEventListener('input', search);
  $('operator').addEventListener('change', () => { search(); renderOperatorCoverage(); });
  $('market-sort').addEventListener('change', search);
  const news = market.news ?? {feed_state: 'unavailable', items: []};
  const highlights = news.items.filter(entry => !entry.technical_log && entry.symbol).slice(0, 3);
  for (const item of highlights) {
    important.append(link(item.symbol + ' · ' + item.title[english ? 1 : 0], '#news'));
  }
  const choices = symbols.map(symbol => [symbol, symbol]);
  selectOptions($('news-asset'), choices, t('すべての通貨・市場全体', 'All assets and market-wide'));
  selectOptions($('profile-asset'), choices, t('すべての通貨', 'All assets'));
  $('news-status').textContent = news.feed_state === 'observed'
    ? t('金融庁RSS取得 ', 'FSA feed retrieved ') + date(news.retrieved_at)
    : t('金融庁RSSは現在取得できません。', 'The FSA feed is unavailable.');
  const concernsAsset = (entry, symbol) => entry.symbol === symbol || (entry.symbols ?? []).includes(symbol);
  function newsCards(parent, entries, empty) {
    parent.replaceChildren();
    for (const entry of entries) {
      const card = node('article', null, 'motion-panel news-note');
      const display = values => values[english ? 1 : 0];
      const states = {
        published: t('公表済み', 'Published'),
        resolved: t('復旧を公表', 'Resolution announced'),
        scheduled: entry.event_at && Date.parse(entry.event_at) <= Date.now()
          ? t('予定時刻を経過・実施未確認', 'Scheduled time passed; pending confirmation') : t('予定', 'Scheduled'),
        pre_activation_review: t('有効化前の再検証・新日程未確認', 'Pre-activation re-verification; new date unconfirmed'),
      };
      card.append(node('h2', display(entry.title)));
      card.append(node('p', [
        entry.symbol ?? entry.symbols?.join(' / ') ?? t('市場全体', 'Market-wide'),
        states[entry.state] ?? missing,
        (entry.date_kind === 'observed' ? t('差分確認 ', 'Change observed ') : t('公表 ', 'Published ')) + (/^\d{4}-\d{2}-\d{2}$/.test(entry.published_at) ? entry.published_at : date(entry.published_at)),
        t('発生日 ', 'Event date ') + (entry.event_at ? date(entry.event_at) : entry.event_date ?? missing),
        t('確認・取得 ', 'Reviewed or retrieved ') + (entry.reviewed_at ?? date(entry.retrieved_at)),
      ].join(' · '), 'caption'));
      for (const [title, text] of [[t('変更点', 'What changed'), entry.change], [t('重要な理由', 'Why it matters'), entry.why]]) {
        card.append(node('h3', title), node('p', display(text)));
      }
      card.append(node('h3', t('次の確認点', 'What to check next')), node('p', display(entry.next)),
        link(t('公式資料・出典（外部）', 'Official sources (external)'), entry.url));
      if (entry.related) card.append(document.createTextNode(' · '), link('XLS-66', entry.related));
      if (entry.amendments) card.append(document.createTextNode(' · '),
        link(t('公式改正一覧（外部）', 'Official amendments (external)'), entry.amendments));
      parent.append(card);
    }
    if (!entries.length) parent.append(node('p', empty, 'caption'));
  }
  function renderNews(parent, entries, empty) {
    newsCards(parent, entries.filter(entry => !entry.technical_log), empty);
    const logs = entries.filter(entry => entry.technical_log);
    if (!logs.length) return;
    const section = node('details', null, 'motion-panel');
    section.append(node('summary', t('技術更新ログ', 'Software release log') + ' · ' + logs.length));
    const list = node('ul');
    for (const entry of logs) {
      const item = node('li');
      item.append(link(entry.title[english ? 1 : 0], entry.url), node('small', ' · ' + (/^\d{4}-\d{2}-\d{2}$/.test(entry.published_at) ? entry.published_at : date(entry.published_at))));
      list.append(item);
    }
    section.append(list);
    parent.append(section);
  }
  function filterNews() {
    const asset = $('news-asset').value;
    const category = $('news-category').value;
    const after = $('news-date').value;
    const selected = news.items.filter(entry => (!asset || concernsAsset(entry, asset)) &&
      (!category || entry.category === category) &&
      (!after || (entry.published_at && entry.published_at.slice(0, 10) >= after)));
    renderNews($('news-list'), selected, t('登録済みニュースに該当する項目はありません。', 'No indexed news matches the filters.'));
  }
  for (const id of ['news-asset', 'news-category', 'news-date']) $(id).addEventListener('input', filterNews);
  filterNews();
  const signalLead = $('signal-lead');
  const outcomeLabel = t('検出後の24時間騰落率', '24-hour return after detection');
  const outcome24 = event => event.outcomes?.find(outcome => outcome.hours === 24);
  const outcomeValue = event => {
    const outcome = outcome24(event);
    if (!outcome) return missing;
    const value = node('span', null, 'operator-links');
    value.append(node('strong', pct(outcome.change)),
      node('small', date(outcome.start * 1000) + ' → ' + date(outcome.end * 1000)));
    return value;
  };
  const networks = Object.values(market.network_activities ??
    (market.network_activity ? {ETH: market.network_activity} : {}));
  const nativeNetworks = networks.filter(row => row.scope !== 'ethereum_token_transfers');
  const tokenNetworks = networks.filter(row => row.scope === 'ethereum_token_transfers');
  const poolVolume = market.dex_activity;
  const holderActivity = market.holder_activity;
  const featuredRules = [
    ['CI-S06', t('回復初動', 'Recovery signals')],
    ['CI-S01', t('現物DEX出来高', 'Spot DEX volume')],
    ['CI-S02', t('大口アドレス残高', 'Large address balances')],
    ['CI-S08', t('現物上場', 'Spot listings')],
    ['CI-S03', t('ネットワーク利用', 'Network activity')],
  ];
  for (const [rule, label] of featuredRules) {
    if (!signals.evaluated.includes(rule)) continue;
    const events = signals.events.filter(event => event.id === rule);
    const last = events.at(-1);
    const count = signals.performance[rule].find(row => row.hours === 24)?.count ?? 0;
    const article = node('article', null, 'motion-panel');
    article.append(node('h2', label));
    if (last) {
      article.append(node('p', (names.get(last.symbol) ?? last.symbol) + ' · ' + last.symbol + ' · ' +
        (last.time >= recent ? t('直近観測 ', 'Recent observation ') : t('過去観測 ', 'Historical observation ')) +
        date(last.time * 1000)));
      if (rule === 'CI-S06') article.append(node('p',
        t('30日高値からの前日下落 ', 'Prior drawdown from 30-day high ') + pct(last.values.drawdown) +
        ' · ' + t('終値 / 7日高値 ', 'Close / 7-day high ') +
        '$' + format.format(last.values.close) + ' / $' + format.format(last.values.trigger)));
      if (rule === 'CI-S08' && last.values.observed_change != null) article.append(node('p',
        t('上場日前後のUSD終値変化 ', 'USD close change around listing ') + pct(last.values.observed_change)));
      if (outcome24(last)) article.append(node('p', outcomeLabel + ' ' + pct(outcome24(last).change)));
    } else article.append(node('p', t('対象データを観測。条件を満たす検出0件。', 'Source observed. Zero qualifying detections.')));
    if (rule === 'CI-S03' && nativeNetworks.length) {
      const summary = node('ul', null, 'network-observations');
      for (const {symbol, latest, latest_ratios: ratios} of nativeNetworks) {
        const ratio = metric => ratios ? ' (' + format.format(ratios[metric]) + '×)' : '';
        summary.append(node('li', symbol + ' · ' + axisDay.format(new Date(latest.time)) + ' UTC · ' +
          t('取引 ', 'Transactions ') + format.format(latest.transactions) + ratio('transactions') + ' · ' +
          t('アドレス ', 'Addresses ') + format.format(latest.active_addresses) + ratio('active_addresses')));
      }
      article.append(summary, node('small',
        t('直前30日中央値の1.5倍以上が両指標に必要。各チェーン内で比較。',
          'Both metrics must reach 1.5× their preceding 30-day medians. Each chain is compared with its own history.')));
      if (tokenNetworks.length) article.append(node('p', t('Ethereum上のトークン移転を観測 ', 'Ethereum token transfer observations ') +
        format.format(tokenNetworks.length)));

    }
    if (rule === 'CI-S01' && poolVolume?.rows.length) {
      const latest = poolVolume.rows.at(-1);
      article.append(node('p', poolVolume.pair + ' · ' + poolVolume.venue + ' · ' +
        format.format(latest.volume) + ' USDT', 'caption'));
      article.append(node('small', t('観測終了 ', 'Period end ') + date(latest.end * 1000)));
    }
    if (rule === 'CI-S02' && holderActivity?.samples.length) {
      const latest = holderActivity.samples.at(-1);
      article.append(node('p', 'GRAM · ' + t('固定20アドレスの7日変化 ', 'Seven-day change across 20 addresses ') +
        pct(latest.current_balance / latest.previous_balance - 1)));
      article.append(node('small', t('観測終了 ', 'Period end ') + date(latest.observed_at)));
    }
    article.append(node('small', t('24時間後の価格検証 ', '24-hour outcomes ') + format.format(count)));
    signalLead.append(article);
  }
  const archive = market.reference_archive;
  if (archive?.slots) {
    const note = node('p', null, 'caption');
    note.append(t('6時間ごとのUSD参考中央値の保存 ', 'Six-hour USD reference snapshots ') +
      format.format(archive.slots) + ' · ' + t('最終観測 ', 'Latest ') + date(archive.latest) + ' · ',
      link('CoinSpectrum · CC BY 4.0', market.sources[archive.source_url].attribution));
    signalLead.after(note);
  }
  const bookCount = market.spreads?.compared.length ?? 0;
  const gaps = {
    'CI-S01': t('連続21日の出来高と終値', '21 consecutive daily observations of volume and close'),
    'CI-S02': t('同じ大口アドレス群の7日間の残高', 'Seven-day balances for a fixed holder cohort'),
    'CI-S04': t('同種5銘柄以上の比較可能な利用実績と時価総額', 'Comparable usage and market caps for at least five peers'),
    'CI-S05': t('公表時刻付き放出予定と流通量', 'Timestamped release schedules and circulating supply'),
    'CI-S07': t('複数国内取引所の時刻・数量・手数料付き板', 'Synchronized domestic order books with size and fees'),
  };
  if (signals.coverage) {
    const picker = $('signal-asset');
    const detail = $('signal-asset-detail');
    for (const symbol of symbols) {
      const option = node('option', symbol + ' · ' + (names.get(symbol) ?? symbol));
      option.value = symbol;
      picker.append(option);
    }
    picker.value = symbols.includes('BTC') ? 'BTC' : symbols[0];
    function measurement(id, value) {
      const f = format.format;
      switch (id) {
        case 'CI-S01': return t('直前中央値比 ', 'Volume vs prior median ') + f(value.volume_ratio) + '× · ' +
          t('終値変化 ', 'Close change ') + pct(value.close_change);
        case 'CI-S02': return t('7日残高変化 ', '7-day balance change ') + pct(value.increase) + ' · ' +
          f(value.previous_balance) + ' → ' + f(value.current_balance);
        case 'CI-S03': return t('活動アドレス ', 'Active addresses ') + f(value.active_addresses) + '× · ' +
          (value.scope === 'ethereum_token_transfers' ? t('移転イベント ', 'Transfer events ') : t('取引件数 ', 'Transactions ')) + f(value.transactions) + '×';
        case 'CI-S04': return t('1アドレス当たり時価評価 ', 'Valuation per active address ') + '$' + f(value.multiple) +
          ' · ' + t('比較群の中央値 ', 'Peer median ') + '$' + f(value.peer_median);
        case 'CI-S05': return t('公表流通量に対する予定割合 ', 'Scheduled share of published supply ') + pct(value.ratio);
        case 'CI-S06': return t('前日下落率 ', 'Prior drawdown ') + pct(value.drawdown) + ' · ' +
          t('終値 / 判定水準 ', 'Close / trigger level ') + f(value.close) + ' / ' + f(value.trigger);
        case 'CI-S07': return t('手数料後価格差 ', 'Net spread ') + pct(value.net_spread) + ' · ' +
          t('数量 ', 'Quantity ') + f(value.quantity);
        case 'CI-S08': return [value.listing_day ? value.listing_day + ' JST' : date(value.listing_time * 1000),
          value.operator, value.observed_change != null ? pct(value.observed_change) : null].filter(Boolean).join(' · ');
      }
    }
    function renderAssetSignals() {
      const content = document.createDocumentFragment();
      for (const [id, [ja, en, ruleJa, ruleEn]] of Object.entries(signals.rules)) {
        const row = signals.coverage[id][picker.value];
        const status = !row ? t('未判定', 'No usable input') : row.matched
          ? t('最新観測で検出', 'Detected in latest observation')
          : t('最新観測では未検出', 'No detection in latest observation');
        const item = node('details', null, 'asset-signal-result');
        const title = node('summary');
        title.append(node('strong', id + ' · ' + t(ja, en)), node('span', status));
        item.append(title, node('p', t(ruleJa, ruleEn)));
        if (row) {
          const sample = row.performance_24h;
          item.append(node('p', measurement(id, row.values)), node('p',
            t('観測期間 ', 'Observation period ') + date(row.first * 1000) + ' → ' + date(row.latest * 1000) +
            ' · ' + t('判定 ', 'Checks ') + format.format(row.checks) +
            ' · ' + t('検出 ', 'Detections ') + format.format(row.matches), 'caption'));
          if (row.last_detection) item.append(node('p', t('最終検出 ', 'Last detection ') +
            date(row.last_detection * 1000), 'caption'));
          const history = t('24時間後の検証標本 ', '24-hour outcomes ') + format.format(sample.count);
          item.append(node('p', sample.count ? history + ' · ' +
            t('中央値 ', 'Median ') + pct(sample.median) + ' · ' + t('上昇率 ', 'Positive share ') +
            pct(sample.up_probability) + ' · ' + t('最大下落 ', 'Maximum adverse ') + pct(sample.max_adverse)
            : history, 'caption'));
          const source = market.sources[row.sources[0]];
          if (source) item.append(link(source.publisher + ' · ' + source.license, source.attribution ?? row.sources[0]));
        } else if (gaps[id]) item.append(node('p', t('必要な入力 ', 'Required input ') + gaps[id], 'caption'));
        content.append(item);
      }
      detail.replaceChildren(content);
    }
    picker.addEventListener('change', renderAssetSignals);
    renderAssetSignals();
    $('signal-coverage').hidden = false;
  }
  for (const [id, [ja, en, ruleJa, ruleEn]] of Object.entries(signals.rules)) {
    const details = node('details', null, 'motion-panel');
    details.append(node('summary', id + ' · ' + t(ja, en)), node('p', t(ruleJa, ruleEn)));
    if (id === 'CI-S01' && Object.keys(market.rolling_turnover ?? {}).length) {
      const turnover = Object.entries(market.rolling_turnover).sort((a, b) =>
        b[1].volume_usd_24h - a[1].volume_usd_24h);
      const headline = t('複数市場の直近24時間出来高', 'Rolling 24-hour turnover across markets');
      const browse = node('details');
      browse.append(node('summary', t('観測をすべて表示 ', 'Show all observations ') + turnover.length),
        table([t('銘柄', 'Asset'), t('参考USD出来高', 'USD turnover'), t('市場数', 'Venues'), t('観測', 'Observed')],
          turnover.map(([symbol, row]) => [symbol, '$' + format.format(row.volume_usd_24h), row.venues, date(row.time)])));
      details.append(node('h3', headline), node('p',
        t('価格中央値の算出範囲内の現物市場を提供元が集計。対象市場は銘柄ごとに異なります。参考値は日時を固定して保存し、急増判定には同時刻帯の直前20日が必要です。',
          'The publisher totals spot venues within its price filter. Venue coverage varies by asset. Each UTC-day check needs 20 preceding observations from the same time window.'),
        'caption'), node('p', t('保存済み6時間枠 ', 'Six-hour snapshots retained ') +
          (market.turnover_archive?.slots ?? 0), 'caption'),
        link('CoinSpectrum · CC BY 4.0', market.sources[turnover[0][1].source_url].attribution), browse);
    }
    if (id === 'CI-S01' && poolVolume?.rows.length) {
      const rows = poolVolume.rows;
      const latest = rows.at(-1);
      const title = t('GRAM/USDT 日足出来高', 'GRAM/USDT daily volume');
      details.append(node('h3', title), node('p', poolVolume.venue + ' · ' +
        format.format(latest.volume) + ' USDT · ' + date(latest.end * 1000)));
      details.append(node('p', t('STON.fi v2の単一プールの現物約定。終値はUTC基準で最後に約定があった1分間の出来高加重価格。事後成績は公表後最初のUTC日足から、別系列のTON/USD終値で検証。',
        'Uses spot fills in one STON.fi v2 pool. The close is the VWAP of the last active UTC minute. Forward returns use separate TON/USD closes, beginning at the first UTC close after publication.'), 'caption'));
      details.append(node('p', t('プールはpTON v2でネイティブGRAMを扱います。国内のGRAM取扱いはbitFlyerの販売所で確認しています。プールの約定価格と出来高はSTON.fiの観測値です。',
        'The pool handles native GRAM through pTON v2. bitFlyer confirms domestic GRAM availability on its dealer service. The trades and volume shown are from STON.fi.'), 'caption'),
        link(t('bitFlyerのGRAM取扱案内', 'bitFlyer GRAM trading information'), 'https://bitflyer.com/ja-jp/gram-chart'));
      const start = rows[0].end;
      const end = latest.end;
      pricePlot(details, [{rows: rows.map(row => ({end:row.end, value:row.volume})), color:'var(--cyan)'}],
        {...chartLabels(title, 'USDT', format.format), start, end, bars:true});
      details.append(node('p', format.format(signals.pool_volume_windows) +
        t('日で条件を判定。最終公表 ', ' sessions evaluated. Last published ') + date(latest.published_at) +
        ' · ' + t('取得 ', 'Retrieved ') + date(latest.retrieved_at), 'caption'),
        link(t('TON公式データ仕様', 'TON data specification'), poolVolume.source_url),
        document.createTextNode(' · '), link(t('公開データ利用条件', 'Open dataset terms'), poolVolume.license_url));
      const wider = poolVolume.multi_pool?.rows ?? [];
      if (wider.length) {
        const point = wider.at(-1);
        const heading = t('2DEXの直接約定 · GRAM/USDT', 'Direct fills across two DEXs · GRAM/USDT');
        details.append(node('h3', heading), node('p', point.pools + ' ' + t('プール', 'pools') + ' · ' +
          format.format(point.volume) + ' USDT · ' + format.format(point.swaps) + ' ' + t('約定', 'fills') +
          ' · ' + date(point.end * 1000)),
          node('p', t('STON.fi v2とDeDust v2の直接交換を集計。出来高は約定USDTの合計。終値は最終1分のVWAP。',
            'Aggregates direct STON.fi v2 and DeDust v2 swaps. Volume is total filled USDT. The close is the final minute VWAP.'), 'caption'),
          node('p', format.format(signals.multi_pool_volume_windows) + t(' 日で条件を判定。取得 ', ' sessions evaluated. Retrieved ') +
            date(point.retrieved_at), 'caption'));
        pricePlot(details, [{rows: wider.map(row => ({end:row.end, value:row.volume})), color:'var(--cyan)'}],
          {...chartLabels(heading, 'USDT', format.format), start:wider[0].end, end:point.end, bars:true});
      }
    }
    if (id === 'CI-S02' && holderActivity?.samples.length) {
      const latest = holderActivity.samples.at(-1);
      details.append(node('p', t('基準日に残高更新があった、100,000 GRAM以上の上位20アドレスを固定。取引所の保管口座やコントラクトが含まれる可能性があり、残高変化から購入は判定できません。',
        'Tracks the same 20 high-balance addresses with updates on the baseline date, all above 100,000 GRAM. The sample can include custodians or contracts. Balance changes do not identify purchases.'), 'caption'),
        node('p', t('基準日 ', 'Cohort date ') + holderActivity.baseline + ' · ' +
          t('最終公表 ', 'Last published ') + date(latest.available_at) + ' · ' +
          t('取得 ', 'Retrieved ') + date(latest.retrieved_at), 'caption'),
        link(t('TON公式データ仕様', 'TON data specification'), latest.source_urls[0]));
      if (holderActivity.bridge_review) {
        const review = holderActivity.bridge_review;
        details.append(node('p', t('公開された主要ブリッジ関連アドレスとの照合 ', 'Matches against published bridge addresses ') +
          review.intersection + ' / ' + review.bridge_roles_checked + ' · ' + review.checked_on + ' · ' +
          t('交換業者やその他のコントラクトの帰属は未確認。',
            'Exchange custody and other contract classifications remain unverified.'), 'caption'),
          link(t('照合に用いたアドレスの公式資料', 'Official address list used for review'), review.source_url));
      }
      for (const row of holderActivity.samples.slice(-7).reverse()) {
        const result = node('div', null, 'holder-result');
        result.append(node('strong', pct(row.current_balance / row.previous_balance - 1)),
          node('small', date(row.observed_at)),
          node('p', t('7日前 → 観測時 ', 'Seven days earlier → observed ') +
            format.format(row.previous_balance) + ' → ' + format.format(row.current_balance) + ' GRAM'));
        details.append(result);
      }
    }
    if (id === 'CI-S03' && tokenNetworks.length) {
      details.append(node('h3', t('Ethereum上のトークン利用', 'Token activity on Ethereum')),
        node('p', t('同じトークンの直近30日と比較。銘柄別のERC-20移転イベントと送受信アドレスを計測しています。',
          'Compares each ERC-20 token with its own previous 30 days. Counts transfer events and the distinct addresses that sent or received them.'), 'caption'),
        table([t('銘柄', 'Asset'), t('送受信アドレス', 'Transfer addresses'), t('移転イベント', 'Transfer events'),
          t('UTC日足終了', 'UTC day end'), t('出典', 'Source')],
          tokenNetworks.map(row => [row.symbol, format.format(row.latest.active_addresses),
            format.format(row.latest.transactions), date(row.latest.time),
            link('CryptoKeyhole', market.sources[row.source_urls[0]].attribution)])));
    }
    if (id === 'CI-S04' && market.token_valuation) {
      const panel = market.token_valuation;
      details.append(node('h3', t('ゲーム・仮想世界のEthereumトークン6銘柄', 'Six Ethereum tokens for games and virtual worlds')),
        node('p', t('Ethereum上の口座にあるトークンのUSD評価額を、同日の移転アドレス数で比較します。別チェーンでの利用、固有ユーザー数、流通量、収益は含みません。',
          'Compares the USD value held in Ethereum accounts per distinct address transferring the token on the same day. It omits activity on other chains, unique users, circulating supply and revenue.'), 'caption'),
        node('p', t('観測終了 ', 'Period end ') + date(panel.time) + ' · ' +
          t('取得 ', 'Retrieved ') + date(panel.retrieved_at), 'caption'),
        table([t('銘柄', 'Asset'), t('活動アドレス', 'Transfer addresses'),
          t('Ethereum上の保有評価', 'Value held on Ethereum'), t('1アドレス当たり', 'Value per address'), t('判定', 'Check')],
          panel.rows.map(row => [row.symbol, format.format(row.addresses), link('$' + format.format(row.cap_usd), row.cap_source),
            '$' + format.format(row.cap_usd / row.addresses), row.detected ? t('条件に該当', 'Threshold met') : t('該当なし', 'No detection')])));
    }
    if (id === 'CI-S04' && market.payment_peers) {
      const payment = market.payment_peers;
      details.append(node('h3', t('送金系PoWチェーンの指標照合', 'Payment-oriented PoW networks')),
        node('p', payment.day + ' UTC · ' + t('活動アドレスと時価評価が同日で揃うチェーン ',
          'Networks with both address counts and same-day valuation ') + payment.paired + ' / ' + payment.rows.length),
        node('p', t('判定には対象1チェーンと比較先5チェーンで同日の観測が必要です。',
          'The rule requires same-day observations for the target network and five peers.'), 'caption'),
        node('p', t('送受信に関わったアドレスの数。利用者数、決済額、買い需要は計測していません。送信元を公開しない形式が一部あり、測定漏れはチェーンごとに異なります。',
          'Counts addresses involved in sending or receiving. It cannot measure users, payment value or buying demand. Some input types do not reveal the sender, and the resulting undercount varies by network.'), 'caption'),
        table([t('チェーン', 'Network'), t('活動アドレス', 'Active addresses'), t('同日USD時価評価', 'Same-day USD valuation'),
          t('時価評価 ÷ 活動アドレス', 'Valuation per active address')],
          payment.rows.map(row => [row.symbol, row.addresses == null ? missing : format.format(row.addresses),
            row.cap_source ? link('$' + format.format(row.cap_usd) + (row.estimated ? t('（発行量推計）', ' (issued-supply estimate)') : ''),
              row.cap_source) : missing,
            row.addresses && row.cap_usd != null ? '$' + format.format(row.cap_usd / row.addresses) : missing])),
        ...(payment.coverage ? [node('p', payment.first_day + ' → ' + payment.last_day + ' UTC · ' +
          t('6チェーン以上が揃った日 ', 'Days with at least six matched networks ') + payment.qualifying_days, 'caption'),
          table([t('チェーン', 'Network'), t('アドレス観測日数', 'Address days'), t('同日照合日数', 'Matched days')],
            Object.entries(payment.coverage).map(([symbol, row]) => [symbol, row.address_days, row.matched_days]))] : []),
        node('p', t('取得 ', 'Retrieved ') + date(payment.retrieved_at), 'caption'),
        link('CoinSpectrum · CC BY 4.0', market.sources[payment.source_url].attribution));
    }
    if (id === 'CI-S07') {
      details.append(node('p', t('比較済み銘柄 ', 'Symbols compared ') + bookCount +
        t('。同時刻の複数の現物板から、約1万円分を買える数量と、同数量を売った場合の手数料後の差を比較します。',
          '. The method matches contemporaneous spot books at a target of about ¥10,000 and compares the cost and sale proceeds for the same quantity after fees.'), 'caption'));
      if (!bookCount) details.append(link(t('ZaifのAPI再利用条件', 'Zaif API reuse terms'), 'https://zaif.jp/terms'),
        document.createTextNode(' · '),
        link(t('OKJのAPI再利用条件', 'OKJ API reuse terms'), 'https://assets.okj.com/support/doc/clause/1783956430526.pdf'));
    }
    if (id === 'CI-S07' && bookCount) {
      details.append(table([
        t('銘柄', 'Asset'), t('買い先', 'Buy venue'), t('売り先', 'Sell venue'),
        t('数量', 'Quantity'), t('手数料後価格差', 'Net spread'), t('観測', 'Observed'),
      ], market.spreads.observations.map(event => [
        event.symbol, venues.get(event.buy), venues.get(event.sell),
        format.format(event.values.quantity), pct(event.values.net_spread), date(event.time * 1000),
      ])));
    }
    if (!signals.evaluated.includes(id)) {
      details.append(node('p', t('判定条件を満たす入力が揃っていません。必要データ ',
        'The inputs required by the rule are incomplete. Needed ') + (gaps[id] ?? ruleJa)));
    } else {
      const events = signals.events.filter(event => event.id === id).reverse();
      if (!events.length) details.append(node('p', t('観測済み。検出0件。', 'Observed. No detections.')));
      if (events.length) details.append(node('h3', t('検出記録', 'Detections')), table([
        t('銘柄', 'Asset'), t('発生時刻', 'Observed'), t('観測値', 'Values'), outcomeLabel,
      ], events.slice(0, 12).map(event => {
        if (id === 'CI-S08') {
          const details = node('span', null, 'operator-links');
          const values = event.values;
          details.append(node('span', t('現物取扱開始 ', 'Spot listing ') +
            (values.listing_day ? values.listing_day + ' JST' : date(values.listing_time * 1000))));
          if (values.operator) details.append(node('small', values.operator +
            (values.mode === 'dealer' ? ' · ' + t('販売所', 'Dealer') : '')));
          if (values.instrument) details.append(node('small', values.instrument));
          if (event.sources?.length) details.append(link(t('公式発表', 'Official announcement'), event.sources[0]));
          if (values.observed_change != null) {
            details.append(node('span', t('開始日前後のUSD終値変化 ', 'USD close change around listing date ') + pct(values.observed_change)),
              node('small', date(values.before * 1000) + ' → ' + date(values.after * 1000)),
              link(t('価格指数の出典', 'Price-index source'), market.sources[event.sources[1]]?.attribution ?? event.sources[1]));
          }
          return [event.symbol, date(event.time * 1000), details, outcomeValue(event)];
        }
        const values = event.values;
        if (id === 'CI-S04') {
          const values = event.values;
          const detail = t('1アドレス当たり ', 'Per address ') + '$' + format.format(values.multiple) +
            ' · ' + t('比較先の中央値 ', 'Peer median ') + '$' + format.format(values.peer_median);
          return [event.symbol, date(event.time * 1000), detail, outcomeValue(event)];
        }
        if (id === 'CI-S01' && event.venue) {
          return [poolVolume.pair, date(event.time * 1000),
            event.venue + ' · ' + format.format(values.volume) + ' USDT · ' +
              format.format(values.volume_ratio) + '× · ' + pct(values.close_change), outcomeValue(event)];
        }
        if (id === 'CI-S01' && event.scope === 'reference_turnover') {
          return [event.symbol, date(event.time * 1000),
            t('複数市場の現物 ', 'Multi-venue spot ') + '$' + format.format(values.volume) +
            ' · ' + format.format(values.volume_ratio) + '× · ' + pct(values.close_change), outcomeValue(event)];
        }
        if (id === 'CI-S05') {
          const detail = node('span', null, 'operator-links');
          detail.append(node('span', t('公表資料の権利確定予定 ', 'Scheduled vesting · ') +
            format.format(values.scheduled) + ' ' + event.symbol + ' · ' + (values.release_days ?? []).join(', ')),
            node('small', t('公表流通量に対する割合 ', 'Share of published circulating supply ') + pct(values.ratio) +
              (values.supply_day ? ' · ' + values.supply_day : '')));
          if (event.sources?.[0]) detail.append(link(t('公表時点の公式資料', 'Dated primary source'), event.sources[0]));
          return [event.symbol, date(event.time * 1000), detail, outcomeValue(event)];
        }
        if (id === 'CI-S03') {
          const detail = node('span', null, 'operator-links');
          const activityLabel = values.scope === 'ethereum_token_transfers'
            ? t('Ethereum移転イベント ', 'Ethereum transfer events ') : t('取引件数 ', 'Transactions ');
          detail.append(node('span', activityLabel + format.format(values.transactions) + '×'),
            node('span', t('活動アドレス ', 'Active addresses ') + format.format(values.active_addresses) + '×'));
          if (event.sources?.[0]) detail.append(link(t('観測値の出典', 'Observation source'),
            market.sources[event.sources[0]]?.attribution ?? event.sources[0]));
          return [event.symbol, date(event.time * 1000), detail, outcomeValue(event)];
        }
        const observation = id === 'CI-S06'
          ? t('直近高値からの下落 ', 'Drawdown from recent high ') + pct(values.drawdown) +
            ' · ' + t('終値 / 発動水準 ', 'Close / trigger ') +
            format.format(values.close) + ' / ' + format.format(values.trigger)
          : Object.values(values).map(value => format.format(value)).join(' / ');
        return [event.symbol, date(event.time * 1000), observation, outcomeValue(event)];
      })));
      if (signals.event_path && events.length) details.append(link(t('全検出記録（JSON）', 'Complete detections (JSON)'),
        new URL(signals.event_path, import.meta.url)));
      if (id === 'CI-S08' && events.length) details.append(node('p',
        t('取扱開始は各業者での開始を指します。同日に複数銘柄が開始する場合があり、集計の件数は独立した公表回数と一致しません。',
          'Listings are venue-specific. Assets launched together share a date, so asset counts may exceed the number of independent announcements.'), 'caption'));
      if (id === 'CI-S05' && events.length) details.append(node('p',
        t('ARBの初回権利確定は日付と割当数の公表記録です。2024年3月の実移転・実流通増加は検証できていません。',
          'The first ARB vesting entry records the published date and allocation. Actual transfers and the change in circulating supply in March 2024 remain unverified.'), 'caption'));
      const measured = signals.performance[id].filter(row => row.count > 0);
      if (id === 'CI-S03' && signals.usage_by_network) {
        details.append(table([t('銘柄', 'Asset'), t('集計範囲', 'Observation scope'),
          t('照合済み日数', 'Matched days'), t('検出件数', 'Detections'),
          t('24時間検証件数', '24h outcomes'), t('24時間平均', 'Mean 24h return')],
        Object.entries(signals.usage_by_network).map(([symbol, row]) =>
          [symbol, row.scope === 'ethereum_token_transfers' ? t('Ethereum ERC-20', 'Ethereum ERC-20')
            : t('ネイティブチェーン', 'Native chain'), row.days, row.detections, row.count, pct(row.mean)])));
        const fees = networks.filter(network => network.daily_fees);
        if (fees.length) details.append(node('h3', t('確定日のネットワーク手数料', 'Network fees on the latest finalized day')),
          node('p', t('各チェーンの取引件数と同じUTC日で集計した手数料総額。',
            'Total fees paid during the same UTC day as that network’s transaction count.'), 'caption'),
          table([t('チェーン', 'Network'), t('合計手数料', 'Total fees'), t('観測終了', 'Period end'), t('取得日時', 'Retrieved')],
            fees.map(({symbol, daily_fees: fee}) => [symbol, link(format.format(fee.amount) + ' ' + fee.currency, fee.attribution),
              date(fee.end), date(fee.retrieved_at)])));
      }
      if (measured.length) details.append(node('h3', t('価格推移の検証', 'Forward-return review')),
        node('p', t('検出の翌UTC日足終値を起点に、欠測のない期間を集計。',
          'Uses the next UTC daily close after detection and includes only periods without data gaps.'), 'caption'), table([
        t('時間', 'Hours'), t('件数', 'Count'), t('上昇確率', 'Win rate'), t('平均', 'Mean'), t('中央値', 'Median'),
        t('最大逆行', 'Max adverse'), 'Wilson 95%', t('対BTC差', 'vs BTC'),
      ], measured.map(row => [row.hours, row.count, pct(row.up_probability), pct(row.mean), pct(row.median),
        pct(row.max_adverse), row.wilson_95?.map(pct).join(' – '), pct(row.btc_mean_difference)])));
      const windows = signals.windows;
      if (windows && measured.length && ['CI-S01', 'CI-S03', 'CI-S06'].includes(id)) {
        details.append(node('h3', t('過去データの期間別比較', 'Retrospective period comparison')));
        details.append(node('p', t('区切りは2026年7月1日 UTC。前半では区切りをまたぐ取引結果を除外。',
          'Split on 1 July 2026 UTC. Outcomes crossing the boundary are excluded from the earlier period.'), 'caption'));
        details.append(table([t('時間', 'Hours'), t('前半件数', 'Earlier count'), t('前半平均', 'Earlier mean'),
          t('後半件数', 'Later count'), t('後半平均', 'Later mean')],
          windows.early[id].filter((row, index) => row.count || windows.late[id][index].count).map(row => {
            const late = windows.late[id].find(item => item.hours === row.hours);
            return [row.hours, row.count, pct(row.mean), late.count, pct(late.mean)];
          })));
      }
      const experiment = signals.recovery_regimes;
      if (id === 'CI-S06' && experiment) {
        const groups = {
          all: t('回復条件のみ', 'Recovery condition alone'),
          positive: t('＋BTCの直近7日が上昇', '+ BTC up over the prior 7 days'),
          nonpositive: t('＋BTCの直近7日が横ばい・下落', '+ BTC flat or down over the prior 7 days'),
        };
        const samples = [
          [t('2026年7月より前', 'Before July 2026'), experiment.early],
          [t('2026年7月以降', 'July 2026 onward'), experiment.late],
          [t('前向き検証', 'Prospective'), signals.forward?.recovery_regimes],
        ];
        details.append(node('h3', t('BTCの地合いを加えた回復条件の検証', 'Recovery outcomes by prior BTC trend')),
          node('p', t('BTCの日足が揃う回復検出だけを対象とし、同一銘柄の保有期間の重複を除外。日足の24時間成績を往復費用0.5%でも比較します。銘柄間の相関が残る探索集計です。',
            'Uses 24-hour outcomes with complete BTC closes and excludes overlapping positions within each asset. Net returns assume a 0.5% round-trip cost. Cross-asset correlation remains.'), 'caption'));
        for (const [period, rows] of samples.filter(([, rows]) => rows)) {
          const section = node('section', null, 'recovery-period');
          section.append(node('h4', period));
          for (const [group, row] of Object.entries(rows)) {
            const result = node('div', null, 'recovery-group');
            result.append(node('strong', groups[group]), node('small',
              format.format(row.count) + t('件', ' observations')));
            if (row.count) {
              const stats = node('dl');
              for (const [label, value] of [
                [t('費用後平均', 'Net mean'), pct(row.net)],
                [t('対BTC差', 'vs BTC'), pct(row.btc_mean_difference)],
                [t('平均 / 中央値', 'Mean / median'), pct(row.mean) + ' / ' + pct(row.median)],
                [t('上昇率', 'Win rate'), pct(row.up_probability)],
              ]) {
                const pair = node('div');
                pair.append(node('dt', label), node('dd', value));
                stats.append(pair);
              }
              result.append(stats);
              if (row.wilson_95) result.append(node('small',
                t('上昇率の95%区間 ', '95% win-rate interval ') + row.wilson_95.map(pct).join(' – ')));
            }
            section.append(result);
          }
          details.append(section);
        }
      }
      details.append(node('p', t('実際の取引費用を控除した成績は未評価。', 'Returns after actual execution costs are pending.'), 'caption'));
    }
    const forward = signals.forward;
    if (forward?.counts[id]) {
      details.append(node('h3', t('前向き検証', 'Prospective tracking')),
        node('p', t('記録件数 ', 'Recorded detections ') + format.format(forward.counts[id]) +
          t('。直近90日の記録が対象。登録後の最初のUTC日足終値を入口とし、完了した期間だけを集計。',
            '. Covers the latest 90 days of detections. Entry uses the first UTC daily close after capture, and only completed horizons count.'), 'caption'));
      const settled = forward.results[id].filter(row => row.count > 0);
      if (settled.length) details.append(table([t('時間', 'Hours'), t('完了件数', 'Completed count'), t('上昇確率', 'Win rate'),
        t('平均', 'Mean'), t('中央値', 'Median'), t('最大逆行', 'Max adverse'), 'Wilson 95%', t('対BTC差', 'vs BTC')],
        settled.map(row => [row.hours, row.count, pct(row.up_probability), pct(row.mean), pct(row.median),
          pct(row.max_adverse), row.wilson_95?.map(pct).join(' – '), pct(row.btc_mean_difference)])));
    }
    if (signals.evaluated.includes(id)) details.open = true;
    $('rule-list').append(details);
  }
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
        return [activity.symbol, date(activity.latest.time), format.format(activity.latest.active_addresses),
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
    const portraits = {
      BTC: ['btc.webp', 0, t('時計仕掛けの探検家と黄金の獅子', 'Clockwork explorer and golden lion')],
      ETH: ['eth.webp', 1, t('水晶の学者と紫水晶の竜', 'Crystal scholar and amethyst dragon')],
      SOL: ['sol.webp', 2, t('飛行レーサーと光速の隼', 'Flight racer and lightspeed falcon')],
      XRP: ['xrp.webp', 0, t('白銀の橋を持つ案内人と折り鶴', 'Silver bridge keeper and origami crane')],
      ADA: ['ada.webp', 1, t('天球儀を持つ技師と知恵のフクロウ', 'Astrolabe engineer and wise owl')],
      DOGE: ['doge.webp', 2, t('紫の飛行服を着た案内人と柴犬', 'Purple flight suit and Shiba Inu')],
      LTC: ['ltc.webp', 0, t('銀の配達員と雪ウサギ', 'Silver courier and snow hare')],
      LINK: ['link.webp', 1, t('オラクル技師と青いオオカミ', 'Oracle engineer and blue wolf')],
      AVAX: ['avax.webp', 2, t('雪山の地図職人とユキヒョウ', 'Mountain cartographer and snow leopard')],
      POL: ['pol.webp', null, t('軌道探査員と宝石ガメ', 'Orbital explorer and gem tortoise')],
      RENDER: ['render.webp', null, t('映像監督と水晶クジャク', 'Art director and crystal peacock')],
      SKY: ['sky.webp', null, t('整備士と真鍮のムササビ', 'Engineer and brass flying squirrel')],
      KAIA: ['kaia.webp', null, t('航海士と水の麒麟', 'Navigator and water qilin')],
      ATOM: ['atom.webp', null, t('旅する天文学者と星のレッサーパンダ', 'Traveling astronomer and stellar red panda')],
      DOT: ['dot.webp', null, t('中継を指揮する導師と七色の蝶', 'Relay conductor and iridescent butterfly')],
      SUI: ['sui.webp', null, t('水路の技師と水晶のアホロートル', 'Waterway engineer and crystal axolotl')],
      XTZ: ['xtz.webp', null, t('仕立て職人と回路角のヒツジ', 'Tailor and circuit-horned ram')],
      ALGO: ['algo.webp', null, t('幾何学者と折り紙の雪フクロウ', 'Geometer and origami snow owl')],
      NEAR: ['near.webp', null, t('道案内人と黄金のセンザンコウ', 'Wayfinder and golden pangolin')],
      HBAR: ['hbar.webp', null, t('評議会の案内役と斑点のジェネット', 'Council steward and spotted genet')],
      FIL: ['fil.webp', null, t('記録保管士と装甲アルマジロ', 'Archivist and armored armadillo')],
      APT: ['apt.webp', null, t('資料司書と真紅のハチドリ', 'Resource librarian and crimson hummingbird')],
      ARB: ['arb.webp', null, t('橋の設計士と白いヤギ', 'Bridge architect and white mountain goat')],
      OP: ['op.webp', null, t('公共基盤の技師と赤いパフィン', 'Public-goods engineer and red puffin')],
      XLM: ['xlm.webp', null, t('星間配達人と銀のアマツバメ', 'Interstellar courier and silver swift')],
      TRX: ['trx.webp', null, t('通信管制員と黄金のチーター', 'Network dispatcher and golden cheetah')],
      BNB: ['bnb.webp', null, t('整備士と真鍮色のラーテル', 'Mechanic and brass honey badger')],
      ETC: ['etc.webp', null, t('記録の守り手と緑のイグアナ', 'Continuity keeper and green iguana')],
      TON: ['ton.webp', null, t('シャードの航海士と氷のイッカク', 'Shard navigator and icy narwhal')],
      BCH: ['bch.webp', null, t('決済商人とアマガエル', 'Payments merchant and tree frog')],
      ASTR: ['astr.webp', null, t('星の舞台役者と黒テン', 'Star-stage performer and dark stoat')],
      BERA: ['bera.webp', null, t('流動性の巡視員と小さなクロクマ', 'Liquidity ranger and black bear cub')],
      GRT: ['grt.webp', null, t('索引の司書と宝石グモ', 'Index librarian and jewel spider')],
      IMX: ['imx.webp', null, t('甲冑の彫刻家と金属のカブトムシ', 'Armor sculptor and metal beetle')],
      FET: ['fet.webp', null, t('分散エージェントの技師とミーアキャット', 'Agent engineer and meerkat')],
      NIGHT: ['night.webp', null, t('天文台の観測員と月光のガ', 'Observatory keeper and moon moth')],
      GALA: ['gala.webp', null, t('遊技場の設計士とカワウソ', 'Arcade architect and otter')],
      MASK: ['mask.webp', null, t('仮面の配達人とカササギ', 'Masked courier and magpie')],
      MNT: ['mnt.webp', null, t('積層の技師とフェネック', 'Layered-systems engineer and fennec')],
      PEPE: ['pepe.webp', null, t('絵具の職人とピンクのウーパールーパー', 'Paint artisan and pink axolotl')],
      APE: ['ape.webp', null, t('ギャラリーの学芸員とオマキザル', 'Gallery curator and capuchin')],
      AXS: ['axs.webp', null, t('飛行士と金色のグリフォン', 'Aviator and golden griffin')],
      BAT: ['bat.webp', null, t('グラフィックデザイナーと桃色のコウモリ', 'Graphic designer and peach bat')],
      CHZ: ['chz.webp', null, t('審判とヤツガシラ', 'Referee and hoopoe')],
      CYBER: ['cyber.webp', null, t('記者と機械仕掛けのカワセミ', 'Reporter and mechanical kingfisher')],
      ENJ: ['enj.webp', null, t('鍛冶師と黒曜石のアンキロサウルス', 'Blacksmith and obsidian ankylosaur')],
      JASMY: ['jasmy.webp', null, t('同意を守る鍵職人とガラスのサンショウウオ', 'Consent locksmith and glass salamander')],
      LPT: ['lpt.webp', null, t('配信技師と冠羽のコトドリ', 'Broadcast engineer and crowned lyrebird')],
      MANA: ['mana.webp', null, t('テラリウム設計士と宝石のシャコ', 'Terrarium architect and jewel mantis shrimp')],
      NEO: ['neo.webp', null, t('公文書の司書と翡翠のスイギュウ', 'Civic archivist and jade water buffalo')],
      OKB: ['okb.webp', null, t('台帳修復士と銀のクロテン', 'Ledger conservator and silver sable')],
      ONT: ['ont.webp', null, t('本人認証の地図職人と透き通る蝶', 'Identity cartographer and glasswing butterfly')],
      SAND: ['sand.webp', null, t('粘土の造形師とトビネズミ', 'Clay sculptor and desert jerboa')],
      SEI: ['sei.webp', null, t('潜水調査員と真紅のオニイトマキエイ', 'Diver and crimson manta ray')],
      SHIB: ['shib.webp', null, t('竹の曲芸師と白い九尾の狐', 'Bamboo acrobat and ivory nine-tailed fox')],
      TAO: ['tao.webp', null, t('学習装置の技師と銅細工のカモノハシ', 'Learning instrument builder and copper platypus')],
      THETA: ['theta.webp', null, t('映写技師と紫のスズメガ', 'Projectionist and violet hummingbird hawkmoth')],
      TRUMP: ['trump.webp', null, t('祭礼の鐘職人とオオツノヒツジ', 'Ceremonial bellmaker and bighorn sheep')],
      XDC: ['xdc.webp', null, t('航海装置の技師とカンムリワシ', 'Maritime instrument designer and crested eagle')],
      CC: ['cc.webp', null, t('同期時計の技師とジャッカル', 'Clock synchronization engineer and jackal')],
      FLR: ['flr.webp', null, t('電波観測員と発光するホタルの幼虫', 'Signal observer and luminous glowworm')],
      BSV: ['bsv.webp', null, t('巻物の記録係とオオアリクイ', 'Scroll archivist and giant anteater')],
      QTUM: ['qtum.webp', null, t('幾何学の設計士とアジサシ', 'Geometric architect and tern')],
      GMT: ['gmt.webp', null, t('ランナーとガゼル', 'Runner and gazelle')],
      GRAM: ['gram.webp', null, t('決済地図の調査員と透き通るコウイカ', 'Payments cartographer and glass cuttlefish')],
      NAC: ['nac.webp', null, t('宿泊施設の設計士とカモシカ', 'Hotel grounds architect and Japanese serow')],
      WBTC: ['wbtc.webp', null, t('金庫の点検官と銅のアルマジロ', 'Vault inspector and copper armadillo')],
      FPL: ['fpl.webp', null, t('織物職人と霜色のカイコガ', 'Textile artisan and frost-colored moth')],
      BRIL: ['bril.webp', null, t('ゲーム照明技師と模様入りのヤモリ', 'Game lighting designer and marbled gecko')],
      FNCT: ['fnct.webp', null, t('コミュニティの案内役とプレーリードッグ', 'Community host and prairie dog')],
      IOTX: ['iotx.webp', null, t('センサー技師とグリーンアノール', 'Sensor mechanic and green anole')],
      JOC: ['joc.webp', null, t('公共設計の技師とタヌキ', 'Civic engineer and tanuki')],
      IOST: ['iost.webp', null, t('ネットワークの進行係とヘビクイワシ', 'Network scheduler and secretary bird')],
      MONA: ['mona.webp', null, t('書店の挿絵画家と三毛猫', 'Bookshop illustrator and calico bobtail')],
      OAS: ['oas.webp', null, t('ゲーム世界の庭師と苔を背負うカピバラ', 'Game world gardener and moss-backed capybara')],
      NIDT: ['nidt.webp', null, t('舞台技師とオーストラリアガマグチヨタカ', 'Concert technician and tawny frogmouth')],
      A: ['a.webp', null, t('資源配分の調査員とハチクイ', 'Resource allocation researcher and bee-eater')],
      BOBA: ['boba.webp', null, t('中継便の操縦士と翼のあるフェネック', 'Relay pilot and winged fennec')],
      BORA: ['bora.webp', null, t('ゲーム小道具の職人とナキウサギ', 'Game prop artisan and pika')],
      COT: ['cot.webp', null, t('衣装仕立て師とベニエボシクマゲラ', 'Costume tailor and scarlet-headed woodpecker')],
      EFI: ['efi.webp', null, t('デジタル記念品の学芸員とハナカマキリ', 'Digital memorabilia curator and orchid mantis')],
      'BCC': ['bcc.webp', null, t('旧ティッカーの記録係とノウサギ', 'Legacy-ticker archivist and grass hare')],
      'CICC': ['cicc.webp', null, t('電子取引の配達員とセーブルアンテロープ', 'Trade courier and sable antelope')],
      'CRTS': ['crts.webp', null, t('投票の進行役とオオハシ', 'Poll host and turquoise toucan')],
      'DAI': ['dai.webp', null, t('担保の保管官と真珠色の海馬', 'Collateral conservator and pearl hippocamp')],
      'DEP': ['dep.webp', null, t('ゲーム報酬の伝令と羽飾りのオセロット', 'Game rewards messenger and feathered ocelot')],
      'ELF': ['elf.webp', null, t('台帳の道具職人と霧ガラスの竜', 'Ledger toolmaker and glass wyrm')],
      'FCR': ['fcr.webp', null, t('沖縄のサッカー指導員とヤンバルクイナ', 'Football scout and Okinawan rail')],
      'FSCC': ['fscc.webp', null, t('帳簿係と七宝のアメリカオシ', 'Bookkeeper and enameled wood duck')],
      'FTT': ['ftt.webp', null, t('台帳の保管官と古い冠のメガネフクロウ', 'Ledger conservator and spectacled owl')],
      'GIGGLE': ['giggle.webp', null, t('奨学活動の案内役とタマリン', 'Scholarship mentor and tamarin')],
      'JMY': ['jmy.webp', null, t('ティッカーの記録係とヤドクガエル', 'Ticker archivist and dart frog')],
      'KLAY': ['klay.webp', null, t('旧チェーンの地図職人とキバノロ', 'Legacy-chain cartographer and water deer')],
      'L-BTC': ['l-btc.webp', null, t('サイドチェーンの連結係とシュモクザメ', 'Sidechain switch tender and hammerhead shark')],
      'LSK': ['lsk.webp', null, t('ロールアップの移行技師とシロガシラトビ', 'Rollup migrator and whistling kite')],
      'MATIC': ['matic.webp', null, t('旧ネットワークの設計士とツノトカゲ', 'Legacy-network architect and horned lizard')],
      'MEME': ['meme.webp', null, t('ネット文化の収集家とヘラオヤモリ', 'Internet anthology collector and leaf-tailed gecko')],
      'MKR': ['mkr.webp', null, t('準備資産の審議役とヒクイドリ', 'Reserve governance arbiter and cassowary')],
      'NCXC': ['ncxc.webp', null, t('工業センサーの技師とチンチラ', 'Industrial sensor technician and chinchilla')],
      'NEIRO': ['neiro.webp', null, t('保護施設の世話係と立ち耳の保護犬', 'Shelter worker and rescue dog')],
      'OMG': ['omg.webp', null, t('ブリッジの設計士と灰色のツル', 'Bridge designer and gray crane')],
      'OSHI': ['oshi.webp', null, t('ファンイベントの企画係とコザクラインコ', 'Fan-event organizer and peach-faced lovebird')],
      'PLT': ['plt.webp', null, t('ゲームの画材職人と熱帯のカエル', 'Game artist and tropical frog')],
      'RNDR': ['rndr.webp', null, t('照明監督とあかね色のハヤブサ', 'Set-lighting director and ember-colored peregrine')],
      'SKEB': ['skeb.webp', null, t('イラスト依頼の調整係とミーアキャット', 'Illustration commission coordinator and meerkat')],
      'SNPT': ['snpt.webp', null, t('街歩きの撮影係とアライグマ', 'Neighborhood photographer and raccoon')],
      'SVL': ['svl.webp', null, t('お祭りの照明技師とハチドリ', 'Stage-lighting technician and hummingbird')],
      'TRB': ['trb.webp', null, t('データ観測員とシャチ', 'Data oracle observer and orca')],
      'UPC': ['upc.webp', null, t('決済端末の担当者とアオサギ', 'Payment checkpoint operator and heron')],
      'WILD': ['wild.webp', null, t('仮想都市の設計士とオオヤマネコ', 'Virtual-city architect and knotted-fur lynx')],
      'XCP': ['xcp.webp', null, t('資産の記録係と角のあるリンサン', 'Asset inscription scribe and horned linsang')],
      'XEM': ['xem.webp', null, t('台帳の修復士と橙銀のオオカミ', 'Historical archivist and silver-orange wolf')],
      'XYM': ['xym.webp', null, t('署名の司書と青緑のウーパールーパー', 'Signing librarian and turquoise axolotl')],
      'ZAIF': ['zaif.webp', null, t('トークンの保管係とフクロウ顔のサル', 'Token curator and owl-faced monkey')],
      'ZPG': ['zpg.webp', null, t('金の品位鑑定士と金色のアイベックス', 'Gold assayer and golden ibex')],
      'ZPGAG': ['zpgag.webp', null, t('銀の分析技師と銀色のキツネ', 'Silver assay specialist and silver fox')],
      'ZPGPT': ['zpgpt.webp', null, t('プラチナの計測技師と白いリャマ', 'Platinum metrologist and pale llama')],
      'SHX': ['shx.webp', null, t('決済の配達員とカンムリバト', 'Payments courier and crowned pigeon')],
      ZIL: ['zil.webp', null, t('結晶研究者とエリマキトカゲ', 'Crystal researcher and frilled lizard')],
    };
    const biography = $('profile-list');
    const toggle = node('button', t('アニメーションを一時停止', 'Pause animation'));
    toggle.type = 'button';
    toggle.setAttribute('aria-pressed', 'false');
    biography.append(toggle);
    for (const [symbol, guide] of Object.entries(guides)) {
      if (!names.has(symbol)) continue;
      const item = node('article', null, 'motion-panel');
      item.classList.add('asset-guide');
      item.dataset.symbol = symbol;
      item.append(node('h2', symbol + (english ? '' : ' · ' + names.get(symbol))));
      if (Object.hasOwn(portraits, symbol)) {
        const [file, panel, caption] = portraits[symbol];
        const portrait = node('figure', null, 'asset-portrait');
        const art = node('img');
        art.alt = caption;
        art.loading = 'lazy';
        art.decoding = 'async';
        art.decoding = 'async';
        const individual = panel === null;
        art.width = 512;
        art.height = individual ? 512 : 1024;
        portrait.classList.toggle('asset-portrait-single', individual);
        portrait.dataset.character = symbol;
        art.addEventListener('error', () => {
          if (individual || art.dataset.fallback) return;
          art.dataset.fallback = 'true';
          const sheet = ['BTC', 'ETH', 'SOL'].includes(symbol) ? 'asset-trio.webp'
            : ['XRP', 'ADA', 'DOGE'].includes(symbol) ? 'asset-trio-2.webp' : 'asset-trio-3.webp';
          portrait.style.setProperty('--fallback-offset', (-100 * panel / 3) + '%');
          art.src = new URL('./art/' + sheet, import.meta.url);
        });
        portrait.append(art);
        art.src = new URL('./art/' + file, import.meta.url);
        item.append(portrait);
      }
      for (const paragraph of guide[t('ja', 'en')]) item.append(node('p', paragraph));
      if (supplemental[symbol]) {
        item.append(link(t('国内業者が公開した取扱情報', 'Domestic operator’s product disclosure'),
          supplemental[symbol].source_url));
      }
      const operators = node('details', null, 'guide-operators');
      const reportedOperators = reported.get(symbol) ?? [];
      operators.append(node('summary', t('国内取扱情報', 'Domestic availability') + ' · ' + reportedOperators.length),
        node('p', t('確認済みの取引方式・廃止情報', 'Verified market types and delistings'), 'caption'),
        venueEvidence(symbol),
        node('p', t('金融庁登録への取扱記載 ', 'Handling reported to the FSA ') + registry.observed_at, 'caption'),
        operatorLinks(reportedOperators));
      item.append(operators, link(t('公式資料・出典（外部）', 'Official sources (external)'), guide.source));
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
      const namesOnFile = selected ? reported.get(selected) ?? [] : [];
      const related = selected ? news.items.filter(entry => concernsAsset(entry, selected)) : [];
      const region = $('profile-news');
      const state = news.release_state?.[selected];
      const empty = state === 'observed'
        ? t('取得したリリース一覧に公開済みの項目はありません。', 'The retrieved release list contains no published items.')
        : state === 'unavailable'
          ? t('この通貨の公式リリースを取得できませんでした。', 'This asset’s official releases could not be retrieved.')
          : t('この通貨のニュース収集範囲は確認中です。', 'News coverage for this asset is unverified.');
      renderNews(region, related, empty);
      region.hidden = !selected;
      if (selected) {
        const heading = node('h2', selected + (english ? '' : ' · ' + names.get(selected)));
        const evidence = node('p', t('登録一覧の取扱記載 ', 'FSA reported handling '), 'caption');
        evidence.append(operatorLinks(namesOnFile));
        const status = node('p', t('購入可否・取引方式 ', 'Purchase availability and market type '), 'caption');
        status.append(venueEvidence(selected));
        region.prepend(heading, evidence, status);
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
    mountPortraitMotion(biography, toggle, t);
  }
  let profilesRequested = false;
  let directoryRequested = false;
  function activateDeferredSections() {
    if (!$('directory').hidden && !directoryRequested) {
      directoryRequested = true;
      search();
      renderOperatorCoverage();
      getGuides().then(({guides}) => {
        guideNames = guides;
        if (!$('directory').hidden && $('search').value) search();
      }).catch(() => {});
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
fetch(new URL('market.json', import.meta.url)).then(response => {
  if (!response.ok) throw Error(response.status);
  return response.json();
}).then(market => {
  render(market);
  $('load').textContent = '';
}).catch(() => {
  $('load').textContent = t('観測データを読み込めませんでした。', 'Observations could not be loaded.');
});
