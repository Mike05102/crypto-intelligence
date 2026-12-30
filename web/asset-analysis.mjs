import {coverageReason} from './market-data.mjs';
import {DAY, pricePlot} from './price-chart.mjs';
import {indicators, trailingReturns} from './technical-indicators.mjs';
import {assetSignalDetails, signalLabels} from './signal-methods.mjs';

const sections = {
  chart: {label:['チャート分析', 'Chart analysis'], rules:['CI-S01', 'CI-S06', 'CI-S07']},
  fundamentals: {label:['ファンダメンタルズ', 'Fundamentals'], short:'基礎分析', rules:['CI-S02', 'CI-S03', 'CI-S04', 'CI-S05']},
  news: {label:['最新ニュース', 'Latest news'], rules:['CI-S08']},
};
const colors = ['var(--green)', '#65c9e5', '#f7c575', '#c2a2f7'];
const supplyLabels = {
  arb_circulating: ['流通供給量（財団の算式）', 'Circulating supply (foundation method)'],
  eth_total: ['総供給量（提供元算出）', 'Total supply (provider calculation)'],
  issued_pow: ['累計発行量', 'Cumulative issuance'],
  token_ex_burn: ['焼却先を除くEthereum上の供給量', 'Ethereum supply excluding burn addresses'],
};
const supplyNotes = {
  arb_circulating: ['DAO財庫と未解除の配分を除きます。', 'Excludes the DAO treasury and allocations still locked.'],
  eth_total: ['実行層とコンセンサス層のETHが対象です。一部の日には報酬の推計を含みます。',
    'Covers ETH on both layers. Some days include estimated staking rewards.'],
  issued_pow: ['ブロックから集計した累計発行量です。発行後の焼却は差し引きません。',
    'Sums on-chain issuance, including quantities that were later burned.'],
  token_ex_burn: ['発行元、財庫、権利確定中の残高も含むため、市場で流通する量とは異なります。',
    'Includes issuer, treasury and vesting balances, which can be outside the tradable float.'],
};

// Same-source, same-observation market capitalization and circulating supply.
export function fundamentalTicker(market, symbol) {
  const q = market.latest_tickers?.[symbol];
  const time = Date.parse(q?.time), retrieved = Date.parse(q?.retrieved_at), built = Date.parse(market.built_at);
  if (q?.source_url !== 'https://api.alternative.me/v2/ticker/?limit=0' ||
      ![time,retrieved,built].every(Number.isFinite) || time > retrieved || retrieved > built ||
      ![q.amount_usd,q.reported_circulating,q.cap_usd].every(v=>Number.isFinite(v)&&v>0) ||
      Math.abs(q.amount_usd*q.reported_circulating-q.cap_usd) > .02*Math.max(q.amount_usd*q.reported_circulating,q.cap_usd)) return null;
  return q;
}

export function mountAssetAnalysis(market, ui) {
  const {node, table, t, date, format, pct, link, $, names, symbols, guideNames,
    chartLabels, periodControl, loadHistory, priceReference, assetNews} = ui;
  const picker = $('signal-asset');
  const signalPicker = $('asset-signal-choice');
  const sectionPicker = $('analysis-sections');
  const panel = $('asset-analysis-panel');
  for (const symbol of symbols) {
    const option = node('option', symbol + ' · ' + (guideNames[symbol]?.name ?? names.get(symbol) ?? symbol));
    option.value = symbol;
    picker.append(option);
  }
  const signalOptions = new Map();
  const overview = node('option', t('選択する', 'Select a signal'));
  overview.value = '';
  signalPicker.append(overview);
  for (const [id, labels] of Object.entries(signalLabels)) {
    const option = node('option', t(...labels));
    option.value = id;
    signalOptions.set(id, Object.keys(sections).find(key => sections[key].rules.includes(id)));
    signalPicker.append(option);
  }

  let selection = {symbol:'', section:''};
  let range = 90;
  let generation = 0;
  const liveReadings = [];
  document.addEventListener('ci-market-observations', () => liveReadings.forEach(refresh => refresh()));
  const archiveRequests = new Map();
  const usd = amount => '$' + format.format(amount);
  const numeric = new Intl.NumberFormat(document.documentElement.lang, {maximumFractionDigits:2});
  const displayValue = (value, unit) => t('観測 ', 'Observed ') + format.format(value) + ' ' + unit;


  function chartBlock(host, title, unit, data, start, end, options = {}) {
    if (!data.some(series => series.rows.length)) return false;
    host.append(node('h3', title));
    pricePlot(host, data, {...chartLabels(title, unit, options.value ?? format.format), start, end, ...options});
    return true;
  }

  function loadArchive(path, rows) {
    if (!archiveRequests.has(path)) archiveRequests.set(path,
      fetch(new URL(path, import.meta.url)).then(response => {
        if (!response.ok) throw Error('Observation archive unavailable');
        return response.json();
      }).then(document => {
        if (document.version !== 1 || !Array.isArray(document[rows])) throw Error('Unknown observation archive');
        return document[rows];
      }).catch(error => { archiveRequests.delete(path); throw error; }));
    return archiveRequests.get(path);
  }

  function observationAxis(start, end) {
    const days = new Intl.DateTimeFormat(document.documentElement.lang,
      {month:'numeric', day:'numeric', timeZone:'Asia/Tokyo'});
    const axis = end - start <= DAY ? new Intl.DateTimeFormat(document.documentElement.lang,
      {hour:'numeric', minute:'2-digit', hourCycle:'h23', timeZone:'Asia/Tokyo'}) : days;
    return seconds => axis.format(seconds * 1000);
  }

  async function referenceChart(symbol, host, revision) {
    const archive = market.reference_archive;
    if (!archive?.path || !(archive.by_asset?.[symbol] > 0)) return;
    const waiting = node('p', t('保存済みの参考価格を取得中', 'Loading saved reference prices'), 'caption');
    host.append(waiting);
    let observations;
    try { observations = await loadArchive(archive.path, 'observations'); }
    catch {
      if (revision === generation) host.append(node('p', t('参考価格の履歴を取得できませんでした。',
        'Saved reference prices could not be retrieved.'), 'caption'));
      return;
    } finally { waiting.remove(); }
    if (revision !== generation) return;
    const slot = archive.slot_hours * 3600;
    const points = [];
    for (const observation of observations) {
      const price = observation.prices[symbol];
      if (!price) continue;
      const time = Date.parse(observation.time) / 1000;
      const previous = points.at(-1)?.end;
      points.push({end:time, value:price[0], display:t(price[1] + '市場', price[1] + ' venues'),
        breakBefore:previous != null && Math.floor(time / slot) - Math.floor(previous / slot) > 1});
    }
    if (!points.length) return;
    const end = points.at(-1).end;
    const visible = points.filter(row => row.end >= end - range * DAY);
    const controls = node('div');
    periodControl(controls, range, next => { range = next; render(); });
    host.append(controls);
    const title = t('参考価格の観測履歴', 'Observed reference price history');
    const start = visible[0].end;
    const day = observationAxis(start, end);
    chartBlock(host, title, 'USD', [{rows:visible, label:t('参考価格', 'Reference price'), color:colors[0]}],
      start, end, {value:usd, day, minimumSpan:slot});
    const source = node('details', null, 'signal-evidence-method');
    source.append(node('summary', t('出典・観測方法', 'Source and method')),
      node('p', t('6時間枠に保存した複数市場のUSD中央値です。時刻は日本時間で、空白は未観測の区間です。',
        'USD multi-venue medians saved in six-hour windows. Times are in JST, with gaps for missing observations.'), 'caption'),
      link('CoinSpectrum · CC BY 4.0', market.sources[archive.source_url]?.attribution ?? archive.source_url));
    host.append(source);
  }

  async function turnoverChart(symbol, host, details, revision, baseline) {
    const archive = market.turnover_archive;
    if (!archive?.path || !archive.by_asset?.[symbol]) return;
    let rows;
    try { rows = await loadArchive(archive.path, 'rows'); }
    catch {
      if (revision === generation) host.append(node('p', t('保存した出来高の履歴を取得できません。',
        'Saved turnover history could not be retrieved.'), 'caption'));
      return;
    }
    if (revision !== generation) return;
    const slot = archive.slot_hours * 3600;
    const points = rows.flatMap(row => row.values[symbol]
      ? [{end:row.observed, value:row.values[symbol][1], display:t(row.values[symbol][2] + '市場', row.values[symbol][2] + ' venues')}]
      : []);
    const end = points.at(-1)?.end;
    const visible = points.filter(row => row.end >= end - range * DAY);
    if (!visible.length) return;
    const title = t('参考24時間出来高の推移', 'Reference 24-hour turnover');
    const start = visible[0].end;
    const day = observationAxis(start, end);
    chartBlock(host, title, 'USD', [{rows:visible, color:colors[1]}], start - slot / 2, end + slot / 2,
      {bars:true, barInterval:slot, minimumSpan:slot, value:usd, day,
        references:baseline > 0 ? [{value:baseline}] : []});
    details.append(node('p', t('各棒はその時刻までの24時間集計です。観測間隔は約6時間で、期間が重なるため棒の値は合算できません。',
      'Each bar is a trailing 24-hour total. Observations are about six hours apart, so the windows overlap.'), 'caption'),
      link('CoinSpectrum · CC BY 4.0', market.sources[archive.source_url].attribution));
    if (baseline > 0) details.append(node('p', t('破線は最新公表値の30日中央値です。',
      'The dashed line shows the latest published 30-day median.'), 'caption'));
    const initial = rows.find(row => row.observed >= start && row.values[symbol])?.values[symbol][0];
    if (initial > 0 && visible.length > 1) {
      const returns = rows.flatMap(row => row.observed >= start && row.values[symbol] ?
        [{end:row.observed,value:row.values[symbol][0] / initial - 1}] : []);
      returns.forEach((point, index) => {
        if (index) point.breakBefore = Math.floor(point.end / slot) - Math.floor(returns[index-1].end / slot) > 1;
      });
      chartBlock(details, t('同じ観測時刻のUSD参考価格変化', 'Reference USD price change at the same observations'), '%',
        [{rows:returns,color:colors[0]}], start, end, {value:pct,axis:pct,day,signed:true,references:[{value:0}]});
    }
  }

  async function charts(symbol, host, revision) {
    const context = node('details', null, 'signal-evidence-method');
    context.append(node('summary', t('観測条件・出典', 'Observation conditions and sources')));
    const alias = market.price_series_aliases?.[symbol];
    const chartSymbol = alias?.symbol ?? symbol;
    const series = market.history[chartSymbol] ?? market.chart_history?.[chartSymbol];
    if (series?.display_only) {
      const cutoff = series.rows.at(-1)?.end;
      const archived = series.archive_kind === 'saved_primary';
      context.append(node('p', archived
        ? t('通常の履歴が取得できないため、保存済の確定UTC日足をチャート専用に表示します。現在価格・シグナル・時価評価に使用しません。',
          'The primary history is unavailable. This chart uses saved closed UTC days only, not current prices, signal evaluations or market-cap estimates.')
        : t('通常の価格履歴が取得できないため、別の公開資料の確定UTC日足をチャート専用に表示します。シグナルの過去検証や時価評価には使用しません。', 'The primary history is unavailable. This chart uses a separate public record of closed UTC days, not the research backtests or market-cap estimates.'), 'caption'));
      const notice = node('p', t('保存日足（参考）', 'Saved daily closes (reference)'), 'caption');
      if (archived) notice.setAttribute('data-chart-archive-symbol',chartSymbol);
      notice.append(' · ', link(series.publisher + ' (' + series.license + ')', series.attribution), ' · ',
        cutoff ? date(cutoff * 1000) : '—');
      context.append(node('p', t('取得 ', 'Retrieved ') + date(Date.parse(series.retrieved_at)), 'caption'));
      host.append(notice);
    }
    if (alias) {
      const aliasLine = node('p', t('旧TON名の日足', 'Daily prices under the former TON name') + ' · ', 'caption');
      aliasLine.append(link(t('名称変更の出典', 'Native asset identity'), alias.identity_source));
      host.append(aliasLine);
    }
    const seriesHost = node('div');
    const coverage = market.quote_audit?.by_asset?.[symbol];
    if (coverage?.price === 'unavailable') {
      host.append(node('p', t('参考価格は未収録', 'Live reference unavailable'), 'caption'));
      context.append(node('p', coverageReason(t, coverage.live), 'caption'));
      if (coverage.live !== coverage.snapshot) context.append(node('p', t('銘柄別データ。', 'Asset snapshot. ') +
        coverageReason(t, coverage.snapshot), 'caption'));
    }
    if (!series?.rows?.length) {
      host.append(priceReference(symbol, {includeTurnover:false}),
        node('p', t('日足履歴は未収録です。', 'Daily price history is unavailable.'), 'caption'));
      await referenceChart(symbol, host, revision);
      if (revision === generation && context.childElementCount > 1) host.append(context);
      return;
    }
    const periods = node('div');
    periodControl(periods, range, next => { range = next; render(); });
    const loading = node('p', t('価格履歴を取得中', 'Loading price history'), 'caption');
    host.append(periods, seriesHost, loading);
    let rows;
    try {
      rows = await loadHistory(symbol);
      if (revision !== generation) return;
    } catch {
      if (revision !== generation) return;
      rows = series.rows;
      seriesHost.append(node('p', t('全履歴の取得に失敗しました。公開データに含まれる直近値を表示します。',
        'Full history could not be retrieved. Recent published observations are shown.'), 'caption'));
    } finally { loading.remove(); }
    if (!rows.length) return;
    const end = rows.at(-1).end;
    const start = Math.max(rows[0].end, end - (range - 1) * DAY);
    const technical = indicators(rows);
    const visible = readings => readings.filter(row => row.end >= start);
    const value = series.currency === 'USD' ? usd : amount => '¥' + format.format(amount);
    const movingPeriods = [20, 50, 200];
    const overlay = movingPeriods.map((days, index) => ({rows:visible(technical.sma[days]),
      color:colors[index + 1], label:'SMA ' + days, readout:false}));
    const returns = trailingReturns(rows);
    const latest = points => points.at(-1)?.end === end ? points.at(-1).value : null;
    const currentRsi = latest(technical.rsi);
    const macdValue = latest(technical.macd);
    const signalValue = latest(technical.signal);
    const signedPct = v => v == null ? '—' : (v > 0 ? '+' : '') + pct(v);
    const overview = node('dl', null, 'signal-figures analysis-at-a-glance');
    for (const [label,reading] of [
      [t('確定終値', 'Last close'), value(rows.at(-1).close)],
      [t('7日騰落率', '7-day change'), signedPct(returns[7])],
      [t('30日騰落率', '30-day change'), signedPct(returns[30])],
    ]) {
      const metric = node('div');
      metric.append(node('dt', label), node('dd', reading));
      overview.append(metric);
    }
    seriesHost.append(overview, node('p', date(end * 1000) + ' · ' +
      t('確定日足', 'Confirmed daily close'), 'caption'));
    const technicalDetails = context;
    technicalDetails.querySelector('summary').textContent = t('指標・観測方法・出典', 'Indicators, methods and sources');
    technicalDetails.append(
      table([t('指標', 'Metric'), t('観測値', 'Value'), t('読み方', 'Interpretation')], [
        ...Object.entries(returns).map(([days, change]) => [
          days + t('日騰落率', '-day return'), signedPct(change),
          change == null ? t('連続日足不足', 'Insufficient consecutive closes') : t('確定終値同士の比較', 'Confirmed close-to-close return')]),
        ['RSI (14)', currentRsi == null ? '—' : numeric.format(currentRsi),
          currentRsi == null ? t('観測不足', 'Insufficient history') : currentRsi >= 70 ? t('70以上：上昇の勢いが強い', '70 or higher: strong upward momentum') : currentRsi <= 30 ? t('30以下：下落の勢いが強い', '30 or lower: strong downward momentum') : t('30〜70の範囲', 'Between 30 and 70')],
        ['MACD − Signal', macdValue == null || signalValue == null ? '—' : value(macdValue - signalValue),
          macdValue == null || signalValue == null ? t('観測不足', 'Insufficient history') : macdValue > signalValue ? t('MACDがシグナル線より上', 'MACD above signal line') : macdValue < signalValue ? t('MACDがシグナル線より下', 'MACD below signal line') : t('両線が一致', 'Lines equal')]
      ]), node('p', t('全指標は上記の確定日足時点。将来の価格や売買の推奨を示すものではありません。',
        'All metrics use the confirmed daily close shown above. They do not predict prices or recommend trades.'), 'caption'));
    technicalDetails.append(table([t('移動平均','Moving average'), t('終値との乖離率','Distance from close')],
      movingPeriods.map(days => {
        const avg = technical.sma[days].at(-1);
        return ['SMA ' + days, avg?.end === end ? pct(rows.at(-1).close / avg.value - 1) : '—'];
      })));
    const plots = [{rows:visible(rows.map(row => ({end:row.end, value:row.close}))), color:colors[0], label:t('終値', 'Close')}, ...overlay];
    chartBlock(seriesHost, t('終値・移動平均', 'Close and moving averages'), series.currency, plots, start, end, {value});
    const legend = node('ul', null, 'analysis-legend');
    for (const series of plots.filter(line => line.rows.length)) {
      const entry = node('li', series.label);
      entry.style.setProperty('--series-color', series.color);
      legend.append(entry);
    }
    const chart = seriesHost.querySelector('svg');
    if (chart) chart.before(legend);
    technicalDetails.append(link(t('日足の出典', 'Daily price source'), market.sources[series.source_url]?.attribution ?? series.source_url));

    const traded = visible(rows).filter(row => row.volume != null);
    if (traded.length) {
      chartBlock(seriesHost, t('日足出来高', 'Daily volume'), symbol,
        [{rows:traded.map(row => ({end:row.end, value:row.volume})), color:colors[1]}], start, end, {bars:true});
    }

    const axis = v => numeric.format(v);
    const rsi = chartBlock(seriesHost, 'RSI (14)', '%', [{rows:visible(technical.rsi), color:colors[3]}],
      start, end, {axis, domain:[0,100], references:[{value:30}, {value:70}], value:axis});
    if (rsi) technicalDetails.append(node('p', t('直近の値動きの強さを0〜100で表示。目安は30と70です。',
      'Recent momentum on a 0–100 scale, with reference lines at 30 and 70.'), 'caption'));
    const macd = chartBlock(seriesHost, 'MACD (12, 26, 9)', series.currency,
      [{rows:visible(technical.macd), color:colors[1], label:'MACD'},
        {rows:visible(technical.signal), color:colors[2], label:'Signal'}],
      start, end, {signed:true, references:[{value:0}], value, axis});
    if (macd) technicalDetails.append(node('p', t('青は12日・26日指数移動平均の差。黄はその9日指数移動平均。',
      'Blue is the 12-day minus 26-day exponential moving average. Yellow is its nine-day exponential average.'), 'caption'));
    if (!rsi || !macd) technicalDetails.append(node('p', t('連続した日足が不足している指標は表示しません。',
      'Indicators need uninterrupted daily closes before they can be shown.'), 'caption'));
    seriesHost.append(technicalDetails);
  }

  function fundamentals(symbol, host) {
    const guide = guideNames[symbol];
    const cap = market.market_caps?.[symbol];
    const network = market.network_activities?.[symbol];
    const chain = market.chain_activity?.[symbol];
    const activities = [chain && network?.scope === chain.scope ? null : network, chain].filter(Boolean);
    const activityName = activity => activity.chain ?? (activity.scope === 'ethereum_token_transfers'
      ? t('Ethereum上のトークン移転', 'Ethereum token transfers') : t('ネイティブチェーン', 'Native chain'));
    const context = node('details', null, 'signal-evidence-method');
    context.append(node('summary', t('観測の詳細・出典', 'Observation details and sources')));
    const supply = market.supplies?.[symbol];
    const ticker = fundamentalTicker(market, symbol);
    const compact = new Intl.NumberFormat(document.documentElement.lang,
      {notation:'compact', maximumSignificantDigits:4});
    const rows = [];
    const figure = (parent, title, reading, key) => {
      const cell = node('div');
      cell.dataset.metric = key;
      cell.append(node('dt',title),node('dd',reading));
      parent.append(cell);
    };
    // The fundamental case is visible immediately: what the asset does,
    // market size and supply, and actual network activity where observed.
    if (guide) {
      host.append(node('h3',t('何に使う？','What is it for?')));
      host.append(node('p',t(guide.ja,guide.en)[2],'fundamental-purpose'));
    }
    const metrics = node('dl',null,'signal-figures fundamental-figures');
    if (ticker) {
      figure(metrics,t('時価総額','Market cap'),'$'+compact.format(ticker.cap_usd),'market-cap');
      figure(metrics,t('流通量','Circulating supply'),compact.format(ticker.reported_circulating)+' '+symbol,'circulating');
      const source = market.sources[ticker.source_url]?.attribution ?? 'https://alternative.me/crypto/api/';
      rows.push([t('提供元の時価総額','Provider market cap'),usd(ticker.cap_usd),date(ticker.time),link('Alternative.me',source)],
        [t('提供元の流通量','Provider circulating supply'),format.format(ticker.reported_circulating)+' '+symbol,date(ticker.time),link('Alternative.me',source)]);
    } else {
      figure(metrics,t('時価評価','Market valuation'),cap?.amount_usd>0?(cap.estimated?t('約 ','≈ '):'')+'$'+compact.format(cap.amount_usd):'—','market-cap');
      figure(metrics,t('供給量','Supply'),supply?.amount>0?compact.format(supply.amount)+' '+symbol:'—','supply');
    }
    if(cap) rows.push([t('時価評価', 'Market valuation'), (cap.estimated ? t('推計 ', 'Estimated ') : '') + usd(cap.amount_usd),
      date(cap.time), link(t('出典', 'Source'), cap.attribution)]);
    if(supply) rows.push([t(...supplyLabels[supply.scope]), format.format(supply.amount)+' '+symbol,
      date(supply.time),link('CryptoKeyhole',supply.attribution)]);
    host.append(node('h3',t('規模・供給','Market size and supply')),metrics);
    if(ticker) host.append(node('p', date(ticker.time), 'fundamental-date'));
    host.append(node('h3',t('ネットワーク利用','Network activity')));
    const validActivities = activities.filter(activity=>activity?.latest&&
      Number.isFinite(activity.latest.active_addresses)&&Number.isFinite(activity.latest.transactions));
    if (!validActivities.length) host.append(node('p',t('実測データなし','No observations available'),'fundamental-date'));
    for (const activity of validActivities) {
      const source = activity.source_urls[0], scope = activityName(activity), observed = activity.latest;
      const hint = activity.stale ? t(' · 3日以上前', ' · more than 3 days old') : '';
      const senderLabel=activity.chain?t('送信アドレス','Sending addresses'):t('活動アドレス','Active addresses');
      const txLabel=activity.scope==='ethereum_token_transfers'?t('移転件数','Transfer events'):t('取引件数','Transactions');
      if(validActivities.length>1)host.append(node('h4',scope));
      const figures=node('dl',null,'signal-figures fundamental-figures');
      figure(figures,senderLabel,compact.format(observed.active_addresses),'addresses');
      figure(figures,txLabel,compact.format(observed.transactions),'transactions');
      host.append(figures,node('p',date(observed.time),'fundamental-date'));
      rows.push([scope,senderLabel+' '+format.format(observed.active_addresses)+' · '+txLabel+' '+format.format(observed.transactions),
        date(observed.time)+hint,link(activity.chain?'growthepie':t('出典','Source'),market.sources[source]?.attribution??source)]);
    }
    if (rows.length) context.append(table([t('指標','Metric'),t('観測値','Measurement'),t('観測時点','Observed'),t('出典','Source')],rows));
    if (cap?.recent?.length > 1) {
      const points = cap.recent.map(row => ({end:row.end,value:row.amount_usd}));
      const title = cap.estimated ? t('推計時価評価の推移', 'Estimated market valuation over time') :
        t('提供元の時価評価の推移', 'Provider market valuation over time');
      chartBlock(host, title, 'USD', [{rows:points, color:colors[1]}], points[0].end, points.at(-1).end, {value:usd});
      if (cap.quote_terms) context.append(node('p', t('同じUTC日の発行量と日末15分以内の参考価格を掛けた推計です。',
        'Estimate uses the same UTC day’s issued supply and a reference quote sampled within 15 minutes of the close.'), 'caption'),
        link('Data from Alternative.me', cap.quote_terms));
      else if (cap.estimated) context.append(node('p', t('同じUTC日足の発行量とUSD終値を掛けた推計です。',
        'Estimate uses issued supply multiplied by the USD close on the same UTC daily boundary.'), 'caption'),
        link(t('USD日足の出典', 'USD daily close source'), market.sources[cap.price_source]?.attribution ?? cap.price_source));
    }
    for (const activity of activities) {
      if (!(activity.daily?.length > 1)) continue;
      const dates = activity.daily.map(row => Date.parse(row.time) / 1000);
      const dailyAxis = new Intl.DateTimeFormat(document.documentElement.lang,
        {month:'numeric', day:'numeric', timeZone:'UTC'});
      const token = activity.scope === 'ethereum_token_transfers';
      const fortnight = activity.daily.slice(-14);
      const end = dates.at(-1);
      const contiguous = fortnight.length === 14 && dates.slice(-14).every((stamp, i) => stamp === end - (13 - i) * DAY);
      if (contiguous && fortnight.every(row => Number.isFinite(row.active_addresses) && Number.isFinite(row.transactions))) {
        const summarize = (rows, key, scale) => rows.reduce((sum, row) => sum + row[key], 0) / scale;
        const prior = fortnight.slice(0,7);
        const recent = fortnight.slice(7);
        const readings = [
          [activity.chain ? t('1日平均送信アドレス', 'Average daily senders') :
            t('1日平均活動アドレス', 'Average daily active addresses'), 'active_addresses', 7],
          [token ? t('7日間の移転イベント数', 'Transfer events in seven days') :
            t('7日間の取引件数', 'Transactions in seven days'), 'transactions', 1],
        ].map(([title, key, scale]) => {
          const previous = summarize(prior, key, scale);
          const current = summarize(recent, key, scale);
          return [title, format.format(current), format.format(previous), previous > 0 ? pct(current / previous - 1) : '—'];
        });
        const range = (start, finish) => dailyAxis.format((end - start * DAY) * 1000) + '–' +
          dailyAxis.format((end - finish * DAY) * 1000) + ' UTC';
        const weekly=node('dl',null,'signal-figures fundamental-figures');
        readings.forEach(([title,current,previous,change],i)=>figure(weekly,title+' '+t('前週比','weekly change'),change,'weekly-'+i));
        host.append(node('h4',t('直近7日 vs 前7日','Last 7 days vs prior 7 days')+(activities.length>1?' · '+activityName(activity):'')),weekly);
        context.append(table([t('指標','Metric'),t('直近7日','Last 7 days'),t('前7日','Prior 7 days'),t('前週比','Change')],readings));
        context.append(node('p', t('対象期間：', 'Periods: ') + range(7,1) + ' / ' + range(14,8), 'caption'),
          node('p', t('複数日に利用した同一アドレスは各日で集計します。',
          'Sender counts are daily averages. A sender active on several days can be counted on each day.'), 'caption'));
      }
      const definition = token ? t('Ethereum契約上の移転イベントと、その送受信に関わったアドレスです。別チェーンの活動は対象外です。',
        'Counts transfer events and participating addresses on the Ethereum contract. Activity on other chains is excluded.') :
        activity.chain ? t('送信アドレスはUTC日ごとに重複を除いた数です。ひとりが複数のアドレスを利用できます。',
          'Senders are deduplicated each UTC day. A person can use more than one address.') :
          t('ネイティブチェーン上の取引と活動アドレスです。チェーンごとの定義は各出典で確認できます。',
            'Covers native chain transactions and active addresses. Each source gives the chain-specific definition.');
      context.append(node('p', definition, 'caption'));
      for (const source of activity.source_urls) {
        const record = market.sources[source];
        if (record) context.append(link(activity.chain ? 'Source: growthepie · CC BY 4.0' : record.title, record.attribution ?? source), ' ');
      }
    }
    if (guide) {
      const background = node('details');
      background.append(node('summary', t('技術・用途・背景', 'Technology, uses and background')));
      const labels = [t('歴史', 'History'), t('技術', 'Technology'), t('用途と供給', 'Use and supply'), t('強みとリスク', 'Strengths and risks')];
      t(guide.ja, guide.en).forEach((paragraph, index) => background.append(node('h3', labels[index]), node('p', paragraph)));
      background.append(link(t('プロジェクト公式資料', 'Project documentation'), guide.source),
        document.createTextNode(' · '), link(t('通貨紹介へ', 'Open asset guide'), '#profiles/' + encodeURIComponent(symbol)));
      host.append(background);
    }
    const adoption = market.news.items.filter(entry => entry.symbol === symbol && entry.category === 'adoption');
    if (adoption.length) {
      host.append(node('h3', t('企業採用と提携', 'Adoption and partnerships')));
      const updates = node('ul', null, 'adoption-links');
      for (const entry of adoption) {
        const item = node('li');
        item.append(link(t(...entry.title), entry.url));
        updates.append(item);
      }
      host.append(updates);
    }
    if (context.childElementCount > 1) host.append(context);
  }

  function renderingState() {
    const [, asset, section, rule] = location.hash.split('/');
    const candidate = symbols.find(symbol => encodeURIComponent(symbol) === asset);
    return {symbol:candidate ?? (selection.symbol || 'BTC'),
      section:Object.hasOwn(sections, section) ? section : selection.section || 'chart', rule};
  }
  function navigate(symbol, section, rule) {
    const route = '#signals/' + encodeURIComponent(symbol) + '/' + section + (rule ? '/' + rule : '');
    if (location.hash !== route) location.hash = route;
    else render();
  }
  const buttons = {};
  for (const [id, {label, short}] of Object.entries(sections)) {
    const button = node('button', t(short ?? label[0], label[1]));
    if (short) button.setAttribute('aria-label', t(...label));
    button.type = 'button';
    button.onclick = () => navigate(picker.value, id);
    buttons[id] = button;
    sectionPicker.append(button);
  }
  picker.addEventListener('change', () => navigate(picker.value, selection.section, signalPicker.value));
  signalPicker.addEventListener('change', () =>
    navigate(picker.value, signalOptions.get(signalPicker.value) ?? selection.section, signalPicker.value));

  function render(event) {
    if ($('signals').hidden || $('asset-view').hidden) return;
    const next = renderingState();
    if (!symbols.includes(next.symbol)) next.symbol = symbols.includes('BTC') ? 'BTC' : symbols[0];
    selection = next;
    const {symbol, section, rule} = selection;
    const revision = ++generation;
    liveReadings.length = 0;
    picker.value = symbol;
    for (const [id, button] of Object.entries(buttons)) button.setAttribute('aria-pressed', String(id === section));
    const {label, rules} = sections[section];
    const selected = rules.includes(rule);
    signalPicker.value = selected ? rule : '';
    if (selected) {
      const evidenceUI = {...ui, supplyLabels, supplyNotes, trackLiveReading:refresh => liveReadings.push(refresh),
        savedTurnover:(asset, target, details, baseline) => void turnoverChart(asset, target, details, revision, baseline)};
      panel.replaceChildren(assetSignalDetails(market, evidenceUI, symbol, [rule]));
      return;
    }
    const body = node('section', null, 'asset-analysis-content');
    body.tabIndex = -1;
    body.append(node('h2', symbol + ' · ' + t(...label)));
    panel.replaceChildren(body);
    if (section === 'chart') charts(symbol, body, revision);
    if (section === 'fundamentals') fundamentals(symbol, body);
    if (section === 'news') assetNews(body, symbol);
    if (event && rule === 'content') {
      body.focus({preventScroll:true});
      body.scrollIntoView({block:'start'});
    }
  }
  addEventListener('hashchange', render);
  render();
}
