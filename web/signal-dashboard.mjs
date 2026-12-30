import {DAY, pricePlot} from './price-chart.mjs';
import {signalLabels} from './signal-methods.mjs';

export function mountSignalDashboard(host, market, ui) {
  const {node, table, link, t, date, format, pct, chartLabels, names, venues, symbols, currentTurnover} = ui;
  const {signals, history} = market;
  const rules = Object.keys(signals.rules);
  const available = id => signals.coverage[id] ?? {};
  const sample = id => signals.performance[id].find(row => row.hours === 24);
  const built = Date.parse(market.built_at) / 1000;
  const lastEvents = id => signals.events.filter(event => event.id === id).reverse();
  const fresh = time => time >= built - 7 * DAY;
  const name = id => t(...signalLabels[id]);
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
  const turnover = Object.entries(market.rolling_turnover ?? {})
    .sort(([, a], [, b]) => b.volume_usd_24h - a.volume_usd_24h);
  const card = (heading, className = 'signal-card') => {
    const section = node('section', null, className);
    section.append(node('h2', heading));
    return section;
  };
  const unavailable = () => node('p', t('検証できる観測値がまだ揃っていません。', 'Comparable observations are still pending.'), 'signal-empty');
  const grid = node('div', null, 'signal-overview');
  const overview = node('div', null, 'market-signal-overview');
  const controls = node('div', null, 'world-controls');
  const label = node('label', t('表示', 'View'));
  const picker = node('select');
  picker.id = 'market-signal-choice';
  for (const id of ['', ...rules]) {
    const option = node('option', id ? name(id) : t('市場の概要', 'Market overview'));
    option.value = id;
    picker.append(option);
  }
  label.append(picker);
  controls.append(label);
  overview.append(grid);
  host.append(controls, overview);

  function rankBars(target, entries, {signedBars = false, baseline = 0, all = false} = {}) {
    const show = all ? entries : entries.slice(0, 5);
    const size = Math.max(...show.map(item => Math.abs(item.value)), baseline, 1e-9);
    const list = node('ol', null, signedBars ? 'signal-rank signal-rank-signed' : 'signal-rank');
    for (const {label, value, text, note, href} of show) {
      const row = node('li');
      const caption = node('div', null, 'signal-rank-name');
      caption.append(href ? link(label, href) : node('strong', label));
      if (note) caption.append(node('small', note));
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
      target.append(node('p', group.length + t(' 銘柄', ' assets') +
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
  if (volumeRows.length) rankBars(volumeCard, volumeRows.map(([symbol, row]) => ({label:symbol, value:row.values.volume_ratio,
    text:multiplier.format(row.values.volume_ratio) + '×', note:row.matched ? t('検出', 'Detected') : t('該当なし', 'No match'),
    href:assetMethod(symbol, 'CI-S01')})), {baseline:2});
  else volumeCard.append(node('p', t('直近の正式判定データなし', 'No recent formal checks'), 'caption'));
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
        href:assetMethod(symbol, 'CI-S01'), turnover:row.volume_usd_24h, median:row.volume_median_usd_30d, source:row.source_url}))
      .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
    const wasOpen = liveVolume.querySelector('details')?.open ?? false;
    liveVolume.replaceChildren();
    if (!readings.length) return;
    const current = node('details', null, 'signal-secondary');
    current.open = wasOpen;
    current.append(node('summary', t('参考出来高の詳細・出典', 'Reference turnover details and sources')));
    if (baselines.length) {
      liveVolume.append(node('h3', t('参考・30日中央値比', 'Reference · vs 30-day median')),
        ...(Date.now() - latestReference > 3600000 ? [node('p', t('一部の参考出来高に更新遅れ', 'Reference turnover delayed'), 'caption')] : []));
      rankBars(liveVolume, baselines.map(row => ({...row, text:multiplier.format(row.value) + '×'})), {baseline:1});
      current.append(table([t('銘柄', 'Asset'), t('24時間出来高（USD）', '24h turnover (USD)'), t('30日中央値（USD）', '30-day median (USD)')],
        baselines.slice(0,5).map(row => [link(row.label,row.href), '$' + formatNumber(row.turnover), '$' + formatNumber(row.median)])));
      for (const url of new Set(baselines.map(row => row.source))) {
        const source = market.sources[url];
        if (source) current.append(link(source.publisher + ' · ' + source.license, source.attribution ?? url), ' ');
      }
    }
    current.append(node('h3', t('参考・24時間の現物出来高（USD）', 'Reference 24h spot turnover (USD)')));
    rankBars(current, [...readings].sort(([,a],[,b]) => b.volume_usd_24h - a.volume_usd_24h)
      .map(([symbol, row]) => ({label:symbol, value:row.volume_usd_24h,
      text:'$' + formatNumber(row.volume_usd_24h)})));
    liveVolume.append(current);
  }
  updateVolume();
  document.addEventListener('ci-market-observations', updateVolume);
  grid.append(volumeCard);

  const holderCard = card(t('大口残高の7日間変化', 'Seven-day large-holder balance changes'));
  comparableRanking(holderCard, 'CI-S02', v => v.increase, signed, {signedBars:true});

  const valuationCard = card(t('利用実績に対する評価額ランキング', 'Valuation relative to activity'));
  valuationCard.append(node('p', t('1×は同種銘柄の中央値', '1× is the peer median'), 'caption'));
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
    target.append(node('h3', title));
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
    const outcome = event.outcomes?.find(row => row.hours === 24);
    target.append(node('p', t('検出前 ', 'Before detection ') + signed(event.values.drawdown) +
      ' · ' + t('24時間後 ', '24h after ') + (outcome ? signed(outcome.change) : t('未確定', 'Pending')), 'signal-keyline'));
    plot(target, event.symbol + ' ' + t('日足終値', 'daily closes'), 'USD',
      rows, {references:[{value:ruleLevel}], detections:[{end:event.time, value:event.values.close, label:message}], value:v => '$' + formatNumber(v)});
    target.append(node('p', t('● 検出点　┄ 直前7日高値', '● Detection · ┄ Prior seven-day high'), 'caption'));
  }

  const recoveryCard = card(t('回復初動シグナル', 'Recovery signals'));
  const recovery = lastEvents('CI-S06')[0];
  recoveryPlot(recoveryCard, recovery);
  grid.append(recoveryCard, holderCard, valuationCard);

  const returns = card(t('検出24時間後の平均騰落率', 'Mean return 24 hours after detection'));
  rankBars(returns, rules.filter(id => sample(id)?.count).map(id => ({label:name(id), value:sample(id).mean,
    text:signed(sample(id).mean), note:formatNumber(sample(id).count) + t(' 件', ' samples')})), {signedBars:true, all:true});
  overview.append(returns);

  function currentState(id) {
    if (!signals.evaluated.includes(id)) return t('データ不足', 'Insufficient data');
    const rows = Object.values(available(id));
    const recent = rows.filter(row => fresh(row.latest));
    if (!recent.length) return t('過去の判定のみ', 'Historical checks only');
    const count = recent.filter(row => row.matched).length;
    return count > 0 ? t('直近7日で ', 'Last 7 days: ') + count + t(' 銘柄が該当', ' matched') :
      t('直近7日・判定済み、該当なし', 'Last 7 days: checked, no matches');
  }

  function selectedChart(target, supporting, id) {
    const events = lastEvents(id);
    if (id === 'CI-S01') {
      const dex = market.dex_activity;
      const pool = dex?.multi_pool?.rows?.length ? dex.multi_pool : dex;
      if (!pool?.rows?.length) { target.append(unavailable()); return; }
      const rows = pool.rows.slice(-60).map(row => ({end:row.end, value:row.volume}));
      const hits = events.filter(event => event.symbol === pool.symbol && event.venue === pool.venue)
        .map(event => ({end:event.observed_end, value:event.values.volume, label:t('出来高急増を検出', 'Volume surge detected')}));
      plot(target, pool.pair + ' · ' + pool.venue, 'USDT', rows, {bars:true, detections:hits});
      supporting.append(node('p', t('TONチェーンのネイティブ通貨GRAM。米ドル建ての参考価格指数は旧称Toncoin（TON）の銘柄コードで記録されています。',
        'GRAM is native to the TON chain. The reference USD price index is recorded under its former Toncoin (TON) code.'), 'caption'));
    }
    if (id === 'CI-S02') {
      const rows = (market.holder_activity?.samples ?? []).map(row => ({
        end:Date.parse(row.observed_at) / 1000, value:row.current_balance,
      }));
      plot(target, t('固定大口アドレス群の残高推移', 'Fixed large-address cohort balances'), 'GRAM', rows);
      const btc = market.holder_cohorts?.BTC;
      if (btc?.samples.length) {
        plot(supporting, t('BTC · Bitfinex公開アドレス群の過去残高', 'BTC · historical Bitfinex disclosed-address balances'), 'BTC',
          btc.samples.map(row => ({end:Date.parse(row.observed_at) / 1000, value:row.current_balance})));
        supporting.append(link('CryptoKeyhole · CC BY 4.0', market.sources[btc.source_url].attribution));
      }
      supporting.append(node('p', t('残高増加には保管や移動も含まれます。', 'Balance increases can include custody and transfers.'), 'caption'));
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
      for (const [days, label] of [['7', t('7日', '7 days')], ['previous_7', t('その前の7日', 'Prior 7 days')],
        ['30', t('30日', '30 days')]]) {
        if (!tape.windows[days]) continue;
        const button = node('button', label);
        button.type = 'button';
        button.onclick = () => showWindow(days);
        buttons[days] = button;
        tabs.append(button);
      }
      showWindow('7');
      supporting.append(node('h3', heading), tabs, content,
        node('p', t('公開元が分類した移転の取引数を種別ごとに集計。取引所の総入出金や大口保有残高とは集計範囲が異なります。',
          'Counts transactions by the publisher’s transfer categories. Coverage differs from total exchange flows and from the large-holder balance sample.'), 'caption'),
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
      supporting.append(node('p', t('破線は最新日のアドレス数の基準。判定には取引または移転件数の条件も必要です。',
        'The dashed line is the address threshold on the latest day. Transactions or token transfers must also reach their threshold.'), 'caption'));
    }
    if (id === 'CI-S04') {
      const valuation = market.token_valuation;
      if (!valuation?.rows?.length) {
        target.append(unavailable());
        const peers = ['APE', 'AXS', 'GALA', 'IMX', 'MANA', 'SAND'];
        const missingCaps = peers.filter(symbol => !market.market_caps?.[symbol]);
        const missingNetwork = peers.filter(symbol => market.network_activities?.[symbol]?.scope !== 'ethereum_token_transfers');
        const reasons = node('ul', null, 'signal-coverage-reasons');
        if (missingCaps.length) reasons.append(node('li', t('評価額の確定資料が不足：', 'Missing confirmed valuation observations: ') + missingCaps.join('、')));
        if (missingNetwork.length) reasons.append(node('li', t('同一条件の利用実績が不足：', 'Missing comparable network observations: ') + missingNetwork.join('、')));
        if (!missingCaps.length && !missingNetwork.length) reasons.append(node('li', t('6銘柄の共通観測日が確定していません。', 'No verified common observation day for all six assets.')));
        target.append(reasons, node('p', t('6銘柄の条件を揃えるまで割安・割高の判定は行いません。', 'No under- or overvaluation conclusion until comparable evidence for all six assets is available.'), 'caption'));
        return;
      }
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
      target.append(figure, historyChart);
      supporting.append(node('p', t('緑は条件該当。推移の破線は同種中央値の0.5倍です。過去は現在取得したデータで比較します。',
        'Green marks a match. The history threshold is half the peer median. Historical comparisons use the current data vintage.'), 'caption'));
    }
    if (id === 'CI-S05') {
      const upcoming = event => event.values.release_days?.some(day => Date.parse(day + 'T00:00:00Z') / 1000 >= Math.floor(built / DAY) * DAY);
      for (const [container, label, rows] of [[target, t('今後の公表予定', 'Upcoming published dates'), events.filter(upcoming)],
        [supporting, t('過去の公式発表', 'Past announcements'), events.filter(event => !upcoming(event))]]) {
        container.append(node('h3', label));
        if (rows.length) container.append(table([t('銘柄', 'Asset'), t('権利確定日', 'Vesting date'), t('数量', 'Amount'),
          t('当時の流通量比', 'Share of reported supply')], rows.map(event => [
          link(event.symbol, event.sources[0]), (event.values.release_days ?? []).join(' · '),
          formatNumber(event.values.scheduled), pct(event.values.ratio),
        ])));
        else container.append(node('p', t('収録なし', 'No records'), 'caption'));
      }
    }
    if (id === 'CI-S05') {
      const context = Object.entries(market.vesting_disclosures ?? {});
      if (context.length) {
        supporting.append(node('h3', t('供給計画の公式開示', 'Official vesting disclosures')),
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
      else target.append(node('p', t('同時刻に比較できる取引所の板データがありません。',
        'No synchronized order books are available for comparison.'), 'signal-empty'));
      target.append(link(t('国内取扱は銘柄一覧へ', 'Domestic spot availability in the asset directory'), '#directory'));
    }
    if (id === 'CI-S08') {
      const priced = events.filter(event => Number.isFinite(event.values.observed_change));
      if (priced.length) rankBars(target, priced.map(event => ({label:event.symbol, value:event.values.observed_change,
        text:signed(event.values.observed_change), note:(event.values.operator ?? '') + ' · ' + (event.values.listing_day ?? stamp(event.time))})),
      {signedBars:true});
      (priced.length ? supporting : target).append(table([t('銘柄', 'Asset'), t('上場', 'Opening'), t('直前のUSD終値', 'Pre-opening USD close'),
        t('直後のUSD終値', 'Post-opening USD close'), t('変化', 'Change')], events.map(event => [
        event.price_symbol && Number.isFinite(event.values.before_close) ? link(event.symbol + ' · ' + t('旧', 'former ') + event.price_symbol, event.sources.at(-1)) : link(event.symbol, event.sources[0]),
        event.values.listing_day ?? stamp(event.values.listing_time ?? event.time),
        formatNumber(event.values.before_close), formatNumber(event.values.after_close), signed(event.values.observed_change),
      ])));
    }
  }

  const compare = node('details', null, 'signal-evidence-method');
  compare.append(node('summary', t('分析別の判定対象と検証成績', 'Coverage and outcomes by signal')),
    table([t('分析', 'Analysis'), t('判定対象', 'Assets checked'), t('24時間平均', '24h mean')],
      rules.map(id => [
        name(id), signals.evaluated.includes(id) ? formatNumber(Object.keys(available(id)).length) : t('データ不足', 'Insufficient data'),
        sample(id)?.count ? signed(sample(id).mean) : '—',
      ])));
  overview.append(compare);
  const selected = node('section', null, 'signal-rule-selected');
  selected.hidden = true;
  host.append(selected);

  function selectRule() {
    const id = picker.value;
    overview.hidden = Boolean(id);
    selected.hidden = !id;
    if (!id) return;
    const rows = Object.values(available(id));
    const events = lastEvents(id);
    const heading = node('header', null, 'signal-heading');
    heading.append(node('h3', name(id)), node('span', currentState(id), 'asset-signal-status'));
    selected.replaceChildren(heading);
    const result = sample(id);
    if (result?.count) {
      const summary = node('dl', null, 'signal-figures market-analysis-at-a-glance');
      for (const [label, reading] of [
        [t('検出24時間後の平均', 'Mean 24h after detection'), signed(result.mean)],
        [t('検証件数', 'Historical samples'), formatNumber(result.count)],
      ]) {
        const metric = node('div');
        metric.append(node('dt', label), node('dd', reading));
        summary.append(metric);
      }
      selected.append(summary);
    }
    const supporting = node('details', null, 'signal-evidence-method');
    selectedChart(selected, supporting, id);
    if (supporting.childElementCount) {
      supporting.prepend(node('summary', t('データ・出典の詳細', 'Data and source details')));
      selected.append(supporting);
    }
    if (events.length) {
      const eventDetails = node('details', null, 'signal-evidence-method');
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
      eventDetails.append(node('summary', t('検出記録', 'Detection records')), hits);
      selected.append(eventDetails);
    }
    if (rows.length && signals.performance[id].some(row => row.count && row.hours >= 24)) {
      const outcomes = node('details', null, 'signal-evidence-method');
      outcomes.append(node('summary', t('過去の検証成績', 'Historical outcomes') +
          (sample(id)?.count ? t('・24時間後平均 ', ' · 24h mean ') + signed(sample(id).mean) : '')),
        node('p', stamp(Math.min(...rows.map(row => row.first))) + ' → ' + stamp(Math.max(...rows.map(row => row.latest))) +
          ' · ' + t('観測期間。取引費用は実測未評価。', 'Observation window. Actual execution costs are pending.'), 'caption'),
        table([t('期間', 'Horizon'), t('標本', 'Samples'), t('平均', 'Mean'), t('中央値', 'Median'),
          t('上昇割合', 'Positive share'), t('対BTC平均差', 'Mean vs BTC'), t('最大下落', 'Worst drawdown')],
        signals.performance[id].filter(row => row.hours >= 24).map(row => [
          row.hours === 24 ? '24h' : row.hours / 24 + 'd', row.count, signed(row.mean), signed(row.median),
          row.count ? pct(row.up_probability) : '—', signed(row.btc_mean_difference), signed(row.max_adverse),
        ])));
      selected.append(outcomes);
    }
  }
  picker.addEventListener('change', selectRule);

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
      const option = node('option', row.rules.map(id => qualifier[id] ?? name(id)).join(' + '));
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
    const methodology = node('details', null, 'signal-evidence-method');
    methodology.append(node('summary', t('検証方法・データ', 'Study methods and data')),
      node('p', t('次のUTC終値から終了日の終値までを比較。比較群は同じデータが揃い、条件が成立しなかった観測です。',
      'Returns run from the next UTC close to the closing price at the horizon. Comparison observations had all required inputs and did not match.'), 'caption'),
      node('p', t('分割日時 ', 'Time split ') + stamp(study.split) + ' · ' +
        t('同じ価格系列では期間を重複させず、条件揃い後の終値から追跡。費用は往復0.5%を仮定します。',
          'Non-overlapping windows per price series start after the inputs were available. Net returns assume a 0.5% round trip.'), 'caption'),
      node('p', t('価格低迷は前日終値が直前30日高値を15%以上下回る状態。供給安定は確定日足が8日揃い、供給の7日変化が±1%以内です。',
        'Price weakness means the prior close was at least 15% below the 30-day high. Stable supply requires eight consecutive final readings and a seven-day change within ±1%.'), 'caption'),
      link(t('検証データ（JSON）','Study data (JSON)'), '/spike-research.json'));
    research.append(controls, results, methodology);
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
      const stats = node('details', null, 'signal-evidence-method');
      const wasOpen = results.querySelector('details')?.open ?? false;
      stats.open = wasOpen;
      stats.append(node('summary', t('検証の詳細・統計表', 'Detailed research statistics')),
        node('p', selected.minimum_met ?
          t('両期間の各群で10標本以上。集計は記述統計で、対象銘柄・市場環境の差が残ります。',
            'All groups in both periods have at least ten observations. This is descriptive and remains subject to differences in assets and market conditions.') :
          t('標本不足。両期間の各群で10標本が揃うまでは探索結果です。',
            'Insufficient samples. The results remain exploratory until each group in both periods has ten observations.'), 'caption'));
      results.replaceChildren(node('p', selected.minimum_met ?
        t('過去の検証結果', 'Historical outcomes') : t('標本不足・参考結果', 'Exploratory · small sample'), 'signal-keyline'));
      if (!rows[0].tail.estimable) results.append(node('p', t('正の終値がある観測を使用するため、全損・価格のない廃止銘柄は評価不能です。',
        'Total loss and delistings without prices cannot be measured from this positive-close sample.'), 'caption'));
      else rankBars(results, rows.filter(({tail}) => tail.rate != null).map(({period,label,row,tail}) => ({label:period + ' · ' + label,
        value:tail.rate, text:pct(tail.rate), note:tail.hits + '/' + row.count})), {baseline:1});
      stats.append(table([t('期間と条件','Period and group'), 'N', t('該当率（95%区間）','Rate (95% interval)'),
        t('平均','Mean'), t('中央値','Median'), t('上昇割合','Share up'), t('対BTC平均差','Mean versus BTC'),
        t('費用後平均','Mean after costs')], rows.map(({period,label,row,tail}) => [period + ' · ' + label,
          row.count, tail.rate == null ? '—' : pct(tail.rate) + ' (' + tail.wilson_95.map(pct).join('–') + ')',
          signed(row.mean), signed(row.median), row.count ? pct(row.up_probability) : '—',
          row.btc_count ? (row.btc_mean_difference * 100).toFixed(2) + ' pp (n=' + row.btc_count + ')' : '—', signed(row.net_scenario)])));
      const points = value => (value * 100).toFixed(2) + ' pp';
      const ratio = value => value == null ? '—' : value.toFixed(2) + '×';
      const interval = (range, display) => range.map(display).join(' – ');
      stats.append(node('p', t('該当群と比較群の差・比率。括弧は多重比較を補正した95%区間です。相関の記述です。',
        'Difference and ratio for matched versus comparison groups. Parentheses show multiplicity-adjusted 95% intervals. Results describe associations.'), 'caption'),
        table([t('期間','Period'), t('絶対割合差','Absolute rate difference'), t('比率','Rate ratio')], periods.map(([period,group]) => {
          const result = group.contrasts[threshold.value][direction.value];
          return result ? [period, points(result.rate_difference) + ' (' + interval(result.difference_adjusted_interval, points) + ')',
            ratio(result.risk_ratio) + ' (' + interval(result.ratio_adjusted_interval, ratio) + ')'] : [period, '—', '—'];
        })));
      results.append(stats);
    }
    pattern.addEventListener('change', showStudy);
    horizon.addEventListener('change', () => { setThresholds(); showStudy(); });
    direction.addEventListener('change', showStudy);
    threshold.addEventListener('change', showStudy);
    setThresholds();
    showStudy();
    if (signals.forward?.statuses) {
      const tracking = node('details', null, 'signal-secondary');
      tracking.append(node('summary', t('前向き検証の進捗', 'Prospective evaluation progress')),
        node('p', t('事前登録を24時間後の価格で確認。評価済みは銘柄内で期間を重ねない集計です。',
          'Registrations are tracked to their 24-hour price outcomes. Evaluated windows do not overlap within each asset.'), 'caption'),
        table([t('条件','Rule'), t('登録','Registered'), t('期間待ち','Waiting'), t('価格欠損','Missing prices'), t('評価済み','Evaluated')],
          rules.map(id => {
            const row = signals.forward.statuses[id][24];
            return [name(id), row.registered, row.waiting, row.missing_prices, row.evaluated];
          })));
      research.append(tracking);
    }
    overview.append(research);
  }
}
