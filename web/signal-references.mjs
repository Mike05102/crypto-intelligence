import {DAY, pricePlot} from './price-chart.mjs';

export function signalReferences(host, id, row, symbol, market, ui) {
  const {node, t, table, date, format, link, chartLabels} = ui;
  const reference = node('div', null, 'signal-reference');
  const num = value => Number.isFinite(value) ? format.format(value) : '—';
  const usd = value => '$' + num(value);
  const ratio = new Intl.NumberFormat(document.documentElement.lang, {maximumFractionDigits:2});
  const heading = (ja, en) => reference.append(node('h4', t(ja, en)));
  const note = (ja, en) => reference.append(node('p', t(ja, en), 'caption'));
  const plot = (title, unit, rows, options = {}) => {
    const figure = node('figure', null, 'signal-evidence-chart');
    figure.append(node('figcaption', title));
    pricePlot(figure, [{rows, color:'var(--cyan)'}], {...chartLabels(title, unit, num), ...options});
    reference.append(figure);
  };
  const source = url => {
    const match = market.sources[url];
    if (match) reference.append(link(match.publisher + ' · ' + match.license, match.attribution ?? url));
  };
  if (id === 'CI-S01') {
    const archive = market.turnover_archive;
    const selectedVolume = () => ui.currentTurnover?.(symbol) ?? archive?.previous?.[symbol];
    if (selectedVolume() || archive?.by_asset?.[symbol]) {
      heading('参考24時間出来高', 'Reference 24-hour turnover');
      const live = node('div');
      reference.append(live);
      const update = () => {
        const volume = selectedVolume();
        if (!volume) return;
        const baseline = volume.volume_median_usd_30d;
        const time = typeof volume.time === 'number' ? volume.time * 1000 : volume.time;
        const stale = Date.now() - new Date(time).valueOf() > 3600000;
        live.replaceChildren(node('p', usd(volume.volume_usd_24h) + ' · ' + date(time) +
          (stale ? t(' · 更新遅れ', ' · Delayed') : '')));
        if (volume.retrieved_at || volume.retrieved) live.append(node('p', t('取得 ', 'Retrieved ') +
          date(volume.retrieved_at ?? volume.retrieved * 1000), 'caption'));
        if (baseline > 0) live.append(node('p', t('提供元の30日中央値 ', 'Provider 30-day median ') +
          usd(baseline) + ' · ' + ratio.format(volume.volume_usd_24h / baseline) + '×'));
        const record = market.sources[volume.source_url];
        if (record) live.append(link(record.publisher + ' · ' + record.license, record.attribution ?? volume.source_url));
      };
      update();
      ui.trackLiveReading?.(update);
      note('24時間集計と提供元の30日中央値は参考値です。正式判定は同時刻帯の20日分と当日の価格変化を使います。',
        'The rolling total and provider’s 30-day median are reference values. Formal detection uses 20 aligned days and the current price change.');
      if (!row) {
        const available = archive?.baselines?.[symbol] ?? 0;
        reference.append(node('p', t('直近の同時刻帯 ', 'Recent aligned observations ') +
          available + '/20 · ' + Math.max(0, 20 - available) + t('日不足', ' days short'), 'caption'));
        note('UTCの6時間枠ごとに連続20日を照合し、同じ時刻帯の次の観測で判定します。1日1銘柄1判定です。',
          'Each UTC six-hour slot needs 20 consecutive matching daily observations. The next matching observation can trigger one check per asset per day.');
      }
      if (archive?.by_asset?.[symbol]) {
        const series = node('div');
        reference.append(series);
        ui.savedTurnover(symbol, series, market.rolling_turnover?.[symbol]?.volume_median_usd_30d);
      }
    } else if (!row) {
      const series = market.history[symbol];
      const points = (series?.rows ?? []).flatMap(point => Number.isFinite(point.volume) ?
        [{end:point.end, value:point.volume}] : []);
      if (points.length) {
        plot(t('取得済みの日足出来高', 'Available daily volume'), symbol, points, {bars:true});
        source(series.source_url);
      }
    }
    const sol = symbol === 'SOL' ? market.sol_turnover_reference : null;
    if (sol?.rows.length) {
      const latest = sol.rows.at(-1);
      heading('SOLの別配信24時間出来高', 'Separately reported SOL 24-hour turnover');
      reference.append(node('p', usd(latest.usd) + ' · ' + date(latest.observed * 1000) +
        (Date.now() - latest.observed * 1000 > 1800000 ? t(' · 更新遅れ', ' · Delayed') : '')));
      plot(t('SOLの保存済み出来高観測', 'Archived SOL turnover observations'), 'USD',
        sol.rows.map(point => ({end:point.observed, value:point.usd})), {bars:true, barInterval:6*3600});
      note('Alternative.meの公表USD相当値。CoinSpectrumの複数市場集計とは対象が異なり、正式な急増判定には使いません。',
        'Alternative.me’s reported USD equivalent covers a different market universe and does not enter the formal volume surge rule.');
      source(sol.source_url);
    }
  }
  if (id === 'CI-S02') {
    const cohort = market.holder_cohorts?.[symbol];
    if (cohort?.samples.length) {
      heading('Bitfinexが2022年に公表したBTCアドレス群', 'Bitfinex BTC addresses disclosed in 2022');
      note('同じ公開アドレス群の残高を追跡します。取引所全体の残高、負債、顧客の購入や内部移動はこの記録では判別できません。',
        'Tracks the same disclosed addresses. It cannot identify total exchange balances, liabilities, customer purchases or internal movements.');
      if (cohort.status === 'historical') note('無料公開系列で確認できる過去の観測です。現在の残高と順位は更新されていません。',
        'Historical observations from the public series. Current balances and ranking are unavailable.');
      source(cohort.source_url);
    }
    const transfers = market.large_transfers;
    const windows = Object.values(transfers?.windows ?? {}).filter(window => window.assets[symbol]);
    if (windows.length) {
      heading('別集計の大口移転', 'Separately observed large transfers');
      const fields = [
        ['transfers', '移転', 'Transfers'], ['internal', '内部移動', 'Internal'],
        ['deposits', '取引所入金', 'Exchange deposits'], ['withdrawals', '取引所出金', 'Exchange withdrawals'],
        ['minted', '発行', 'Minted'], ['burned', '焼却', 'Burned'], ['unknown', '分類不明', 'Unclassified'],
      ].filter(([key]) => windows.some(window => window.assets[symbol][key] != null));
      reference.append(table([t('分類', 'Category'), ...windows.map(window => window.from_day.slice(5) + '〜' + window.through_day.slice(5))],
        fields.map(([key, ja, en]) => [t(ja, en), ...windows.map(window => num(window.assets[symbol][key]))])));
      note('提供元が分類した1億USD以上の移転件数。固定大口群の残高判定や購入の根拠には使いません。',
        'Provider-classified transfers of at least USD 100 million. These counts do not enter the fixed-cohort rule or establish purchases.');
      source(transfers.source_url);
    } else if (row) note('この銘柄の大口移転内訳は未収録です。', 'No separate transfer breakdown is available for this asset.');
  }
  if (id === 'CI-S03' && (market.chain_activity?.[symbol]?.daily?.length ||
      (row?.observations?.filter(point => point.values.scope === row.values.scope).length ?? 0) < 2)) {
    const activity = market.chain_activity?.[symbol] ?? market.network_activities?.[symbol];
    const daily = activity?.daily ?? [];
    if (daily.length) {
      const token = activity.scope === 'ethereum_token_transfers';
      const axis = new Intl.DateTimeFormat(document.documentElement.lang, {month:'numeric', day:'numeric', timeZone:'UTC'});
      const stamp = end => axis.format((end - DAY) * 1000);
      reference.append(node('p', date(daily.at(-1).time) + ' · ' +
        t('アドレス ', 'Addresses ') + num(daily.at(-1).active_addresses) + ' · ' +
        t('取引・移転 ', 'Transactions or transfers ') + num(daily.at(-1).transactions)));
      const indicators = [
        ['active_addresses', activity.chain ? t('日次の送信アドレス数', 'Daily unique senders') :
          t('日次活動アドレス', 'Daily active addresses'), t('アドレス', 'addresses')],
        ['transactions', token ? t('日次移転イベント数', 'Daily transfer events') :
          t('日次取引件数', 'Daily transactions'), t('件', 'events')],
      ];
      for (const [key, title, unit] of indicators) plot((activity.chain ? activity.chain + ' · ' : '') + title, unit,
        daily.flatMap(point => Number.isFinite(point[key]) ? [{end:Date.parse(point.time) / 1000,value:point[key]}] : []),
        {day:stamp,date:end => stamp(end) + ' UTC'});
      note('日次実測の履歴です。判定済みの日数は上の判定欄に表示します。',
        'Historical daily observations. The status above counts the days that the formal rule evaluated.');
      for (const url of activity.source_urls ?? []) {
        if (activity.chain) reference.append(link('Source: growthepie · CC BY 4.0', market.sources[url]?.attribution ?? url));
        else source(url);
      }
    }
  }
  if (id === 'CI-S04') {
    const panel = market.token_valuation;
    const payment = market.payment_peers;
    const asset = panel?.rows.find(point => point.symbol === symbol);
    const cash = payment?.rows.find(point => point.symbol === symbol && point.addresses && point.cap_usd);
    if (asset || cash) {
      const comparable = asset ? panel.rows.filter(point => point.scope === asset.scope) : payment.rows;
      const peers = comparable.filter(point => point.addresses > 0 && point.cap_usd > 0)
        .map(point => ({...point, multiple:point.cap_usd / point.addresses})).sort((a,b) => a.multiple - b.multiple);
      heading('同種銘柄の比較', 'Peer valuation comparison');
      const bars = node('ul', null, 'signal-peer-bars');
      for (const point of peers) {
        const bar = node('div');
        bar.setAttribute('aria-hidden', 'true');
        bar.style.setProperty('--peer-share', (point.multiple / peers.at(-1).multiple * 100) + '%');
        const item = node('li');
        if (point.symbol === symbol) item.dataset.selected = '';
        item.append(node('strong', point.symbol), bar, node('span', usd(point.multiple)));
        bars.append(item);
      }
      reference.append(node('p', t('活動アドレス当たりの時価評価 ', 'Valuation per active address ') +
        date(asset ? panel.time : payment.end), 'caption'), bars);
      reference.append(table([t('銘柄', 'Asset'), t('活動アドレス', 'Active addresses'),
        t('時価評価 USD', 'Valuation USD'), t('1アドレス当たり USD', 'USD per address')],
        peers.map(point => [point.symbol, num(point.addresses),
          (point.estimated ? '≈ ' : '') + usd(point.cap_usd), usd(point.multiple)])));
      if (row) reference.append(node('p', t('比較先の中央値 ', 'Peer median ') + usd(row.values.peer_median)));
      else note('照合できた値の参考比較です。同時点の適格な比較先が5銘柄揃うと判定できます。',
        'Reference comparison of matched values. Formal evaluation requires five qualifying peers at the same time.');
      const history = panel?.history?.[symbol] ?? [];
      if (history.length > 1) plot(t('同種中央値に対する評価の推移', 'Valuation relative to peer median'), '×', history,
        {references:[{value:1},{value:.5}],value:value => num(value) + '×'});
      reference.append(link('CryptoKeyhole · CC BY 4.0', asset?.cap_source ?? cash.cap_source));
      if (cash && !asset) source(payment.source_url);
    }
  }
  if (id === 'CI-S05') {
    const supply = market.supplies?.[symbol];
    const vesting = market.vesting_disclosures?.[symbol];
    if (supply?.recent?.length) {
      const title = t(...ui.supplyLabels[supply.scope]);
      reference.append(node('p', title + ' · ' + num(supply.amount) + ' ' + symbol + ' · ' + date(supply.time)));
      const points = supply.recent.map(point => ({end:point.end, value:point.close}));
      if (points.length > 1) plot(title, symbol, points);
      note(...ui.supplyNotes[supply.scope]);
      reference.append(link('CryptoKeyhole · CC BY 4.0', supply.attribution));
    } else {
      const reported = market.latest_tickers?.[symbol];
      if (reported?.reported_circulating > 0) {
        heading('提供元が公表した流通量', 'Provider-reported circulating supply');
        reference.append(node('p', num(reported.reported_circulating) + ' ' + symbol + ' · ' + date(reported.time)));
        note('公表時点の参考です。放出予定の判定には公式の日時と数量が必要です。',
          'Reference supply at the reported time. A formal unlock check needs an official date and quantity.');
        source(reported.source_url);
      }
    }
    if (vesting) {
      heading('財団が公表した供給計画', 'Foundation vesting disclosure');
      const schedule = vesting.tokens_per_month ? t('初期配分の公表算式による月間量 ', 'Monthly quantity from the original allocation formula ') +
        num(vesting.tokens_per_month) + ' ' + symbol : t('確認日付の未解除残高 ', 'Locked balance at disclosure ') +
        num(vesting.remaining_tokens) + ' ' + symbol + ' · ' + vesting.observed_on + ' · ' +
        t('公表満了月 ', 'Published end month ') + vesting.maturity_month;
      reference.append(node('p', schedule), link(t('財団の開示資料', 'Foundation disclosure'), vesting.source_url));
      note('公表された配分・権利確定の情報です。実際の放出量は未確認です。',
        'Describes published allocations and vesting. Actual releases remain unverified.');
    }
  }
  if (id === 'CI-S06' && !row) {
    const series = market.history[market.price_series_aliases?.[symbol]?.symbol ?? symbol];
    const points = (series?.rows ?? []).map(point => ({end:point.end, value:point.close}));
    if (points.length) {
      plot(t('照合済みの日足終値', 'Available daily closes'), series.currency, points);
      source(series.source_url);
    }
  }
  if (!reference.childElementCount) return false;
  host.append(reference);
  return true;
}
