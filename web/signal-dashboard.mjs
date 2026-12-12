import {DAY, pricePlot} from './price-chart.mjs';

export function mountSignalDashboard(host, market, ui) {
  const {node, table, link, t, date, format, pct, chartLabels, names, venues, symbols, currentTurnover} = ui;
  const {signals, history} = market;
  const rules = Object.keys(signals.rules);
  const available = id => signals.coverage[id] ?? {};
  const sample = id => signals.performance[id].find(row => row.hours === 24);
  const built = Date.parse(market.built_at) / 1000;
  const lastEvents = id => signals.events.filter(event => event.id === id).reverse();
  const fresh = time => time >= built - 7 * DAY;
  const word = (id, index) => t(signals.rules[id][index], signals.rules[id][index + 1]);
  const formatNumber = value => Number.isFinite(value) ? format.format(value) : '—';
  const multiplier = new Intl.NumberFormat(undefined, {maximumFractionDigits:2});
  const signed = value => value > 0 ? '+' + pct(value) : Number.isFinite(value) ? pct(value) : '—';
  const stamp = value => value ? date(value * 1000) : '—';
  const amounts = {
    'CI-S01': (v) => [formatNumber(v.volume_ratio) + '×', '2× · ±3%', signed(v.close_change)],
    'CI-S02': (v) => [formatNumber(v.current_balance), '7d · +2%', signed(v.increase)],
    'CI-S03': (v) => [formatNumber(v.active_addresses) + '× / ' + formatNumber(v.transactions) + '×', '1.5× / 1.5×', signed(Math.min(v.active_addresses, v.transactions) - 1)],
    'CI-S04': (v) => ['$' + formatNumber(v.multiple), '$' + formatNumber(v.peer_median * .5), signed(v.multiple / v.peer_median - 1)],
    'CI-S05': (v) => [formatNumber(v.scheduled), '7d · 1%', signed(v.ratio)],
    'CI-S06': (v) => ['$' + formatNumber(v.close), '$' + formatNumber(v.trigger), signed(v.drawdown)],
    'CI-S07': (v) => [formatNumber(v.quantity), '0.5%', signed(v.net_spread)],
    'CI-S08': (v) => [v.operator ?? '—', t('公式の取扱開始日', 'Official opening date'), signed(v.observed_change)],
  };
  const intent = {
    'CI-S01': t('普段より取引が急に増えた銘柄を探します。', 'Finds assets trading much more than usual.'),
    'CI-S02': t('同じ大口アドレス群の残高に変化があったかを見ます。', 'Tracks changes in balances across the same large addresses.'),
    'CI-S03': t('送受信アドレスと取引・移転の両方が増えた銘柄を探します。', 'Looks for a rise in both addresses and transactions or token transfers.'),
    'CI-S04': t('同種の銘柄と比べ、利用に対する評価額が低い銘柄を探します。', 'Finds lower valuations relative to measured use within comparable projects.'),
    'CI-S05': t('公式資料にある、大きな供給増加の予定を確認します。', 'Tracks large scheduled supply increases from official disclosures.'),
    'CI-S06': t('大きく下げた後に直近の終値高値を抜けた銘柄を探します。', 'Finds assets that break above recent closing highs after a large decline.'),
    'CI-S07': t('同時刻、同数量の売買を手数料込みで比較します。', 'Compares same-time spot trades at matching size after fees.'),
    'CI-S08': t('国内業者の現物取扱開始前後で価格がどう動いたかを見ます。', 'Looks at price changes around domestic spot openings.'),
  };
  const turnover = Object.entries(market.rolling_turnover ?? {})
    .sort(([, a], [, b]) => b.volume_usd_24h - a.volume_usd_24h);
  const card = (heading, className = 'signal-card') => {
    const section = node('section', null, className);
    section.append(node('h2', heading));
    return section;
  };
  const unavailable = () => node('p', t('検証できる観測値がまだ揃っていません。', 'Comparable observations are still pending.'), 'signal-empty');
  const grid = node('div', null, 'signal-overview');
  const metrics = node('div', null, 'signal-metrics');
  const counts = signals.coverage_totals;
  for (const [label, value] of [
    [t('実データで判定', 'Rules with data'), signals.evaluated.length + ' / ' + rules.length],
    [t('24時間出来高の観測', '24h turnover coverage'), formatNumber(turnover.length) + t(' 銘柄', ' assets')],
    ...(counts ? [[t('直近7日の正式判定', 'Formal checks within seven days'), formatNumber(counts.current_judged)],
      [t('過去のみの正式判定', 'Historical-only assessments'), formatNumber(counts.historical_only_judged)]] : []),
  ]) {
    const item = node('div', null, 'signal-metric');
    item.append(node('span', label), node('strong', value));
    metrics.append(item);
  }
  host.append(metrics, grid);

  function rankBars(target, entries, {signedBars = false, baseline = 0, all = false} = {}) {
    const show = all ? entries : entries.slice(0, 5);
    const size = Math.max(...show.map(item => Math.abs(item.value)), baseline, 1e-9);
    const list = node('ol', null, signedBars ? 'signal-rank signal-rank-signed' : 'signal-rank');
    for (const {label, value, text, note, href} of show) {
      const row = node('li');
      const caption = node('div', null, 'signal-rank-name');
      caption.append(href ? link(label, href) : node('strong', label), node('small', note));
      const track = node('span', null, 'signal-track');
      track.setAttribute('aria-hidden', 'true');
      const fill = node('span', null, value < 0 ? 'signal-fill negative' : 'signal-fill');
      fill.style.setProperty('--size', 100 * Math.abs(value) / size / (signedBars ? 2 : 1) + '%');
      track.append(fill);
      if (baseline) {
        const marker = node('span', null, 'signal-baseline');
        marker.style.setProperty('--baseline', 100 * baseline / size + '%');
        track.append(marker);
      }
      row.append(caption, node('b', text, value < 0 ? 'signal-number negative' : 'signal-number'), track);
      list.append(row);
    }
    if (show.length) target.append(list);
    else target.append(unavailable());
  }

  const assetMethod = (asset, rule) => '#signals/' + encodeURIComponent(asset) + '/' +
    (rule === 'CI-S01' ? 'chart' : 'fundamentals') + '/' + rule;
  function comparableRanking(target, id, metric, display, {ascending = false, ...bars} = {}) {
    const entries = Object.entries(available(id)).filter(([, row]) => fresh(row.latest) && Number.isFinite(metric(row.values)));
    const groups = new Map();
    for (const entry of entries) {
      const row = entry[1];
      const key = (row.values.scope ?? id) + ':' + (row.observed_end ?? row.latest);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(entry);
    }
    for (const group of groups.values()) {
      group.sort(([a, x], [b, y]) => (ascending ? 1 : -1) * (metric(x.values) - metric(y.values)) || a.localeCompare(b));
      const row = group[0][1];
      target.append(node('p', stamp(row.observed_end ?? row.latest) + ' · ' + group.length + t(' 銘柄', ' assets') +
        (group.length === 1 ? t('（比較先なし）', ' (no comparable peer)') : ''), 'caption'));
      rankBars(target, group.map(([symbol, row]) => ({label:symbol, value:metric(row.values),
        text:display(metric(row.values)), note:row.matched ? t('検出', 'Detected') : t('条件未達', 'Below rule'),
        href:assetMethod(symbol, id)})), bars);
    }
    if (!groups.size) target.append(unavailable());
  }

  const volumeCard = card(t('出来高急増ランキング', 'Volume surge ranking'));
  const volumeRows = Object.entries(available('CI-S01')).filter(([, row]) => fresh(row.latest))
    .sort(([, a], [, b]) => b.values.volume_ratio - a.values.volume_ratio);
  volumeCard.append(node('p', t('直前20回の同条件の出来高中央値との比較。2倍以上かつ終値変動が±3%以内で検出します。',
    'Compared with the median of 20 comparable preceding observations. Detection requires at least 2× volume and a close change within ±3%.'), 'caption'));
  rankBars(volumeCard, volumeRows.map(([symbol, row]) => ({label:symbol, value:row.values.volume_ratio,
    text:multiplier.format(row.values.volume_ratio) + '×', note:(row.matched ? t('検出', 'Detected') : t('条件未達', 'Below rule')) +
      ' · ' + stamp(row.latest), href:assetMethod(symbol, 'CI-S01')})), {baseline:2});
  const liveVolume = node('div');
  volumeCard.append(liveVolume);
  function updateVolume() {
    const readings = currentTurnover ? symbols.flatMap(symbol => {
      const row = currentTurnover(symbol);
      return row ? [[symbol, row]] : [];
    }) : turnover;
    const latestReference = Math.max(...readings.filter(([,row]) => row.volume_median_usd_30d > 0)
      .map(([, row]) => Date.parse(row.time)));
    const baselines = readings.filter(([, row]) => row.volume_median_usd_30d > 0 && Date.parse(row.time) === latestReference)
      .map(([symbol, row]) => ({label:symbol, value:row.volume_usd_24h / row.volume_median_usd_30d,
        href:assetMethod(symbol, 'CI-S01'), note:'$' + formatNumber(row.volume_usd_24h) + ' / $' + formatNumber(row.volume_median_usd_30d)}))
      .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
    const wasOpen = liveVolume.querySelector('details')?.open ?? false;
    liveVolume.replaceChildren();
    if (baselines.length) {
      liveVolume.append(node('h3', t('銘柄別の参考比較 · 30日中央値比', 'Asset reference · vs. 30-day median')),
        node('p', t('参考比較 ', 'Reference comparison for ') + baselines.length + t(' 銘柄。提供元の複数市場集計（USD）。S01の検出と成績は20観測方式で集計します。',
          ' assets. Publisher’s multi-market totals (USD). S01 detections and outcomes use the 20-observation rule.') +
          ' · ' + date(latestReference) + (Date.now() - latestReference > 3600000 ? t(' · 更新遅れ', ' · Delayed') : ''), 'caption'));
      rankBars(liveVolume, baselines.map(row => ({...row, text:multiplier.format(row.value) + '×'})), {baseline:1});
      const source = readings.find(([, row]) => Date.parse(row.time) === latestReference)?.[1].source_url;
      if (market.sources[source]) liveVolume.append(link('CoinSpectrum · CC BY 4.0', market.sources[source].attribution));
    }
    if (!readings.length) return;
    const current = node('details', null, 'signal-secondary');
    current.open = wasOpen;
    current.append(node('summary', t('24時間の現物出来高ランキング', '24h spot turnover ranking')),
      node('p', t('複数市場の合計参考値（USD）。同銘柄の過去値との比較は上段に表示します。',
        'Indicative USD totals from multiple spot venues. The ranking above compares each asset with its own history.'), 'caption'));
    rankBars(current, [...readings].sort(([,a],[,b]) => b.volume_usd_24h - a.volume_usd_24h)
      .map(([symbol, row]) => ({label:symbol, value:row.volume_usd_24h,
      text:'$' + formatNumber(row.volume_usd_24h), note:date(row.time)})));
    liveVolume.append(current);
  }
  updateVolume();
  document.addEventListener('ci-market-observations', updateVolume);
  grid.append(volumeCard);

  const holderCard = card(t('大口残高の7日間変化', 'Seven-day large-holder balance changes'));
  holderCard.append(node('p', t('同じ大口アドレス群の残高を7日前と比較します。資産移動や保管も残高に反映されます。',
    'Compares balances for the same large-address cohort over seven days. Transfers and custody can affect balances.'), 'caption'));
  comparableRanking(holderCard, 'CI-S02', v => v.increase, signed, {signedBars:true});

  const valuationCard = card(t('利用実績に対する評価額ランキング', 'Valuation relative to activity'));
  valuationCard.append(node('p', t('同日・同種の銘柄を比較。活動アドレス当たりの評価額を比較群の中央値で割り、低い順に表示します。',
    'Ranks comparable assets on the same day by valuation per active address divided by the peer median, lowest first.'), 'caption'));
  comparableRanking(valuationCard, 'CI-S04', v => v.multiple / v.peer_median,
    value => multiplier.format(value) + '×', {ascending:true, baseline:1, all:true});
  const latestPayment = market.payment_peers?.latest_aligned;
  if (latestPayment?.paired) {
    const payment = latestPayment.rows.filter(row => row.addresses && row.cap_usd)
      .map(row => ({...row, ratio:row.cap_usd / row.addresses})).sort((a,b) => a.ratio - b.ratio);
    const panel = node('details', null, 'signal-secondary');
    const timely = fresh(Date.parse(latestPayment.end) / 1000);
    panel.append(node('summary', timely ? t('送金系PoWの最新同日参考比較', 'Latest same-day reference for payment PoW') :
      t('送金系PoWの過去の同日参考比較', 'Historical same-day reference for payment PoW')),
      node('p', date(latestPayment.end) + ' · ' + payment.length + t(' 銘柄。発行量推計を含み、正式な割安度判定とは別の集計です。',
        ' assets. May include issued-supply estimates and is separate from the formal valuation rule.'), 'caption'),
      table([t('銘柄','Asset'), t('活動アドレス','Active addresses'), t('評価／アドレス','USD per address')],
        payment.map(row => [row.symbol, formatNumber(row.addresses), (row.estimated ? '≈ ' : '') + '$' + formatNumber(row.ratio)])));
    valuationCard.append(panel);
  }

  function plot(target, title, unit, rows, options = {}) {
    if (!rows.length) { target.append(unavailable()); return; }
    target.append(node('h3', title), node('p', unit, 'signal-unit'));
    pricePlot(target, [{rows, color:'var(--cyan)', label:unit}, ...(options.series ?? [])],
      {...chartLabels(title, unit, options.value ?? formatNumber), ...options});
  }

  function recoveryPlot(target, event) {
    const data = event && history[event.symbol]?.rows;
    if (!data?.length) { target.append(unavailable()); return; }
    const rows = data.filter(row => row.end >= event.time - 40 * DAY && row.end <= event.time + 12 * DAY)
      .map(row => ({end:row.end, value:row.close}));
    if (!rows.length) { target.append(unavailable()); return; }
    const message = t('回復条件を検出', 'Recovery detected');
    const ruleLevel = event.values.trigger;
    target.append(node('p', event.symbol + ' · ' + stamp(event.time) + ' · ' + t('前日の高値からの下落 ', 'Prior drawdown ') + signed(event.values.drawdown), 'signal-keyline'));
    plot(target, event.symbol + ' ' + t('日足終値', 'daily closes'), 'USD',
      rows, {references:[{value:ruleLevel}], detections:[{end:event.time, value:event.values.close, label:message}], value:v => '$' + formatNumber(v)});
    target.append(node('p', t('● 検出点　破線は検出日の直前7日高値 ', '● Detection · Dashed line is the prior 7-day high at detection ') +
      '$' + formatNumber(ruleLevel), 'caption'));
    const outcome = event.outcomes?.find(row => row.hours === 24);
    target.append(node('p', t('この検出の24時間結果 ', '24h result for this detection ') +
      (outcome ? signed(outcome.change) : t('未確定', 'Pending')), 'caption'));
  }

  const recoveryCard = card(t('回復初動シグナル', 'Recovery signals'));
  const recovery = lastEvents('CI-S06')[0];
  recoveryCard.append(node('p', intent['CI-S06'], 'caption'));
  recoveryPlot(recoveryCard, recovery);
  grid.append(recoveryCard, holderCard, valuationCard);

  const returns = card(t('過去の分析結果', 'Historical results'));
  returns.append(node('p', t('全検証対象の、検出後24時間の平均騰落率。標本数と対象期間は分析ごとに異なります。',
    'Mean 24-hour return across evaluated samples. Sample counts and periods vary by rule.'), 'caption'));
  rankBars(returns, rules.filter(id => sample(id)?.count).map(id => ({label:word(id, 0), value:sample(id).mean,
    text:signed(sample(id).mean), note:formatNumber(sample(id).count) + t(' 件', ' samples')})), {signedBars:true, all:true});
  host.append(returns);

  function currentState(id) {
    if (!signals.evaluated.includes(id)) return t('比較に必要な商用利用可能データを確保中。', 'Comparable data licensed for commercial use are pending.');
    const rows = Object.values(available(id));
    const recent = rows.filter(row => fresh(row.latest));
    if (!recent.length) return t('最近7日の判定材料がありません。過去の観測を表示します。', 'No inputs in the last seven days. Showing historical observations.');
    const count = recent.filter(row => row.matched).length;
    return count > 0 ? t('直近7日の最新観測で ', 'Latest checks in the last seven days matched ') + count +
      t(' 銘柄が条件に該当。', ' assets.') : t('直近7日に判定し、該当銘柄は0件。', 'Checks in the last seven days found zero matches.');
  }

  function selectedChart(target, id) {
    const events = lastEvents(id);
    if (id === 'CI-S01') {
      const dex = market.dex_activity;
      const pool = dex?.multi_pool?.rows?.length ? dex.multi_pool : dex;
      if (!pool?.rows?.length) { target.append(unavailable()); return; }
      const rows = pool.rows.slice(-60).map(row => ({end:row.end, value:row.volume}));
      const hits = events.filter(event => event.symbol === pool.symbol && event.venue === pool.venue)
        .map(event => ({end:event.observed_end, value:event.values.volume, label:t('出来高急増を検出', 'Volume surge detected')}));
      plot(target, pool.pair + ' · ' + pool.venue, 'USDT', rows, {bars:true, detections:hits});
      target.append(node('p', t('TONチェーンのネイティブ通貨GRAM。米ドル建ての参考価格指数は旧称Toncoin（TON）の銘柄コードで記録されています。',
        'GRAM is native to the TON chain. The reference USD price index is recorded under its former Toncoin (TON) code.'), 'caption'));
    }
    if (id === 'CI-S02') {
      const rows = (market.holder_activity?.samples ?? []).map(row => ({
        end:Date.parse(row.observed_at) / 1000, value:row.current_balance,
      }));
      plot(target, t('固定大口アドレス群の残高推移', 'Fixed large-address cohort balances'), 'GRAM', rows);
      const btc = market.holder_cohorts?.BTC;
      if (btc?.samples.length) {
        plot(target, t('BTC · Bitfinex公開アドレス群の過去残高', 'BTC · historical Bitfinex disclosed-address balances'), 'BTC',
          btc.samples.map(row => ({end:Date.parse(row.observed_at) / 1000, value:row.current_balance})));
        target.append(link('CryptoKeyhole · CC BY 4.0', market.sources[btc.source_url].attribution));
      }
      target.append(node('p', t('残高には保管や移動も含まれ得るため、増加が買いを示すとは限りません。',
        'Balances can reflect custody and transfers. An increase does not establish a purchase.'), 'caption'));
    }
    if (id === 'CI-S02' && market.large_transfers) {
      const tape = market.large_transfers;
      const heading = t('1億ドル以上のオンチェーン移転', 'On-chain transfers of $100M or more');
      const kinds = {deposits:t('取引所への入金', 'Exchange deposits'), withdrawals:t('取引所から出金', 'Exchange withdrawals'),
        internal:t('取引所内', 'Within exchanges'), transfers:t('その他の移転', 'Other transfers'),
        minted:t('発行', 'Minted'), burned:t('焼却', 'Burned')};
      const tabs = node('div', null, 'signal-scatter-key');
      const content = node('div');
      const buttons = {};
      function showWindow(days) {
        for (const [period, button] of Object.entries(buttons)) button.setAttribute('aria-pressed', String(period === days));
        const period = tape.windows[days];
        const rows = Object.entries(period.assets).flatMap(([symbol, counts]) =>
          Object.entries(counts).map(([kind, count]) => ({symbol, count, label:kinds[kind]})))
          .sort((a, b) => b.count - a.count || a.symbol.localeCompare(b.symbol));
        content.replaceChildren(node('p', period.from_day + '–' + period.through_day + ' UTC', 'signal-keyline'));
        if (rows.length) content.append(table([t('銘柄', 'Asset'), t('移転種別', 'Transfer type'), t('取引数', 'Transactions')],
          rows.map(row => [row.symbol, row.label, formatNumber(row.count)])));
        else content.append(unavailable());
      }
      for (const days of ['7','30']) {
        const button = node('button', days + t('日', ' days'));
        button.type = 'button';
        button.onclick = () => showWindow(days);
        buttons[days] = button;
        tabs.append(button);
      }
      showWindow('7');
      target.append(node('h3', heading), tabs, content,
        node('p', t('公開元が分類した移転の取引数を種別ごとに集計。取引所の総入出金や大口保有残高とは集計範囲が異なります。',
          'Counts transactions by the publisher’s transfer categories. Coverage differs from total exchange flows and from the large-holder balance sample.'), 'caption'),
        node('p', t('最新観測 ', 'Latest observation ') + stamp(Date.parse(tape.last_observed_at) / 1000), 'caption'),
        link('CryptoKeyhole · CC BY 4.0', market.sources[tape.source_url].attribution));
    }
    if (id === 'CI-S03') {
      const recent = Object.values(market.network_activities ?? {}).filter(row => row.recent_addresses?.length);
      const activity = recent.find(row => row.symbol === events[0]?.symbol) ?? recent[0];
      if (!activity) { target.append(unavailable()); return; }
      const items = activity.recent_addresses.map(row => ({end:row.end, value:row.count}));
      const baseline = activity.latest_ratios ? activity.latest.active_addresses / activity.latest_ratios.active_addresses : null;
      const marks = events.filter(event => event.symbol === activity.symbol).flatMap(event => items
        .filter(row => row.end === (event.observed_end ?? event.time))
        .map(row => ({...row, label:t('利用急増を検出', 'Usage surge detected')})));
      plot(target, (activity.chain ?? activity.symbol) + ' ' + t('活動アドレスの推移', 'active addresses'), t('アドレス数', 'addresses'),
        items, {detections:marks, references:baseline ? [{value:baseline * 1.5}] : []});
      target.append(node('p', t('破線は最新日のアドレス数の基準。判定には取引または移転件数の条件も必要です。',
        'The dashed line is the address threshold on the latest day. Transactions or token transfers must also reach their threshold.'), 'caption'));
    }
    if (id === 'CI-S04') {
      const valuation = market.token_valuation;
      if (!valuation?.rows?.length) { target.append(unavailable()); return; }
      const points = valuation.rows;
      const maxX = Math.ceil(Math.max(...points.map(row => row.addresses)) / 100) * 100;
      const maxY = Math.ceil(Math.max(...points.map(row => row.cap_usd)) / 1e7) * 1e7;
      const figure = node('figure', null, 'signal-scatter');
      const space = node('div', null, 'signal-scatter-space');
      space.setAttribute('aria-hidden','true');
      const legend = node('div', null, 'signal-scatter-key');
      const reading = node('output');
      reading.setAttribute('aria-live', 'polite');
      const historyChart = node('div');
      const show = row => {
        for (const item of legend.children) item.setAttribute('aria-pressed', item.textContent === row.symbol);
        for (const dot of space.children) dot.classList.toggle('selected', dot.dataset.symbol === row.symbol);
        reading.textContent = row.symbol + ' · ' + formatNumber(row.addresses) + ' ' + t('アドレス', 'addresses') +
          ' · $' + formatNumber(row.cap_usd) + ' · $' + formatNumber(row.cap_usd / row.addresses) + t('／アドレス', ' per address');
        historyChart.replaceChildren();
        const historyRows = valuation.history?.[row.symbol] ?? [];
        if (historyRows.length > 1) {
          plot(historyChart, row.symbol + ' · ' + t('同種銘柄との比較推移', 'Valuation versus peers'),
            t('同種5銘柄の中央値を1とした比率', 'Ratio to the median of five peers'),
            historyRows, {references:[{value:.5}], value:v => multiplier.format(v) + '×'});
          historyChart.append(node('p', t('同日観測 ', 'Aligned daily observations ') + formatNumber(historyRows.length) +
            t(' 件。破線は0.5倍の判定基準。現在取得したデータで過去を比較した値です。',
              '. The dashed line is the 0.5× threshold. Historical dates are compared using the current data vintage.'), 'caption'));
        }
      };
      for (const row of points) {
        const dot = node('span', null, row.detected ? 'signal-point matched' : 'signal-point');
        dot.dataset.symbol = row.symbol;
        dot.style.setProperty('--x', 100 * row.addresses / maxX + '%');
        dot.style.setProperty('--y', 100 * row.cap_usd / maxY + '%');
        space.append(dot);
        const button = node('button', row.symbol, row.detected ? 'matched' : null);
        button.type = 'button';
        button.addEventListener('click', () => show(row));
        legend.append(button);
      }
      figure.append(node('figcaption', t('Ethereumのゲーム関連銘柄 · 保有評価額（USD）', 'Ethereum gaming peers · value held (USD)') +
        ' · $0–' + formatNumber(maxY)), space,
        node('span', t('活動アドレス数 ', 'Active addresses ') + '0–' + formatNumber(maxX), 'signal-unit'), legend, reading);
      show(points.find(row => row.detected) ?? points[0]);
      target.append(figure, node('p', date(valuation.time) + ' · ' + t('緑は条件該当。銘柄をタップして点と実測値を確認。',
        'Green marks a match. Tap an asset to highlight its point and measurements.'), 'caption'), historyChart);
    }
    if (id === 'CI-S05') {
      const upcoming = event => event.values.release_days?.some(day => Date.parse(day + 'T00:00:00Z') / 1000 >= Math.floor(built / DAY) * DAY);
      for (const [label, rows] of [[t('今後の公表予定', 'Upcoming published dates'), events.filter(upcoming)],
        [t('過去の公式発表', 'Past announcements'), events.filter(event => !upcoming(event))]]) {
        target.append(node('h3', label));
        if (rows.length) target.append(table([t('銘柄', 'Asset'), t('権利確定日', 'Vesting date'), t('数量', 'Amount'),
          t('当時の流通量比', 'Share of reported supply')], rows.map(event => [
          link(event.symbol, event.sources[0]), (event.values.release_days ?? []).join(' · '),
          formatNumber(event.values.scheduled), pct(event.values.ratio),
        ])));
        else target.append(unavailable());
      }
    }
    if (id === 'CI-S05') {
      const context = Object.entries(market.vesting_disclosures ?? {});
      if (context.length) {
        target.append(node('h3', t('供給計画の公式開示', 'Official vesting disclosures')),
          table([t('銘柄', 'Asset'), t('公表範囲', 'Scope of disclosure')], context.map(([symbol, row]) => {
            const scope = row.scope === 'initial_community_foundation_formula'
              ? t('初期計画のコミュニティ・財団配分。月約 ', 'Initial community and foundation plan. About ') +
                formatNumber(row.tokens_per_month) + t(' APT（計画式から算出）。実出庫日は未確認。', ' APT per month under the formula. Actual disbursement dates are unverified.')
              : row.observed_on + t(' 時点の当初割当残高。約 ', ' · Original allocations outstanding. About ') +
                formatNumber(row.remaining_tokens) + t(' ARB、権利確定の最終月 ', ' ARB, with final vesting month ') + row.maturity_month + '。';
            return [link(symbol, row.source_url), scope];
          })));
      }
    }
    if (id === 'CI-S06') recoveryPlot(target, events[0]);
    if (id === 'CI-S07') {
      const rows = market.spreads?.observations ?? [];
      if (rows.length) target.append(table([t('銘柄', 'Asset'), t('買い先', 'Buy venue'), t('売り先', 'Sell venue'),
        t('数量', 'Quantity'), t('買い支払額', 'Buy cost'), t('売り受取額', 'Sell proceeds'),
        t('実質価格差', 'Net spread'), t('時刻', 'Time')], rows.map(row => [
        row.symbol, venues.get(row.buy) ?? row.buy, venues.get(row.sell) ?? row.sell,
        formatNumber(row.values.quantity), '¥' + formatNumber(row.values.buy_cost_jpy),
        '¥' + formatNumber(row.values.sell_proceeds_jpy), signed(row.values.net_spread), stamp(row.time),
      ])));
      else target.append(node('p', t('未接続。商用利用できる複数国内取引所の板・数量・手数料を確保してから比較します。',
        'Not connected. This comparison requires licensed synchronized domestic order books, size and fee data.'), 'signal-empty'));
      target.append(link(t('国内取扱は銘柄一覧へ', 'Domestic spot availability in the asset directory'), '#directory'));
    }
    if (id === 'CI-S08') {
      const priced = events.filter(event => Number.isFinite(event.values.observed_change));
      if (priced.length) rankBars(target, priced.map(event => ({label:event.symbol, value:event.values.observed_change,
        text:signed(event.values.observed_change), note:(event.values.operator ?? '') + ' · ' + (event.values.listing_day ?? stamp(event.time))})),
      {signedBars:true});
      target.append(table([t('銘柄', 'Asset'), t('上場', 'Opening'), t('直前のUSD終値', 'Pre-opening USD close'),
        t('直後のUSD終値', 'Post-opening USD close'), t('変化', 'Change')], events.map(event => [
        event.price_symbol && Number.isFinite(event.values.before_close) ? link(event.symbol + ' · ' + t('旧', 'former ') + event.price_symbol, event.sources.at(-1)) : link(event.symbol, event.sources[0]),
        event.values.listing_day ?? stamp(event.values.listing_time ?? event.time),
        formatNumber(event.values.before_close), formatNumber(event.values.after_close), signed(event.values.observed_change),
      ])));
    }
  }

  const detail = card(t('分析結果一覧', 'Compare analyses'));
  const compare = table([t('分析', 'Analysis'), t('判定対象', 'Assets checked'), t('24時間平均', '24h mean')],
    rules.map(id => {
      const button = node('button', word(id, 0), 'signal-rule-button');
      button.type = 'button';
      button.dataset.rule = id;
      button.addEventListener('click', () => selectRule(id, true));
      const description = node('div', null, 'signal-rule-description');
      description.append(button, node('small', intent[id]));
      return [description, signals.evaluated.includes(id) ? formatNumber(Object.keys(available(id)).length) : t('未評価', 'Pending'),
        sample(id)?.count ? signed(sample(id).mean) : '—'];
    }));
  detail.append(compare);
  const selected = node('section', null, 'signal-rule-selected');
  detail.append(selected);
  host.append(detail);

  function selectRule(id, scroll = false) {
    for (const button of compare.querySelectorAll('button')) button.setAttribute('aria-pressed', button.dataset.rule === id);
    const rows = Object.values(available(id));
    const events = lastEvents(id);
    const heading = node('h3', word(id, 0));
    heading.tabIndex = -1;
    selected.replaceChildren(heading, node('p', intent[id]), node('p', currentState(id), 'signal-keyline'));
    selectedChart(selected, id);
    if (events.length) {
      const hits = node('ol', null, 'signal-detections');
      for (const event of events.slice(0, 6)) {
        const item = node('li');
        const asset = names.get(event.symbol);
        item.append(node('strong', asset && asset !== event.symbol ? event.symbol + ' · ' + asset : event.symbol),
          node('small', stamp(event.time)));
        const measurements = node('dl');
        const labels = [t('実測値', 'Measurement'), t('基準', 'Threshold'), t('変化率', 'Change')];
        amounts[id](event.values).forEach((value, index) => {
          const reading = node('div');
          reading.append(node('dt', labels[index]), node('dd', value));
          measurements.append(reading);
        });
        item.append(measurements);
        hits.append(item);
      }
      selected.append(node('h3', t('最近の検出記録', 'Latest detections')),
        node('p', t('判定対象 ', 'Assets checked ') + Object.keys(available(id)).length +
          ' · ' + t('時刻の新しい順、過去の記録を含む', 'Newest first, including older detections'), 'caption'),
        hits);
    }
    if (rows.length && signals.performance[id].some(row => row.count && row.hours >= 24)) {
      selected.append(node('h3', t('過去の検証成績', 'Historical outcomes')),
        node('p', stamp(Math.min(...rows.map(row => row.first))) + ' → ' + stamp(Math.max(...rows.map(row => row.latest))) +
          ' · ' + t('観測期間。取引費用は実測未評価。', 'Observation window. Actual execution costs are pending.'), 'caption'),
        table([t('期間', 'Horizon'), t('標本', 'Samples'), t('平均', 'Mean'), t('中央値', 'Median'),
          t('上昇割合', 'Positive share'), t('対BTC平均差', 'Mean vs BTC'), t('最大下落', 'Worst drawdown')],
        signals.performance[id].filter(row => row.hours >= 24).map(row => [
          row.hours === 24 ? '24h' : row.hours / 24 + 'd', row.count, signed(row.mean), signed(row.median),
          row.count ? pct(row.up_probability) : '—', signed(row.btc_mean_difference), signed(row.max_adverse),
        ])));
    } else if (rows.length) selected.append(node('p', t('価格検証標本はまだありません。', 'No price outcome samples yet.'), 'signal-empty'));
    if (scroll) {
      heading.focus({preventScroll:true});
      heading.scrollIntoView({block:'start'});
    }
  }
  selectRule('CI-S01');

  const study = signals.spike_research;
  if (study) {
    const research = card(t('急騰前の特徴と急落リスク', 'Signals before sharp gains and losses'));
    research.id = 'spike-analysis';
    const pattern = node('select');
    const horizon = node('select');
    const threshold = node('select');
    const direction = node('select');
    const results = node('div');
    const qualifier = {price_weakness:t('価格低迷','Price weakness'), stable_supply:t('供給安定','Stable supply')};
    study.patterns.forEach((row, index) => {
      const option = node('option', row.rules.map(id => qualifier[id] ?? word(id, 0)).join(' + '));
      option.value = index;
      pattern.append(option);
      if (row.rules.length === 1 && row.rules[0] === 'CI-S06') pattern.value = index;
    });
    for (const hours of Object.keys(study.thresholds).map(Number)) {
      const option = node('option', hours === 24 ? '24h' : hours / 24 + 'd');
      option.value = hours;
      horizon.append(option);
    }
    for (const [value,label] of [['up',t('上昇','Gain')], ['down',t('下落','Loss')]]) {
      const option = node('option', label);
      option.value = value;
      direction.append(option);
    }
    horizon.value = 168;
    const controls = node('div', null, 'world-controls');
    for (const [label,field] of [[t('検証条件','Conditions'),pattern], [t('評価期間','Outcome horizon'),horizon],
      [t('方向','Direction'),direction], [t('値幅','Threshold'),threshold]]) {
      const control = node('label', label + ' ');
      control.append(field);
      controls.append(control);
    }
    research.append(node('p', t('次のUTC終値から終了日の終値までを比較。比較群は同じデータが揃い、条件が成立しなかった観測です。',
      'Returns run from the next UTC close to the closing price at the horizon. Comparison observations had all required inputs and did not match.'), 'caption'),
      node('p', t('分割日時 ', 'Time split ') + stamp(study.split) + ' · ' +
        t('同じ価格系列では期間を重複させず、条件揃い後の終値から追跡。費用は往復0.5%を仮定します。',
          'Non-overlapping windows per price series start after the inputs were available. Net returns assume a 0.5% round trip.'), 'caption'),
      node('p', t('価格低迷は前日終値が直前30日高値を15%以上下回る状態。供給安定は確定日足が8日揃い、供給の7日変化が±1%以内です。',
        'Price weakness means the prior close was at least 15% below the 30-day high. Stable supply requires eight consecutive final readings and a seven-day change within ±1%.'), 'caption'), controls, results);
    function setThresholds() {
      const selected = threshold.value;
      threshold.replaceChildren(...study.thresholds[horizon.value].map(value => {
        const option = node('option', value + '%');
        option.value = value;
        return option;
      }));
      if (study.thresholds[horizon.value].includes(Number(selected))) threshold.value = selected;
    }
    function showStudy() {
      const selected = study.patterns[Number(pattern.value)].horizons.find(row => row.hours === Number(horizon.value));
      const periods = [[t('分割前','Earlier'),selected.early], [t('分割後','Later'),selected.late]];
      const rows = periods.flatMap(([period,group]) => [[t('該当','Matched'),group.matched],
        [t('比較','Comparison'),group.comparison]].map(([label,row]) => ({period,label,row,tail:row.tails[threshold.value][direction.value]})));
      results.replaceChildren(node('p', selected.minimum_met ?
        t('両期間の各群で10標本以上。集計は記述統計で、対象銘柄・市場環境の差が残ります。',
          'All groups in both periods have at least ten observations. This is descriptive and remains subject to differences in assets and market conditions.') :
        t('標本不足。両期間の各群で10標本が揃うまでは探索結果です。',
          'Insufficient samples. The results remain exploratory until each group in both periods has ten observations.'), 'caption'));
      if (!rows[0].tail.estimable) results.append(node('p', t('正の終値がある観測を使用するため、全損・価格のない廃止銘柄は評価不能です。',
        'Total loss and delistings without prices cannot be measured from this positive-close sample.'), 'caption'));
      else rankBars(results, rows.filter(({tail}) => tail.rate != null).map(({period,label,row,tail}) => ({label:period + ' · ' + label,
        value:tail.rate, text:pct(tail.rate), note:tail.hits + '/' + row.count})), {baseline:1});
      results.append(table([t('期間と条件','Period and group'), 'N', t('該当率（95%区間）','Rate (95% interval)'),
        t('平均','Mean'), t('中央値','Median'), t('上昇割合','Share up'), t('対BTC平均差','Mean versus BTC'),
        t('費用後平均','Mean after costs')], rows.map(({period,label,row,tail}) => [period + ' · ' + label,
          row.count, tail.rate == null ? '—' : pct(tail.rate) + ' (' + tail.wilson_95.map(pct).join('–') + ')',
          signed(row.mean), signed(row.median), row.count ? pct(row.up_probability) : '—',
          row.btc_count ? (row.btc_mean_difference * 100).toFixed(2) + ' pp (n=' + row.btc_count + ')' : '—', signed(row.net_scenario)])));
      const points = value => (value * 100).toFixed(2) + ' pp';
      const ratio = value => value == null ? '—' : value.toFixed(2) + '×';
      const interval = (range, display) => range.map(display).join(' – ');
      results.append(node('p', t('該当群と比較群の差・比率。括弧は多重比較を補正した95%区間です。相関の記述です。',
        'Difference and ratio for matched versus comparison groups. Parentheses show multiplicity-adjusted 95% intervals. Results describe associations.'), 'caption'),
        table([t('期間','Period'), t('絶対割合差','Absolute rate difference'), t('比率','Rate ratio')], periods.map(([period,group]) => {
          const result = group.contrasts[threshold.value][direction.value];
          return result ? [period, points(result.rate_difference) + ' (' + interval(result.difference_adjusted_interval, points) + ')',
            ratio(result.risk_ratio) + ' (' + interval(result.ratio_adjusted_interval, ratio) + ')'] : [period, '—', '—'];
        })));
    }
    pattern.addEventListener('change', showStudy);
    horizon.addEventListener('change', () => { setThresholds(); showStudy(); });
    direction.addEventListener('change', showStudy);
    threshold.addEventListener('change', showStudy);
    setThresholds();
    showStudy();
    research.append(link(t('検証データ（JSON）','Study data (JSON)'), '/spike-research.json'));
    if (signals.forward?.statuses) {
      const tracking = node('details', null, 'signal-secondary');
      tracking.append(node('summary', t('前向き検証の進捗', 'Prospective evaluation progress')),
        node('p', t('事前登録を24時間後の価格で確認。評価済みは銘柄内で期間を重ねない集計です。',
          'Registrations are tracked to their 24-hour price outcomes. Evaluated windows do not overlap within each asset.'), 'caption'),
        table([t('条件','Rule'), t('登録','Registered'), t('期間待ち','Waiting'), t('価格欠損','Missing prices'), t('評価済み','Evaluated')],
          rules.map(id => {
            const row = signals.forward.statuses[id][24];
            return [word(id, 0), row.registered, row.waiting, row.missing_prices, row.evaluated];
          })));
      research.append(tracking);
    }
    host.append(research);
  }
}
