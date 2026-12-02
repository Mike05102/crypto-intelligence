import {guides} from './guides.mjs';
import {compareIndices} from './compare.mjs';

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
for (const page of ['privacy', 'terms']) {
  $(page + '-page').href = t('/', '/en/') + page + '/';
}
for (const node of document.querySelectorAll('[data-ja]')) node.textContent = t(node.dataset.ja, node.dataset.en);
$('language').textContent = t('English', '日本語');
$('language').addEventListener('click', () => {
  const next = t('en', 'ja');
  try { localStorage.setItem('ci-language', next); } catch {}
  url.searchParams.set('lang', next);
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

function bars(panel, title, rows, field, valueFormat) {
  panel.append(node('h3', title));
  const area = node('div', null, 'balance-chart');
  area.setAttribute('role', 'img');
  area.setAttribute('aria-label', title);
  const max = Math.max(...rows.map(row => row[field]));
  for (const row of rows) {
    const column = node('span', null, 'balance-column');
    column.title = date(row.end * 1000) + ' · ' + valueFormat(row[field]);
    const bar = node('i', null, 'up');
    bar.style.bottom = '0';
    bar.style.height = (max ? 100 * row[field] / max : 0) + '%';
    column.append(bar);
    area.append(column);
  }
  panel.append(area, node('p', date(rows[0].end * 1000) + ' → ' + date(rows.at(-1).end * 1000), 'date-range'));
}

function render(market) {
  const {quotes, history, registry, signals} = market;
  const names = new Map(registry.operators.flatMap(operator => Object.entries(operator.assets)));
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
  const quoteSymbols = new Set(quotes.map(row => row.symbol));
  const recent = Date.now() / 1000 - 86400;
  $('updated').textContent = t('取得処理終了 ', 'Build completed ') + date(market.built_at);
  for (const [label, value] of [
    [t('金融庁掲載業者', 'FSA registered operators'), registry.operators.length],
    [t('円建て価格取得銘柄', 'Symbols with JPY quotes'), quoteSymbols.size],
    [t('15分以内の観測銘柄', 'Symbols observed within 15 minutes'), new Set(current.map(row => row.symbol)).size],
    [t('直近24時間の検出', 'Signals in the latest 24h'), signals.evaluated.length ? signals.events.filter(row => row.time >= recent).length : null],
  ]) {
    const card = node('div');
    card.dataset.tone = 'flat';
    card.append(node('small', label), node('strong', value == null ? missing : format.format(value)));
    $('summary').append(card);
  }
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
    if (!Object.hasOwn(history, symbol)) return;
    $('asset').value = symbol;
    chart();
    $('chart').scrollIntoView({block: 'start'});
  }
  for (const row of ranked) {
    const button = node('button');
    button.append(node('b', row.symbol), node('small', pct(row.change)));
    button.style.setProperty('--diameter', '64px');
    button.style.setProperty('--glow', (4 + Math.min(22, Math.abs(row.change ?? 0) * 200)) + 'px');
    button.style.setProperty('--tone', row.change == null || row.change === 0 ? 'var(--cyan)' : row.change > 0 ? 'var(--green)' : 'var(--red)');
    button.title = row.symbol + ' · ' + pct(row.change) + ' · USD';
    button.addEventListener('click', () => choose(row.symbol));
    $('map').append(button);
  }
  if (!ranked.length) {
    $('map').append(node('p', missing));
    $('heat').append(node('p', missing));
  }
  for (const row of ranked) {
    const tile = node('button', null, 'market-tile');
    tile.dataset.sign = row.change >= 0 ? 'in' : 'out';
    tile.style.setProperty('--tint', Math.min(.65, .13 + Math.abs(row.change) * 4));
    tile.append(node('b', row.symbol), node('strong', pct(row.change)));
    tile.addEventListener('click', () => choose(row.symbol));
    $('heat').append(tile);
  }
  const ranking = signals.events.filter(row => row.id === 'CI-S01' && row.time >= recent)
    .sort((a, b) => b.values.volume_ratio - a.values.volume_ratio);
  for (const event of ranking) {
    const row = node('button', null, 'rank-line');
    row.append(node('b', event.symbol), node('strong', format.format(event.values.volume_ratio) + '×'));
    row.addEventListener('click', () => choose(event.symbol));
    $('volume').append(row);
  }
  if (!ranking.length) $('volume').append(node('p', signals.evaluated.includes('CI-S01')
    ? t('直近24時間に検出なし', 'No detection in the latest 24h') : missing));
  for (const symbol of Object.keys(history).sort()) {
    const option = node('option', symbol);
    option.value = symbol;
    $('asset').append(option);
  }
  if (Object.hasOwn(history, 'BTC')) $('asset').value = 'BTC';
  function chart() {
    const entry = history[$('asset').value];
    const box = $('series');
    box.replaceChildren();
    const rows = entry?.rows.slice(-90) ?? [];
    if (!rows.length) {
      box.append(node('p', missing));
      return;
    }
    const usd = entry.currency === 'USD';
    bars(box, usd ? t('日足終値（米ドル）', 'Daily close (USD)') : t('日足終値（円）', 'Daily close (JPY)'),
      rows, 'close', usd ? value => '$' + format.format(value) : jpy);
    if (rows.every(row => row.volume != null)) {
      bars(box, t('日足出来高（暗号資産単位）', 'Daily volume (base units)'), rows, 'volume', format.format);
    } else {
      box.append(node('p', t('出来高は未収録。国内円建て価格の算出には使用しません。',
        'Volume is unavailable. This series is not used for domestic JPY prices.'), 'caption'));
    }
    const reference = market.reference_jpy?.[$('asset').value];
    if (reference?.rows.length) {
      bars(box, t('参考円換算（ECB公表日のみ）', 'Indicative JPY (ECB publication days only)'), reference.rows, 'close', jpy);
      const latest = reference.rows.at(-1);
      box.append(node('p', t('国内約定価格とは異なる参考値。USD終値 × JPY/EUR ÷ USD/EUR。', 'Informational conversion, not a domestic trade price. USD close × JPY/EUR ÷ USD/EUR.'), 'caption'),
        node('p', [latest.day, 'ECB JPY/EUR ' + latest.jpy_per_eur, 'USD/EUR ' + latest.usd_per_eur].join(' · ')),
        link(t('ECB為替出典（外部）', 'ECB reference rates (external)'), reference.source_urls[1]));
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
  function compare() {
    $('comparison').hidden = !compared.size;
    $('comparison-table').replaceChildren(table([
      t('銘柄', 'Asset'), t('取扱記載の業者数', 'Reported operators'), t('参考円換算', 'Indicative JPY'),
      t('円換算の対象日（UTC）', 'Conversion date (UTC)'), t('時価総額（USD）', 'Market cap (USD)'), t('国内購入可否', 'Domestic purchase availability'),
    ], [...compared].map(symbol => {
      const reference = referenceFor(symbol);
      return [symbol, reported.get(symbol)?.length ?? 0, jpy(reference?.close), reference?.day, marketCap(symbol), venueEvidence(symbol)];
    })));
    compareIndices($('comparison-chart'), [...compared], history, indexDay, {
      heading: t('30日間のUSD指数比較', '30-day USD index comparison'),
      note: t('初日を100に換算。欠測日は線をつなぎません。', 'Rebased to 100 on day one. Lines break on missing days.'),
      missing,
    });
  }
  function marketCap(symbol) {
    const record = market.market_caps?.[symbol];
    if (!record) return missing;
    const box = node('span', null, 'operator-links');
    box.append(node('span', '$' + format.format(record.amount_usd)),
      ...(symbol === 'FET' ? [node('small', t('Ethereum上の対象残高を基準', 'Based on measured Ethereum balances'))] : []),
      node('small', date(record.time)),
      link(t('CryptoKeyhole 出典', 'CryptoKeyhole source'), record.attribution));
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
  function venueEvidence(symbol) {
    const entries = (registry.venue_notices ?? []).filter(notice => notice.symbol === symbol);
    if (!entries.length) return t('未確認', 'Unverified');
    const evidence = node('span', null, 'operator-links');
    for (const notice of entries) {
      const name = registry.operators.find(operator => operator.id === notice.operator_id)?.name;
      const state = notice.state === 'delisted'
        ? t('取扱廃止 ', 'Delisted ') + notice.date
        : t('公式の現物板取引一覧に掲載 ', 'Listed in official spot order book ') + notice.reviewed_at;
      evidence.append(link([name, state].filter(Boolean).join(' · '), notice.source_url));
    }
    evidence.append(node('small', t('他業者の購入可否は未確認', 'Availability at other venues is unverified')));
    return evidence;
  }
  function search() {
    const term = $('search').value.trim().toLowerCase();
    const operator = $('operator').value;
    const rows = symbols.filter(symbol => (symbol + ' ' + (names.get(symbol) ?? '') + ' ' + (guides[symbol]?.name ?? '')).toLowerCase().includes(term) &&
      (!operator || reported.get(symbol)?.some(venue => venue.id === operator)));
    if ($('market-sort').value === 'venues') {
      rows.sort((a, b) => (reported.get(b)?.length ?? 0) - (reported.get(a)?.length ?? 0) || a.localeCompare(b));
    }
    $('quotes').replaceChildren(table([
      t('銘柄', 'Asset'), t('取扱記載の業者', 'Reported operators'), t('国内現物価格', 'Domestic spot price'),
      t('参考円換算（UTC日付）', 'Indicative JPY (UTC date)'), t('時価総額（USD）', 'Market cap (USD)'), t('購入可否・取引方式', 'Availability and market type'), t('比較', 'Compare'),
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
        reference ? jpy(reference.close) + ' · ' + reference.day : missing, marketCap(symbol), venueEvidence(symbol), checkbox];
    })));
  }
  $('search').addEventListener('input', search);
  $('operator').addEventListener('change', search);
  $('market-sort').addEventListener('change', search);
  search();

  const news = market.news ?? {feed_state: 'unavailable', items: []};
  const choices = symbols.map(symbol => [symbol, symbol]);
  selectOptions($('news-asset'), choices, t('すべての通貨・市場全体', 'All assets and market-wide'));
  selectOptions($('profile-asset'), choices, t('すべての通貨', 'All assets'));
  $('news-status').textContent = news.feed_state === 'observed'
    ? t('金融庁RSS取得 ', 'FSA feed retrieved ') + date(news.retrieved_at)
    : t('金融庁RSSは現在取得できません。', 'The FSA feed is unavailable.');
  function newsCards(parent, entries, empty) {
    parent.replaceChildren();
    for (const entry of entries) {
      const card = node('article', null, 'motion-panel news-note');
      const display = values => values[english ? 1 : 0];
      card.append(node('h2', display(entry.title)));
      card.append(node('p', [
        entry.symbol ?? t('市場全体', 'Market-wide'),
        entry.state === 'published' ? t('公表済み', 'Published')
          : t('有効化前の再検証・新日程未確認', 'Pre-activation re-verification; new date unconfirmed'),
        t('公表 ', 'Published ') + date(entry.published_at),
        t('発生日 ', 'Event date ') + (entry.event_date ?? missing),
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
  function filterNews() {
    const asset = $('news-asset').value;
    const category = $('news-category').value;
    const after = $('news-date').value;
    const selected = news.items.filter(entry => (!asset || entry.symbol === asset) &&
      (!category || entry.category === category) &&
      (!after || (entry.published_at && entry.published_at.slice(0, 10) >= after)));
    newsCards($('news-list'), selected, t('登録済みニュースに該当する項目はありません。', 'No indexed news matches the filters.'));
  }
  for (const id of ['news-asset', 'news-category', 'news-date']) $(id).addEventListener('input', filterNews);
  filterNews();
  const bookCount = market.spreads?.compared.length ?? 0;
  for (const [id, [ja, en, ruleJa, ruleEn]] of Object.entries(signals.rules)) {
    const details = node('details', null, 'motion-panel');
    details.append(node('summary', id + ' · ' + t(ja, en)), node('p', t(ruleJa, ruleEn)));
    if (id === 'CI-S07') {
      details.append(node('p', t('比較済み銘柄 ', 'Symbols compared ') + bookCount +
        t('。約1万円を目安に板を消化し、両会場に事前入金済みと仮定。GMO側の時刻はAPI応答時刻。送金費用・実際の約定は未評価。',
          '. Book depth is evaluated at a target of about ¥10,000 with both venues pre-funded. GMO uses API response time. Transfers and actual fills are unevaluated.'), 'caption'));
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
      details.append(node('p', t('必要データ未接続。未評価。', 'Required observations are pending.')));
    } else {
      const events = signals.events.filter(event => event.id === id).reverse();
      details.append(node('h3', t('検出記録', 'Detections')), table([
        t('銘柄', 'Asset'), t('発生時刻', 'Observed'), t('観測値', 'Values'),
      ], events.map(event => {
        if (id === 'CI-S08') {
          const details = node('span', null, 'operator-links');
          const values = event.values;
          details.append(node('span', t('現物取扱開始 ', 'Spot listing ') +
            (values.listing_day ? values.listing_day + ' JST' : date(values.listing_time * 1000))));
          if (event.sources?.length) details.append(link(t('公式発表', 'Official announcement'), event.sources[0]));
          if (values.observed_change != null) {
            details.append(node('span', t('開始日前後のUSD終値変化 ', 'USD close change around listing date ') + pct(values.observed_change)),
              node('small', date(values.before * 1000) + ' → ' + date(values.after * 1000)),
              link(t('価格指数の出典', 'Price-index source'), market.sources[event.sources[1]]?.attribution ?? event.sources[1]));
          }
          return [event.symbol, date(event.time * 1000), details];
        }
        return [event.symbol, date(event.time * 1000), Object.values(event.values).map(value => format.format(value)).join(' / ')];
      })));
      details.append(node('h3', t('価格推移の検証', 'Forward-return review')), table([
        t('時間', 'Hours'), t('件数', 'Count'), t('上昇確率', 'Win rate'), t('平均', 'Mean'), t('中央値', 'Median'),
        t('最大逆行', 'Max adverse'), 'Wilson 95%', t('対BTC差', 'vs BTC'),
      ], signals.performance[id].map(row => [row.hours, row.count, pct(row.up_probability), pct(row.mean), pct(row.median),
        pct(row.max_adverse), row.wilson_95?.map(pct).join(' – '), pct(row.btc_mean_difference)])));
      const windows = signals.windows;
      if (windows && ['CI-S01', 'CI-S03', 'CI-S06'].includes(id)) {
        details.append(node('h3', t('過去データの期間別比較', 'Retrospective period comparison')));
        details.append(node('p', t('区切りは2026年7月1日 UTC。前半では区切りをまたぐ取引結果を除外。',
          'Split on 1 July 2026 UTC. Outcomes crossing the boundary are excluded from the earlier period.'), 'caption'));
        details.append(table([t('時間', 'Hours'), t('前半件数', 'Earlier count'), t('前半平均', 'Earlier mean'),
          t('後半件数', 'Later count'), t('後半平均', 'Later mean')],
          windows.early[id].map((row, index) => {
            const late = windows.late[id][index];
            return [row.hours, row.count, pct(row.mean), late.count, pct(late.mean)];
          })));
      }
      details.append(node('p', t('手数料控除後の成績は未評価。', 'Net returns after fees are pending.'), 'caption'));
    }
    const forward = signals.forward;
    if (forward) {
      details.append(node('h3', t('前向き検証', 'Prospective tracking')),
        node('p', t('記録件数 ', 'Recorded detections ') + format.format(forward.counts[id]) +
          t('。直近90日の記録が対象。登録後の最初のUTC日足終値を入口とし、完了した期間だけを集計。',
            '. Covers the latest 90 days of detections. Entry uses the first UTC daily close after capture, and only completed horizons count.'), 'caption'));
      details.append(table([t('時間', 'Hours'), t('完了件数', 'Completed count'), t('上昇確率', 'Win rate'),
        t('平均', 'Mean'), t('中央値', 'Median'), t('最大逆行', 'Max adverse'), 'Wilson 95%', t('対BTC差', 'vs BTC')],
        forward.results[id].map(row => [row.hours, row.count, pct(row.up_probability), pct(row.mean), pct(row.median),
          pct(row.max_adverse), row.wilson_95?.map(pct).join(' – '), pct(row.btc_mean_difference)])));
    }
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
  const activity = market.network_activity;
  const cap = market.capitalization;
  const etherSupply = market.ether_supply;
  if (activity || cap || etherSupply) {
    const panel = node('section', null, 'motion-panel');
    panel.append(node('h2', t('Ethereum ネットワーク観測', 'Ethereum network observations')));
    if (activity) {
      panel.append(table([t('UTC日足終了', 'UTC period end'), t('活動アドレス', 'Active addresses'), t('取引数', 'Transactions')],
        [[date(activity.latest.time), format.format(activity.latest.active_addresses), format.format(activity.latest.transactions)]]));
      for (const source of activity.source_urls) {
        panel.append(link(market.sources[source].title, market.sources[source].attribution), document.createTextNode(' · '));
      }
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
  if (Object.keys(tokenActivity).length) {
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
      Object.entries(tokenActivity).map(([metric, record]) => [terms[metric], format.format(record.value), date(record.time),
        link('CryptoKeyhole · CC BY 4.0', record.attribution)])));
    $('onchain').after(panel);
  }
  $('profile-list').append(node('p', t('個別解説・キャラクターは順次制作中です。', 'Individual guides and characters are in production.')));
  const portraits = {
    BTC: ['asset-trio.webp', 0, t('時計仕掛けの探検家と黄金の獅子', 'Clockwork explorer and golden lion')],
    ETH: ['asset-trio.webp', 1, t('水晶の学者と紫水晶の竜', 'Crystal scholar and amethyst dragon')],
    SOL: ['asset-trio.webp', 2, t('飛行レーサーと光速の隼', 'Flight racer and lightspeed falcon')],
    XRP: ['asset-trio-2.webp', 0, t('白銀の橋を持つ案内人と折り鶴', 'Silver bridge keeper and origami crane')],
    ADA: ['asset-trio-2.webp', 1, t('天球儀を持つ技師と知恵のフクロウ', 'Astrolabe engineer and wise owl')],
    DOGE: ['asset-trio-2.webp', 2, t('紫の飛行服を着た案内人と柴犬', 'Purple flight suit and Shiba Inu')],
    LTC: ['asset-trio-3.webp', 0, t('銀の配達員と雪ウサギ', 'Silver courier and snow hare')],
    LINK: ['asset-trio-3.webp', 1, t('オラクル技師と青いオオカミ', 'Oracle engineer and blue wolf')],
    AVAX: ['asset-trio-3.webp', 2, t('雪山の地図職人とユキヒョウ', 'Mountain cartographer and snow leopard')],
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
    ZIL: ['zil.webp', null, t('結晶研究者とエリマキトカゲ', 'Crystal researcher and frilled lizard')],
  };
  const biography = $('profile-list');
  const toggle = node('button', t('アニメーションを一時停止', 'Pause animation'));
  toggle.type = 'button';
  toggle.setAttribute('aria-pressed', 'false');
  toggle.addEventListener('click', () => {
    const paused = biography.dataset.animation !== 'paused';
    biography.dataset.animation = paused ? 'paused' : 'playing';
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = paused ? t('アニメーションを再開', 'Resume animation') : t('アニメーションを一時停止', 'Pause animation');
  });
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
      art.src = new URL('./art/' + file, import.meta.url);
      art.alt = caption;
      art.loading = 'lazy';
      art.decoding = 'async';
      const individual = panel === null;
      art.width = individual ? 512 : 1536;
      art.height = individual ? 512 : 1024;
      portrait.classList.toggle('asset-portrait-single', individual);
      portrait.style.setProperty('--portrait-offset', (-100 * panel) + '%');
      portrait.dataset.character = symbol;
      art.addEventListener('load', () => portrait.style.setProperty('--layer-image', 'url("' + art.src + '")'), {once: true});
      portrait.style.setProperty('--layer-position', (50 * panel) + '%');
      portrait.append(art);
      for (const part of ['hair', 'breath', 'companion', 'blink']) {
        const layer = node('span', null, 'portrait-layer portrait-' + part);
        layer.setAttribute('aria-hidden', 'true');
        portrait.append(layer);
      }
      item.append(portrait);
    }
    for (const paragraph of guide[t('ja', 'en')]) item.append(node('p', paragraph));
    item.append(node('p', t('金融庁登録一覧の取扱記載 ', 'FSA reported handling ') +
      (reported.get(symbol)?.map(venue => venue.name).join(' / ') ?? missing), 'caption'),
      link(t('公式資料・出典（外部）', 'Official sources (external)'), guide.source));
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
    for (const guide of guideSections) guide.hidden = Boolean(selected && guide.dataset.symbol !== selected);
    const namesOnFile = selected ? reported.get(selected) ?? [] : [];
    const related = selected ? news.items.filter(entry => entry.symbol === selected) : [];
    const region = $('profile-news');
    const state = news.release_state?.[selected];
    const empty = state === 'observed'
      ? t('取得したリリース一覧に公開済みの項目はありません。', 'The retrieved release list contains no published items.')
      : state === 'unavailable'
        ? t('この通貨の公式リリースを取得できませんでした。', 'This asset’s official releases could not be retrieved.')
        : t('この通貨のニュース収集範囲は確認中です。', 'News coverage for this asset is unverified.');
    newsCards(region, related, empty);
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
        const notice = node('p', t('公式移行情報 ', 'Official migration information '));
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
