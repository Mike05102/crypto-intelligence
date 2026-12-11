import {coverageReason} from './market-data.mjs';
import {DAY, pricePlot} from './price-chart.mjs';
import {indicators, trailingReturns} from './technical-indicators.mjs';
import {assetSignalDetails} from './signal-methods.mjs';

const sections = {
  chart: {label:['チャート分析', 'Chart analysis'], rules:['CI-S01', 'CI-S06', 'CI-S07']},
  fundamentals: {label:['ファンダメンタルズ', 'Fundamentals'], rules:['CI-S02', 'CI-S03', 'CI-S04', 'CI-S05']},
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

export function mountAssetAnalysis(market, ui) {
  const {node, table, t, date, format, pct, link, $, names, symbols, guideNames,
    chartLabels, periodControl, loadHistory, priceReference, availability, assetNews, topicComparison} = ui;
  const picker = $('signal-asset');
  const sectionPicker = $('analysis-sections');
  const panel = $('asset-analysis-panel');
  for (const symbol of symbols) {
    const option = node('option', symbol + ' · ' + (guideNames[symbol]?.name ?? names.get(symbol) ?? symbol));
    option.value = symbol;
    picker.append(option);
  }

  let selection = {symbol:'', section:''};
  let range = 90;
  let generation = 0;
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

  function observationAxis(host, start, end) {
    const days = new Intl.DateTimeFormat(document.documentElement.lang,
      {month:'numeric', day:'numeric', timeZone:'Asia/Tokyo'});
    const axis = end - start <= DAY ? new Intl.DateTimeFormat(document.documentElement.lang,
      {hour:'numeric', minute:'2-digit', hourCycle:'h23', timeZone:'Asia/Tokyo'}) : days;
    host.append(node('p', days.formatRange(start * 1000, end * 1000) + ' · JST', 'caption'));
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
    const day = observationAxis(host, start, end);
    chartBlock(host, title, 'USD', [{rows:visible, label:t('参考価格', 'Reference price'), color:colors[0]}],
      start, end, {value:usd, day, minimumSpan:slot});
    host.append(node('p', t('6時間枠に保存した複数市場のUSD中央値です。時刻は日本時間で、空白は未観測の区間です。',
      'USD multi-venue medians saved in six-hour windows. Times are in JST, with gaps for missing observations.'), 'caption'),
      link('CoinSpectrum · CC BY 4.0', market.sources[archive.source_url]?.attribution ?? archive.source_url));
  }

  async function turnoverChart(symbol, host, revision) {
    const archive = market.turnover_archive;
    if (!archive?.path || !(archive.by_asset?.[symbol] > 1)) return;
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
    const title = t('保存した24時間出来高の推移', 'Saved rolling 24-hour turnover');
    const start = visible[0].end;
    const day = observationAxis(host, start, end);
    chartBlock(host, title, 'USD', [{rows:visible, color:colors[1]}], start - slot / 2, end + slot / 2,
      {bars:true, barInterval:slot, minimumSpan:slot, value:usd, day});
    host.append(node('p', t('各棒はその時刻までの24時間集計です。観測間隔は約6時間で、期間が重なるため棒の値は合算できません。',
      'Each bar is a trailing 24-hour total. Observations are about six hours apart, so the windows overlap.'), 'caption'),
      link('CoinSpectrum · CC BY 4.0', market.sources[archive.source_url].attribution));
  }

  function rollingVolume(host, symbol, volume) {
    if (!volume) {
      const check = market.quote_audit?.by_asset?.[symbol];
      host.append(node('p', t('現在の24時間出来高は未収録。', 'Current 24-hour turnover is unavailable. ') +
        coverageReason(t, check?.turnover), 'caption'));
      const last = market.turnover_archive?.previous?.[symbol];
      if (last) host.append(node('h3', t('最後に保存した24時間出来高', 'Last saved 24-hour turnover')),
        node('p', usd(last.volume_usd_24h) + ' · ' + date(last.time * 1000), 'caption'),
        link('CoinSpectrum · CC BY 4.0', market.sources[last.source_url].attribution));
      return;
    }
    host.append(node('h3', t('直近24時間の現物出来高', 'Rolling 24-hour spot turnover')),
      node('p', usd(volume.volume_usd_24h) + ' · ' + date(volume.time), 'caption'));
    if (volume.volume_median_usd_30d > 0) {
      const baseline = volume.volume_median_usd_30d;
      host.append(table([t('観測値', 'Observation'), t('USD', 'USD')],
        [[t('24時間の複数市場集計', '24-hour multi-market total'), usd(volume.volume_usd_24h)],
          [t('過去30日の中央値', '30-day median'), usd(baseline)],
          [t('中央値比', 'Ratio to median'), numeric.format(volume.volume_usd_24h / baseline) + '×']]));
    }
    host.append(link('CoinSpectrum · CC BY 4.0', market.sources[volume.source_url].attribution));
  }

  async function charts(symbol, host, revision) {
    const alias = market.price_series_aliases?.[symbol];
    const series = market.history[alias?.symbol ?? symbol];
    if (alias) host.append(node('p', t('同じネイティブ資産の旧TON名で配信される日足を使用。',
      'Daily closes are provided under the former TON name of the same native asset.'), 'caption'),
      link(t('名称変更の出典', 'Native asset identity'), alias.identity_source));
    const volume = market.rolling_turnover?.[symbol];
    const seriesHost = node('div');
    const coverage = market.quote_audit?.by_asset?.[symbol];
    if (coverage?.price === 'unavailable') {
      const status = node('p', t('参考価格は未収録。', 'Live reference is unavailable. ') + coverageReason(t, coverage.live), 'caption');
      host.append(status);
      if (coverage.live !== coverage.snapshot) host.append(node('p', t('銘柄別データ。', 'Asset snapshot. ') +
        coverageReason(t, coverage.snapshot), 'caption'));
    }
    if (!series?.rows?.length) {
      host.append(priceReference(symbol, {includeTurnover:false}),
        node('p', t('日足履歴は未収録です。', 'Daily price history is unavailable.'), 'caption'));
      await referenceChart(symbol, host, revision);
      if (revision === generation) {
        rollingVolume(host, symbol, volume);
        await turnoverChart(symbol, host, revision);
      }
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
      color:colors[index + 1], label:'SMA ' + days}));
    const last = rows.at(-1).close;
    seriesHost.append(node('p', value(last), 'chart-price'), node('p', date(end * 1000), 'caption'));
    const returns = trailingReturns(rows);
    const latest = points => points.at(-1)?.end === end ? points.at(-1).value : null;
    const currentRsi = latest(technical.rsi);
    const macdValue = latest(technical.macd);
    const signalValue = latest(technical.signal);
    const signedPct = v => v == null ? '—' : (v > 0 ? '+' : '') + pct(v);
    seriesHost.append(node('h3', t('価格変化と現在のテクニカル指標', 'Price changes and current technical indicators')),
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
    const trend = node('div', null, 'analysis-metrics');
    movingPeriods.forEach((days, index) => {
      const item = node('div', null, 'signal-metric');
      const avg = technical.sma[days].at(-1);
      const period = [t('短期', 'Short term'), t('中期', 'Medium term'), t('長期', 'Long term')][index];
      const difference = avg?.end === end ? last / avg.value - 1 : null;
      const label = difference === null ? t('観測不足', 'Insufficient history') : pct(difference);
      item.append(node('span', period + ' · SMA ' + days), node('strong', label));
      trend.append(item);
    });
    seriesHost.append(trend, node('p', t('各トレンドは終値と単純移動平均の乖離率。正は平均を上回る状態です。',
      'Each trend is the percentage distance from its simple moving average. Positive means the close is above the average.'), 'caption'));
    const plots = [{rows:visible(rows.map(row => ({end:row.end, value:row.close}))), color:colors[0], label:t('終値', 'Close')}, ...overlay];
    chartBlock(seriesHost, t('終値・移動平均', 'Close and moving averages'), series.currency, plots, start, end, {value});
    const legend = node('ul', null, 'analysis-legend');
    for (const series of plots.filter(line => line.rows.length)) {
      const entry = node('li', series.label);
      entry.style.setProperty('--series-color', series.color);
      legend.append(entry);
    }
    seriesHost.append(legend, link(t('日足の出典', 'Daily price source'), market.sources[series.source_url]?.attribution ?? series.source_url));

    const traded = visible(rows).filter(row => row.volume != null);
    if (traded.length) {
      chartBlock(seriesHost, t('日足出来高', 'Daily volume'), symbol,
        [{rows:traded.map(row => ({end:row.end, value:row.volume})), color:colors[1]}], start, end, {bars:true});
    } else {
      rollingVolume(seriesHost, symbol, volume);
      const archiveHost = node('div');
      seriesHost.append(archiveHost);
      void turnoverChart(symbol, archiveHost, revision);
    }

    const axis = v => numeric.format(v);
    const rsi = chartBlock(seriesHost, 'RSI (14)', '%', [{rows:visible(technical.rsi), color:colors[3]}],
      start, end, {axis, domain:[0,100], references:[{value:30}, {value:70}], value:axis});
    if (rsi) seriesHost.append(node('p', t('直近の値動きの強さを0〜100で表示。目安は30と70です。',
      'Recent momentum on a 0–100 scale, with reference lines at 30 and 70.'), 'caption'));
    const macd = chartBlock(seriesHost, 'MACD (12, 26, 9)', series.currency,
      [{rows:visible(technical.macd), color:colors[1], label:'MACD'},
        {rows:visible(technical.signal), color:colors[2], label:'Signal'}],
      start, end, {signed:true, references:[{value:0}], value, axis});
    if (macd) seriesHost.append(node('p', t('青は12日・26日指数移動平均の差。黄はその9日指数移動平均。',
      'Blue is the 12-day minus 26-day exponential moving average. Yellow is its nine-day exponential average.'), 'caption'));
    if (!rsi || !macd) seriesHost.append(node('p', t('連続した日足が不足している指標は表示しません。',
      'Indicators need uninterrupted daily closes before they can be shown.'), 'caption'));
  }

  function fundamentals(symbol, host) {
    const guide = guideNames[symbol];
    const cap = market.market_caps?.[symbol];
    const network = market.network_activities?.[symbol];
    const chain = market.chain_activity?.[symbol];
    const activities = [chain && network?.scope === chain.scope ? null : network, chain].filter(Boolean);
    const activityName = activity => activity.chain ?? (activity.scope === 'ethereum_token_transfers'
      ? t('Ethereum上のトークン移転', 'Ethereum token transfers') : t('ネイティブチェーン', 'Native chain'));
    const supply = market.supplies?.[symbol];
    const vesting = market.vesting_disclosures?.[symbol];
    const rows = [];
    if (cap) rows.push([t('時価評価', 'Market valuation'), (cap.estimated ? t('推計 ', 'Estimated ') : '') + usd(cap.amount_usd),
      date(cap.time), link(t('出典', 'Source'), cap.attribution)]);
    if (supply) rows.push([t(...supplyLabels[supply.scope]), format.format(supply.amount) + ' ' + symbol,
      date(supply.time), link('CryptoKeyhole', supply.attribution)]);
    for (const activity of activities) {
      if (!activity?.latest) continue;
      const source = activity.source_urls[0];
      const scope = activityName(activity);
      const observed = activity.latest;
      const hint = activity.stale ? t(' · 3日以上前', ' · more than 3 days old') : '';
      rows.push([scope, t('活動アドレス ', 'Active addresses ') + format.format(observed.active_addresses) + ' · ' +
        t('取引・移転 ', 'Transactions or transfers ') + format.format(observed.transactions),
      date(observed.time) + hint, link(activity.chain ? 'growthepie' : t('出典', 'Source'), market.sources[source]?.attribution ?? source)]);
    }
    if (rows.length) host.append(table([t('指標', 'Metric'), t('観測値', 'Measurement'),
      t('観測時点', 'Observed'), t('出典', 'Source')], rows));
    else host.append(node('p', t('時価評価、供給、利用の許諾済み観測値は未収録です。',
      'Licensed observations for valuation, supply and usage are unavailable.'), 'caption'));
    if (cap?.recent?.length > 1) {
      const points = cap.recent.map(row => ({end:row.end,value:row.amount_usd}));
      const title = cap.estimated ? t('推計時価評価の推移', 'Estimated market valuation over time') :
        t('提供元の時価評価の推移', 'Provider market valuation over time');
      chartBlock(host, title, 'USD', [{rows:points, color:colors[1]}], points[0].end, points.at(-1).end, {value:usd});
      if (cap.quote_terms) host.append(node('p', t('同じUTC日の発行量と日末15分以内の参考価格を掛けた推計です。',
        'Estimate uses the same UTC day’s issued supply and a reference quote sampled within 15 minutes of the close.'), 'caption'),
        link('Data from Alternative.me', cap.quote_terms));
      else if (cap.estimated) host.append(node('p', t('同じUTC日足の発行量とUSD終値を掛けた推計です。',
        'Estimate uses issued supply multiplied by the USD close on the same UTC daily boundary.'), 'caption'),
        link(t('USD日足の出典', 'USD daily close source'), market.sources[cap.price_source]?.attribution ?? cap.price_source));
    }
    for (const activity of activities) {
      if (!(activity.daily?.length > 1)) continue;
      const dates = activity.daily.map(row => Date.parse(row.time) / 1000);
      const dailyAxis = new Intl.DateTimeFormat(document.documentElement.lang,
        {month:'numeric', day:'numeric', timeZone:'UTC'});
      const dailyReadout = new Intl.DateTimeFormat(document.documentElement.lang,
        {year:'numeric', month:'short', day:'numeric', timeZone:'UTC'});
      const token = activity.scope === 'ethereum_token_transfers';
      const labels = {
        transactions: token ? t('日次移転イベント数', 'Daily transfer events') : t('日次取引件数', 'Daily transactions'),
        active_addresses: activity.chain ? t('日次の送信アドレス数', 'Daily unique senders') :
          t('日次活動アドレス', 'Daily active addresses'),
      };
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
        host.append(node('h3', t('ネットワーク利用の週間比較', 'Weekly network activity comparison') +
          (activities.length > 1 ? ' · ' + activityName(activity) : '')),
          table([t('指標', 'Metric'), range(7,1), range(14,8), t('前週比', 'Change')], readings),
          node('p', t('複数日に利用した同一アドレスは各日で集計します。',
            'Sender counts are daily averages. A sender active on several days can be counted on each day.'), 'caption'));
      }
      for (const [metric, label] of Object.entries(labels)) {
        const points = activity.daily.map((row, index) => ({end:dates[index], value:row[metric],
          breakBefore:index > 0 && dates[index] - dates[index - 1] > DAY}));
        const unit = metric === 'transactions' ? t('件', 'tx') : t('アドレス', 'addresses');
        chartBlock(host, activityName(activity) + ' · ' + label, unit, [{rows:points, color:colors[0]}], dates[0], dates.at(-1),
          {day:end => dailyAxis.format((end - DAY) * 1000), date:end => dailyReadout.format((end - DAY) * 1000) + ' UTC'});
      }
      const definition = token ? t('Ethereum契約上の移転イベントと、その送受信に関わったアドレスです。別チェーンの活動は対象外です。',
        'Counts transfer events and participating addresses on the Ethereum contract. Activity on other chains is excluded.') :
        activity.chain ? t('送信アドレスはUTC日ごとに重複を除いた数です。ひとりが複数のアドレスを利用できます。',
          'Senders are deduplicated each UTC day. A person can use more than one address.') :
          t('ネイティブチェーン上の取引と活動アドレスです。チェーンごとの定義は各出典で確認できます。',
            'Covers native chain transactions and active addresses. Each source gives the chain-specific definition.');
      host.append(node('p', definition, 'caption'), node('p', t('取得日時 ', 'Retrieved ') + date(activity.retrieved_at), 'caption'));
      for (const source of activity.source_urls) {
        const record = market.sources[source];
        if (record) host.append(link(activity.chain ? 'Source: growthepie · CC BY 4.0' : record.title, record.attribution ?? source), ' ');
      }
    }
    if (supply) {
      const title = t(...supplyLabels[supply.scope]);
      const points = supply.recent.map(row => ({end:row.end, value:row.close}));
      if (points.length > 1) chartBlock(host, title, symbol,
        [{rows:points, label:title, color:colors[1]}], points[0].end, points.at(-1).end);
      host.append(node('p', t(...supplyNotes[supply.scope]), 'caption'));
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
    if (vesting) {
      host.append(node('h3', t('公表された供給計画', 'Published vesting plan')));
      if (vesting.scope === 'initial_community_foundation_formula') host.append(node('p',
        t('初期のコミュニティ・財団配分の公表算式では月あたり約 ', 'The initial community and foundation formula implies about ') +
        format.format(vesting.tokens_per_month) + ' ' + symbol + t('。実際の流通増加は別途確認が必要です。', ' per month. Actual changes in circulating supply require separate observation.')));
      if (vesting.scope === 'original_allocations_at_report') host.append(node('p', vesting.observed_on + ' · ' +
        t('当初配分の未解除残高 ', 'Locked balance from the original allocation ') +
        format.format(vesting.remaining_tokens) + ' ' + symbol + ' · ' +
        t('公表された満了月 ', 'Published vesting end month ') + vesting.maturity_month));
      host.append(node('p', t('資料確認日 ', 'Disclosure reviewed ') + vesting.reviewed_on, 'caption'),
        link(t('財団の開示資料', 'Foundation disclosure'), vesting.source_url));
    }
    const valuation = market.token_valuation;
    const peer = valuation?.rows?.find(row => row.symbol === symbol);
    if (peer) {
      const comparable = valuation.rows.filter(row => row.scope === peer.scope)
        .sort((a,b) => a.cap_usd/a.addresses - b.cap_usd/b.addresses);
      host.append(node('h3', t('同種銘柄の利用と評価', 'Peer usage and valuation')),
        table([t('銘柄', 'Asset'), t('活動アドレス', 'Active addresses'), t('時価総額', 'Market cap'),
          t('1アドレス当たり', 'Market cap per address')],
          comparable.map(row => [row.symbol === symbol ? node('strong', row.symbol) : row.symbol,
            format.format(row.addresses), usd(row.cap_usd), usd(row.cap_usd / row.addresses)])),
        node('p', t('観測 ', 'Observed ') + date(valuation.time), 'caption'));
      const history = valuation.history?.[symbol] ?? [];
      if (history.length > 1) chartBlock(host, t('利用実績に対する時価評価の推移', 'Valuation relative to network usage'),
        t('同種銘柄の中央値との比率', 'Ratio to peer median'), [{rows:history, color:colors[1]}],
        history[0].end, history.at(-1).end, {value:value => numeric.format(value) + '×',
          references:[{value:.5},{value:1}]});
      host.append(node('p', t('1.0倍は同種銘柄の中央値、0.5倍はCI-S04の判定基準です。ひとりが複数のアドレスを利用できます。',
        '1.0× is the peer median. 0.5× is the CI-S04 threshold. An address can be shared or controlled alongside other addresses.'), 'caption'),
        link('CryptoKeyhole · CC BY 4.0', peer.cap_source));
    }
    const adoption = market.news.items.filter(entry => entry.symbol === symbol && entry.category === 'adoption');
    if (adoption.length) {
      host.append(node('h3', t('企業採用と提携', 'Adoption and partnerships')));
      for (const entry of adoption) {
        host.append(node('p', t(...entry.change)), link(t(...entry.title), entry.url));
      }
    }
    topicComparison(host, symbol);
  }

  function renderingState() {
    const [, asset, section] = location.hash.split('/');
    const candidate = symbols.find(symbol => encodeURIComponent(symbol) === asset);
    return {symbol:candidate ?? (selection.symbol || 'BTC'),
      section:Object.hasOwn(sections, section) ? section : selection.section || 'chart'};
  }
  function navigate(symbol, section) {
    const route = '#signals/' + encodeURIComponent(symbol) + '/' + section;
    if (location.hash !== route) location.hash = route;
    else render();
  }
  const buttons = {};
  for (const [id, {label}] of Object.entries(sections)) {
    const button = node('button', t(...label));
    button.type = 'button';
    button.onclick = () => navigate(picker.value, id);
    buttons[id] = button;
    sectionPicker.append(button);
  }
  picker.addEventListener('change', () => navigate(picker.value, selection.section));

  function render() {
    if ($('signals').hidden) return;
    const next = renderingState();
    if (!symbols.includes(next.symbol)) next.symbol = symbols.includes('BTC') ? 'BTC' : symbols[0];
    selection = next;
    const {symbol, section} = selection;
    const revision = ++generation;
    picker.value = symbol;
    for (const [id, button] of Object.entries(buttons)) button.setAttribute('aria-pressed', String(id === section));
    const {label, rules} = sections[section];
    const body = node('section', null, 'signal-card');
    const evidence = node('section', null, 'signal-card analysis-evidence');
    body.append(node('h2', symbol + ' · ' + t(...label)));
    evidence.append(node('h2', t('この銘柄の判定', 'Observations for this asset')), assetSignalDetails(market, ui, symbol, rules));
    if (section === 'chart' || section === 'news') {
      evidence.append(node('h3', t('公式の国内取扱情報', 'Domestic venue disclosures')), availability(symbol));
    }
    panel.replaceChildren(body, evidence);
    if (section === 'chart') charts(symbol, body, revision);
    if (section === 'fundamentals') fundamentals(symbol, body);
    if (section === 'news') assetNews(body, symbol);
  }
  addEventListener('hashchange', render);
  render();
}
