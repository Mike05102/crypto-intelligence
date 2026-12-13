import {pricePlot} from './price-chart.mjs';
import {outcomeFigure, signalEvidence} from './signal-evidence.mjs';
import {signalReferences} from './signal-references.mjs';

export const signalLabels = {
  'CI-S01': ['出来高急増', 'Volume surge', '価格の変化が小さいときに、取引量が急増したかを調べます。', 'Checks whether volume surges while prices are relatively steady.'],
  'CI-S02': ['大口残高', 'Large-holder balances', '同じ大口アドレス群の残高を7日前と比べます。', 'Compares the same large addresses’ balances with seven days earlier.'],
  'CI-S03': ['利用急増', 'Network usage surge', '利用アドレスと取引・移転件数が、普段より増えたかを調べます。', 'Checks whether both active addresses and transactions or transfers rose above normal.'],
  'CI-S04': ['利用と時価評価', 'Valuation vs usage', '利用1単位当たりの時価評価を、同じ種類の銘柄と比べます。', 'Compares valuation per unit of activity across similar projects.'],
  'CI-S05': ['供給増加', 'Supply increase', '公式に公表された放出予定量を流通量と比べます。', 'Compares announced token releases with circulating supply.'],
  'CI-S06': ['回復の初動', 'Early recovery', '大きく下げた後に、直近の終値高値を抜けたかを調べます。', 'Checks for a break above recent closing highs after a large decline.'],
  'CI-S07': ['国内価格差', 'Domestic price gap', '国内取引所の同時刻・同数量の売買を、手数料込みで比べます。', 'Compares domestic spot buy and sell quotes at the same time and size, after fees.'],
  'CI-S08': ['国内上場', 'Domestic listings', '国内で現物取扱が始まった前後の価格を比べます。', 'Compares prices around the start of domestic spot trading.'],
};

function requiredInputs(t) {
  return {
    'CI-S01': t('連続21日の出来高と終値', '21 consecutive daily observations of volume and close'),
    'CI-S02': t('同じ大口アドレス群の7日間の残高', 'Seven-day balances for a fixed holder cohort'),
    'CI-S03': t('30日分の比較基準となる活動データ', '30 days of comparable activity for the baseline'),
    'CI-S04': t('同種5銘柄以上の比較可能な利用実績と時価総額', 'Comparable usage and market caps for at least five peers'),
    'CI-S05': t('公表時刻付き放出予定と流通量', 'Timestamped release schedules and circulating supply'),
    'CI-S06': t('連続31日の日足', '31 consecutive daily closes'),
    'CI-S07': t('複数国内取引所の時刻・数量・手数料付き板', 'Synchronized domestic order books with size and fees'),
    'CI-S08': t('現物取扱開始の公式発表', 'Official announcement of a spot opening'),
  };
}

function sampleTable(rows, {t, table, pct, node, format}, cost) {
  return table([t('期間', 'Horizon'), t('件数', 'N'), t('平均 / 中央値', 'Mean / median'),
    t('観測上昇率', 'Positive share'), t('最大下落', 'Max decline'), t('対BTC平均', 'Mean vs BTC'),
    t('費用仮定後の平均', 'Mean after illustrative costs')], rows.map(row => {
      const horizon = row.hours < 48 ? row.hours + t('時間', 'h') : row.hours / 24 + t('日', 'd');
      if (!row.count) return [horizon, 0, '—', '—', '—', '—', '—'];
      const share = node('span', null, 'operator-links');
      share.append(node('strong', pct(row.up_probability)), node('small', '95% CI ' + row.wilson_95.map(pct).join('–')));
      const relative = row.btc_count ? node('span', null, 'operator-links') : '—';
      if (row.btc_count) relative.append(node('span', (row.btc_mean_difference * 100).toFixed(2) + ' pp'),
        node('small', 'n=' + format.format(row.btc_count)));
      return [horizon,
        format.format(row.count), pct(row.mean) + ' / ' + pct(row.median), share, pct(row.max_adverse), relative,
        cost == null || row.net_scenario == null ? '—' : pct(row.net_scenario)];
    }));
}

export function assetSignalStatus(row, id, t, market, symbol) {
  if (!row) {
    if (id === 'CI-S07') return t('データ不足', 'Insufficient data');
    const failed = (id === 'CI-S01' && ['transport_error', 'rate_limited', 'invalid_response'].includes(market.quote_audit?.feeds?.live?.state)) ||
      (id === 'CI-S02' && market.holder_cohorts?.[symbol]?.status === 'fetch_failed');
    if (market.signals.reference_assets?.[id]?.includes(symbol)) {
      return failed ? t('参考値・更新失敗', 'Reference only · update failed') : t('参考値のみ', 'Reference only');
    }
    if (failed) return t('更新失敗', 'Update failed');
    if (id === 'CI-S04' && market.token_valuation && market.payment_peers &&
        ![...market.token_valuation.rows, ...market.payment_peers.rows].some(peer => peer.symbol === symbol)) {
      return t('比較群の対象外', 'Outside peer group');
    }
    return t('データ不足', 'Insufficient data');
  }
  if (id === 'CI-S05') return row.matched ?
    t('公表時に条件該当', 'Met at announcement') : t('公表時に該当なし', 'No match at announcement');
  if (id === 'CI-S08') return t('取扱開始を確認', 'Opening verified');
  if (id === 'CI-S02' && market.holder_cohorts?.[symbol]?.status === 'historical') {
    return t('過去の公開残高', 'Historical balances');
  }
  const elapsed = Date.now() - row.latest * 1000;
  if (elapsed > (market.signals.current_window_days ?? 7) * 86400000) {
    return t('過去の判定のみ', 'Historical check only');
  }
  return row.matched ? t('条件に該当', 'Threshold met') : t('判定済み・該当なし', 'Checked · no match');
}

export function assetSignalReading(row, id, market, symbol, {t, format, pct, currentTurnover}) {
  const value = row?.values;
  const concise = new Intl.NumberFormat(document.documentElement.lang, {maximumFractionDigits:2});
  const ratio = number => concise.format(number) + '×';
  if (value) {
    switch (id) {
      case 'CI-S01': return ratio(value.volume_ratio);
      case 'CI-S02': return pct(value.increase);
      case 'CI-S03': return ratio(Math.min(value.active_addresses, value.transactions));
      case 'CI-S04': return ratio(value.multiple / value.peer_median);
      case 'CI-S05': return pct(value.ratio);
      case 'CI-S06': return '$' + format.format(value.close);
      case 'CI-S07': return pct(value.net_spread);
      case 'CI-S08': return Number.isFinite(value.observed_change) ? pct(value.observed_change) : '';
    }
  }
  const turnover = id === 'CI-S01' && (currentTurnover?.(symbol) ?? market.rolling_turnover?.[symbol]);
  if (turnover?.volume_median_usd_30d > 0) return t('参考 ', 'Ref. ') + ratio(turnover.volume_usd_24h / turnover.volume_median_usd_30d);
  return '';
}

export function assetSignalDetails(market, ui, symbol, ids) {
  const {t, node, date, format, pct, link, table} = ui;
  const {signals} = market;
  const gaps = requiredInputs(t);
  function measurement(id, value, symbol) {
    const f = format.format;
    const ratio = new Intl.NumberFormat(document.documentElement.lang, {maximumFractionDigits:2});
    const multiple = number => ratio.format(number) + '×';
    const usd = number => '$' + f(number);
    switch (id) {
      case 'CI-S01': return [[t('出来高の平常比', 'Volume vs usual'), multiple(value.volume_ratio)],
        [t('終値変化', 'Close change'), pct(value.close_change)]];
      case 'CI-S02': return [[t('7日間の残高変化', '7-day balance change'), pct(value.increase)],
        [t('同じ大口群の残高', 'Tracked cohort balance'), f(value.current_balance) + ' ' + symbol]];
      case 'CI-S03': return [[t('利用アドレスの平常比', 'Active addresses vs usual'), multiple(value.active_addresses)],
        [value.scope === 'ethereum_token_transfers' ? t('移転件数の平常比', 'Transfers vs usual') :
          t('取引件数の平常比', 'Transactions vs usual'), multiple(value.transactions)]];
      case 'CI-S04': return [[t('利用1単位当たり', 'Per unit of activity'), usd(value.multiple)],
        [t('同種銘柄の中央値', 'Peer median'), usd(value.peer_median)]];
      case 'CI-S05': return [[t('予定量の流通量比', 'Scheduled share of supply'), pct(value.ratio)],
        [t('公表された放出予定量', 'Announced release'), f(value.scheduled) + ' ' + symbol]];
      case 'CI-S06': return [[t('終値', 'Close'), usd(value.close)], [t('回復の判定水準', 'Recovery threshold'), usd(value.trigger)]];
      case 'CI-S07': return [[t('手数料後の価格差', 'Net price gap'), pct(value.net_spread)],
        [t('比較数量', 'Trade size'), f(value.quantity) + ' ' + symbol]];
      case 'CI-S08': return [
        [t('取扱開始', 'Spot opening'), value.listing_day ? value.listing_day + ' JST' : date(value.listing_time * 1000)],
        [t('前後の終値変化', 'Close change around opening'), value.observed_change == null ? t('未検証', 'Unverified') :
          pct(value.observed_change)]];
    }
  }
  const content = document.createDocumentFragment();
  for (const id of ids) {
    const [ja, en, intentJa, intentEn] = signalLabels[id];
    const [, , ruleJa, ruleEn] = signals.rules[id];
    const row = signals.coverage?.[id]?.[symbol];
    const status = assetSignalStatus(row, id, t, market, symbol);
    const item = node('section', null, 'asset-signal-result');
    item.dataset.rule = id;
    item.id = 'asset-' + id;
    item.tabIndex = -1;
    const historical = row?.settled ?? (row?.performance_24h?.count ? [row.performance_24h] : []);
    const forward = signals.forward?.by_asset?.[symbol]?.[id];
    const cost = signals.outcome_cost_scenario;
    const heading = node('header', null, 'signal-heading');
    heading.append(node('h3', t(ja, en)), node('span', status, 'asset-signal-status'));
    item.append(heading, node('p', t(intentJa, intentEn), 'signal-intent'));
    const method = node('details', null, 'signal-evidence-method');
    method.append(node('summary', t('判定条件・出典', 'Criteria and sources')), node('p', t(ruleJa, ruleEn)));
    if (row) {
      const figures = node('dl', null, 'signal-figures');
      for (const [label, value] of measurement(id, row.values, symbol)) {
        const metric = node('div');
        metric.append(node('dt', label), node('dd', value));
        figures.append(metric);
      }
      const chart = node('div', null, 'signal-evidence-data');
      item.append(figures);
      if (id === 'CI-S08' && row.sources[0]) item.append(node('p', row.values.operator, 'caption'),
        link(t('取扱開始の公式発表', 'Official opening announcement'),
        row.values.notice_url ?? row.sources[0]));
      item.append(chart);
      signalEvidence(chart, id, row, symbol, market, ui);
      method.append(node('p',
        t('観測期間 ', 'Observation period ') + date(row.first * 1000) + ' → ' + date(row.latest * 1000) +
        ' · ' + t('判定 ', 'Checks ') + format.format(row.checks) +
        ' · ' + t('検出 ', 'Detections ') + format.format(row.matches), 'caption'));
      if (row.last_detection) method.append(node('p', t('最終検出 ', 'Last detection ') +
        date(row.last_detection * 1000), 'caption'));
      for (const url of row.sources) {
        const source = market.sources[url];
        if (source) method.append(link(source.publisher + ' · ' + source.license, source.attribution ?? url), ' ');
      }
    } else {
      method.append(node('p', t('必要な入力 ', 'Required input ') + gaps[id]));
      if (id === 'CI-S07') item.append(node('p', t('商用利用を確認できた同期板は未収録です。',
        'Licensed synchronized order books are unavailable.'), 'signal-empty'));
    }
    signalReferences(item, id, row, symbol, market, ui);
    if (historical.length) {
      item.append(node('h4', t('銘柄別の過去検証', 'Historical outcomes for this asset')));
      outcomeFigure(item, historical, ui);
      const horizons = [...new Set([...historical.map(point => point.hours), 24, 72, 168, 720])].sort((a,b) => a - b);
      item.append(sampleTable(horizons.map(hours => historical.find(point => point.hours === hours) ?? {hours,count:0}), ui, cost));
      if (historical.some(point => point.count < 10)) method.append(node('p', t('10件未満の期間は少数標本です。',
        'Horizons with fewer than 10 outcomes have small samples.'), 'caption'));
    }
    if (forward) {
      item.append(node('h4', t('銘柄別の前向き検証', 'Prospective outcomes for this asset')),
        node('p', t('事前登録 ', 'Registered before evaluation ') + format.format(forward.registered), 'caption'));
      if (forward.settled.length) {
        outcomeFigure(item, forward.settled, ui);
        item.append(sampleTable(forward.settled, ui, cost));
      }
      else item.append(node('p', t('判定できる価格標本はまだありません。', 'Price outcomes are pending or unavailable.'), 'caption'));
    }
    if (!historical.length && !forward) item.append(node('p',
      t('価格への影響は未検証', 'Price impact unverified'), 'caption'));
    if (historical.length || forward?.settled.length) method.append(node('p',
      t('指定の日足終値が揃い、銘柄内で期間が重ならない標本を集計。対BTCは同期間の差（ポイント）。',
        'Uses complete daily closes and non-overlapping windows within the asset. The BTC comparison is the difference for matched windows in percentage points.') +
      (cost == null ? '' : t('費用欄は往復 ', 'Cost scenario deducts ') + pct(cost) +
        t(' の仮定を平均から控除。実際の手数料とスリッページは未収録です。', ' round-trip from the mean. Actual fees and slippage are unavailable.')), 'caption'));
    if (row?.time_split_24h) {
      const split = row.time_split_24h;
      method.append(node('h4', t('24時間成績の時系列分割', '24-hour outcomes by time period')),
        table([t('観測期間', 'Period'), t('件数', 'N'), t('平均', 'Mean')], [
          [t('分割前に決済', 'Closed before split'), split.early.count, split.early.count ? pct(split.early.mean) : '—'],
          [t('分割以降に検出', 'Detected from split'), split.late.count, split.late.count ? pct(split.late.mean) : '—'],
        ]), node('p', t('分割日 ', 'Split date ') + new Date(split.start * 1000).toISOString().slice(0,10) + ' UTC', 'caption'));
    }
    item.append(method);
    content.append(item);
  }
  return content;
}

export function renderSignalMethods(market, ui) {
  const {names, symbols, venues, t, date, chartLabels, format, node, table, missing, pct, link, $} = ui;
  const {signals} = market;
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
  const tokenNetworks = networks.filter(row => row.scope === 'ethereum_token_transfers');
  const poolVolume = market.dex_activity;
  const holderActivity = market.holder_activity;
  const bookCount = market.spreads?.compared.length ?? 0;
  const gaps = requiredInputs(t);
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
        t('日で条件を判定', ' sessions evaluated'), 'caption'),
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
          node('p', format.format(signals.multi_pool_volume_windows) + t('日で条件を判定', ' sessions evaluated'), 'caption'));
        pricePlot(details, [{rows: wider.map(row => ({end:row.end, value:row.volume})), color:'var(--cyan)'}],
          {...chartLabels(heading, 'USDT', format.format), start:wider[0].end, end:point.end, bars:true});
      }
    }
    if (id === 'CI-S02' && holderActivity?.samples.length) {
      const latest = holderActivity.samples.at(-1);
      details.append(node('p', t('基準日に残高更新があった、100,000 GRAM以上の上位20アドレスを固定。取引所の保管口座やコントラクトが含まれる可能性があり、残高変化から購入は判定できません。',
        'Tracks the same 20 high-balance addresses with updates on the baseline date, all above 100,000 GRAM. The sample can include custodians or contracts. Balance changes do not identify purchases.'), 'caption'),
        node('p', t('基準日 ', 'Cohort date ') + holderActivity.baseline, 'caption'),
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
        node('p', t('観測終了 ', 'Period end ') + date(panel.time), 'caption'),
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
      ], (id === 'CI-S08' ? events : events.slice(0, 12)).map(event => {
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
          [symbol, row.chain ?? (row.scope === 'ethereum_token_transfers' ? 'Ethereum ERC-20'
            : t('ネイティブチェーン', 'Native chain')), row.days, row.detections, row.count, pct(row.mean)])));
        if (networks.some(network => network.chain)) details.append(node('p',
          t('Arbitrum OneとOP Mainnetは初回取得時から判定を記録します。取得前の期間は、日次活動の観測グラフに使います。',
            'Arbitrum One and OP Mainnet checks start on first retrieval. Earlier daily activity is available in the observation charts.'), 'caption'),
          link('Source: growthepie · CC BY 4.0', 'https://www.growthepie.com/fundamentals/daily-active-addresses'));
        const fees = networks.filter(network => network.daily_fees);
        if (fees.length) details.append(node('h3', t('確定日のネットワーク手数料', 'Network fees on the latest finalized day')),
          node('p', t('各チェーンの取引件数と同じUTC日で集計した手数料総額。',
            'Total fees paid during the same UTC day as that network’s transaction count.'), 'caption'),
          table([t('チェーン', 'Network'), t('合計手数料', 'Total fees'), t('観測終了', 'Period end')],
            fees.map(({symbol, daily_fees: fee}) => [symbol, link(format.format(fee.amount) + ' ' + fee.currency, fee.attribution),
              date(fee.end)])));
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
      if (id === 'CI-S06' && signals.joint_recovery?.results.length) {
        const joint = signals.joint_recovery;
        details.append(node('h3', t('利用急増と回復の同日検出', 'Usage surge and recovery at the same close')),
          node('p', t('両方の判定を観測した後に検証を開始。前後両期間に10件以上ある探索集計です。',
            'Exploratory: starts after both signals were available. Each displayed horizon has at least ten outcomes in each period.'), 'caption'),
          node('h4', t('前半', 'Earlier period')),
          sampleTable(joint.results.map(row => row.early), ui, signals.outcome_cost_scenario),
          node('h4', t('後半', 'Later period')),
          sampleTable(joint.results.map(row => row.late), ui, signals.outcome_cost_scenario));
      }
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
    $('rule-list').append(details);
  }
}
