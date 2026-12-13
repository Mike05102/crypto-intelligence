import {DAY, pricePlot} from './price-chart.mjs';

export function signalEvidence(host, supporting, id, row, symbol, market, ui) {
  const {node, table, t, format, pct, date, chartLabels} = ui;
  const values = row.values;
  const observations = (row.observations ?? [{time:row.latest, values, matched:row.matched}]).filter(point =>
    (id !== 'CI-S01' || point.values.window_scope === values.window_scope) &&
    (id !== 'CI-S03' || point.values.scope === values.scope));
  const num = value => Number.isFinite(value) ? format.format(value) : '—';
  const ratio = value => Number.isFinite(value) ? num(value) + '×' : '—';
  const ratioScale = new Intl.NumberFormat(document.documentElement.lang, {maximumFractionDigits:2});
  const change = value => Number.isFinite(value) ? pct(value) : '—';
  const label = (ja,en) => t(ja,en);
  const ranges = {
    'CI-S01': label('直前20日中央値', 'Prior 20-day median'),
    'CI-S02': label('同じ追跡群の7日前残高', 'Same cohort’s balance 7 days earlier'),
    'CI-S03': label('直前30日中央値', 'Prior 30-day median'),
    'CI-S04': label('同種銘柄の中央値', 'Peer median'),
    'CI-S05': label('7日間・公表流通量比', '7 days, relative to disclosed supply'),
    'CI-S06': label('30日高値と直前7日高値', '30-day high and prior 7-day high'),
    'CI-S07': label('同時刻・同数量・費用後', 'Matching time and size, after fees'),
    'CI-S08': label('公式の現物取扱開始', 'Official spot opening'),
  };
  function figure(title, unit, series, options = {}, target = host) {
    const available = series.filter(line => line.rows.length);
    if (!available.length) return;
    const wrapper = node('figure', null, 'signal-evidence-chart');
    wrapper.append(node('figcaption', title));
    const legend = node('ul', null, 'analysis-legend');
    for (const line of available) {
      const key = node('li', line.label);
      key.style.setProperty('--series-color', line.color);
      legend.append(key);
    }
    wrapper.append(legend);
    pricePlot(wrapper, available, {...chartLabels(title, unit, options.value ?? num), ...options});
    if (options.note) supporting.append(node('p', options.note, 'caption'));
    target.append(wrapper);
  }
  function line(heading, selector, color = 'var(--cyan)', settings = {}) {
    return {label:heading, color, ...settings, rows:observations.flatMap(point => {
      const value = selector(point.values);
      return Number.isFinite(value) ? [{end:point.time, value}] : [];
    })};
  }
  const mark = line(label('検出', 'Detection'), v => v.close).rows.filter(point =>
    observations.some(row => row.time === point.end && row.matched))
    .map(point => ({...point, label:label('回復条件を検出', 'Recovery threshold met')}));
  const details = (measure, observed, baseline, threshold) => [measure, observed, baseline, threshold];
  let comparisons;
  let explanation;
  switch (id) {
    case 'CI-S01': {
      const unit = values.window_scope === 'reference_turnover' ? 'USD' : symbol === 'GRAM' ? 'USDT' : symbol;
      const title = label('出来高と平常時の比較', 'Volume against normal activity');
      comparisons = [details(label('出来高', 'Volume'), num(values.volume) + ' ' + unit,
        num(values.baseline) + ' ' + unit, num(values.baseline * 2) + ' ' + unit),
        details(label('平常時比', 'Volume ratio'), ratio(values.volume_ratio), '1×', '≥ 2×'),
        details(label('終値の変化', 'Close change'), change(values.close_change), '0%', '−3% … +3%')];
      figure(title, unit, [line(label('出来高', 'Volume'), v => v.volume, 'var(--cyan)', {bars:true}),
        line(label('20日中央値', '20-day median'), v => v.baseline, '#f7c575', {bars:false}),
        line(label('検出水準', 'Volume threshold'), v => v.baseline * 2, '#c2a2f7', {bars:false})], {bars:true});
      figure(label('終値の変化', 'Close change'), '%',
        [line(label('変化率', 'Change'), v => v.close_change)], {value:change,axis:change,signed:true,
          references:[{value:-.03},{value:0},{value:.03}]}, supporting);
      explanation = label('取引量が増えて価格の変化が小さい日を確認します。', 'Shows when trading rose while price moved little.');
      break;
    }
    case 'CI-S02':
      comparisons = [details(label('固定群の残高', 'Fixed-cohort balance'), num(values.current_balance) + ' ' + symbol,
        num(values.previous_balance) + ' ' + symbol, num(values.previous_balance * 1.02) + ' ' + symbol),
        details(label('7日変化', '7-day change'), change(values.increase), '0%', '≥ 2%')];
      figure(label('固定大口群の残高', 'Fixed large-holder cohort balances'), symbol,
        [line(label('観測残高', 'Observed balance'), v => v.current_balance),
          line(label('7日前残高', 'Balance seven days earlier'), v => v.previous_balance, '#f7c575')]);
      explanation = label('同じアドレス群の残高変化です。購入・入金・内部移動の内訳は未確認です。',
        'Tracks balances in the same addresses. Purchases, deposits and internal transfers remain unverified.');
      break;
    case 'CI-S03':
      comparisons = [details(label('活動アドレス', 'Active addresses'), num(values.active_addresses_count) + ' · ' + ratio(values.active_addresses),
        num(values.active_addresses_baseline), '≥ 1.5×'),
        details(label('取引・移転件数', 'Transactions or transfers'), num(values.transactions_count) + ' · ' + ratio(values.transactions),
          num(values.transactions_baseline), '≥ 1.5×')];
      figure(label('ネットワーク利用の平常比', 'Network usage compared with normal activity'), '×',
        [line(label('活動アドレス', 'Active addresses'), v => v.active_addresses),
          line(label('取引・移転件数', 'Transactions or transfers'), v => v.transactions, '#f7c575')],
        {references:[{value:1},{value:1.5}], value:number => ratioScale.format(number) + '×', axis:ratioScale.format});
      for (const [metric, term, unit] of [
        ['active_addresses', label('活動アドレス', 'Active addresses'), label('アドレス', 'addresses')],
        ['transactions', label('取引・移転件数', 'Transactions or transfers'), label('件', 'events')],
      ]) figure(term, unit, [line(label('実測値', 'Observed'), v => v[metric + '_count']),
        line(label('30日中央値', '30-day median'), v => v[metric + '_baseline'], '#f7c575')], {}, supporting);
      explanation = label('両方が平常時の1.5倍以上の日を確認します。アドレス数には同じ人の複数口座も含まれます。',
        'Looks for both measures reaching 1.5× normal. One person can use several addresses.');
      break;
    case 'CI-S04':
      comparisons = [details(label('単位利用当たり評価', 'Valuation per usage unit'), '$' + num(values.multiple),
        '$' + num(values.peer_median), '≤ $' + num(values.peer_median / 2)),
        details(label('比較中央値への比率', 'Share of peer median'), change(values.multiple / values.peer_median),
          '100%', '≤ 50%'), details(label('同種比較の件数', 'Comparable peers'), num(values.peers), '—', '≥ 5')];
      if (observations.length > 1) figure(label('時価評価と同種銘柄の基準', 'Valuation and peer baseline'), 'USD',
        [line(label('対象銘柄', 'Selected asset'), v => v.multiple),
          line(label('同種中央値', 'Peer median'), v => v.peer_median, '#f7c575'),
          line(label('検出水準', 'Threshold'), v => v.peer_median / 2, '#c2a2f7')]);
      explanation = label('同種銘柄と同じ定義の利用件数で比較します。今後の価格はこの比較だけでは判断できません。',
        'Compares assets using the same definition of activity. Relative valuation alone cannot predict returns.');
      break;
    case 'CI-S05': {
      comparisons = [details(label('公表予定量', 'Announced amount'), num(values.scheduled) + ' ' + symbol,
        num(values.circulating_supply) + ' ' + symbol, num(values.circulating_supply * .01) + ' ' + symbol),
        details(label('流通量に対する割合', 'Share of circulating supply'), change(values.ratio), '0%', '≥ 1%')];
      const days = values.release_days ?? [];
      if (values.schedule?.length) {
        const schedule = values.schedule.map(point => ({
          end:point.day ? Date.parse(point.day) / 1000 : point.time,
          value:point.quantity,
        }));
        figure(label('公表された権利確定予定', 'Announced vesting date'), symbol,
          [{label:label('予定量', 'Scheduled quantity'), color:'#f7c575',rows:schedule}],
          {bars:true, date:stamp=>new Date(stamp * 1000).toISOString().slice(0,10),
            note:label('当日分として公表された量。実放出・売却・流通増加は未確認です。',
              'Announced quantity for this date. Actual release, selling and circulation change remain unverified.')});
      } else if (days.length) {
        host.append(node('p', days.join(' / ') + ' UTC', 'caption'));
      }
      explanation = label('公表された今後7日間の予定量を流通量と比較します。',
        'Compares the amount scheduled for the next seven days with circulating supply.');
      break;
    }
    case 'CI-S06':
      comparisons = [details(label('前日下落率', 'Prior drawdown'), change(values.drawdown), '0%', '≤ −15%'),
        details(label('当日終値', 'Daily close'), num(values.close), num(values.trigger), '> ' + num(values.trigger)),
        details(label('回復水準からの乖離', 'Distance from recovery threshold'),
          change(values.close / values.trigger - 1), '0%', '> 0%')];
      figure(label('終値・回復水準・検出点', 'Closes, recovery threshold and detections'), market.history[symbol]?.currency ?? 'USD',
        [line(label('日足終値', 'Daily close'), v => v.close),
          line(label('直前7日高値', 'Prior seven-day high'), v => v.trigger, '#f7c575')], {detections:mark});
      explanation = label('前日が30日高値から15%以上下落し、当日が直前7日高値を超えた点を示します。',
        'Marks a close above the prior seven-day high after the previous close was at least 15% below its 30-day high.');
      break;
    case 'CI-S07':
      comparisons = [details(label('手数料控除後の差', 'Net spread'), change(values.net_spread), '0%', '≥ 0.5%'),
        details(label('比較数量', 'Comparable size'), num(values.quantity) + ' ' + symbol, '—', '—')];
      figure(label('同時刻・同数量で比較した価格差', 'Price spread at matching time and size'), '%',
        [line(label('費用後', 'After fees'), v => v.net_spread)],
        {value:change,axis:change,signed:true,references:[{value:.005}]});
      explanation = label('買いと売りの両方の注文板を対象に、手数料後の差を表示します。', 'Shows the fee-adjusted gap using both sides’ order books.');
      break;
    case 'CI-S08': {
      const listing = values.listing_time ?? (Date.parse(values.listing_day + 'T00:00:00+09:00') / 1000);
      comparisons = [details(label('現物取扱開始', 'Spot opening'), values.listing_day ?? date(listing * 1000),
        values.operator ?? '—', label('公式資料で確認', 'Verified in official source')),
        details(label('確認済み価格変化', 'Observed price change'), change(values.observed_change), '—', '—')];
      if (Number.isFinite(values.before_close) && Number.isFinite(values.after_close)) {
        comparisons.push(details(label('上場前・上場後終値', 'Pre- and post-listing closes'), num(values.after_close),
          num(values.before_close), values.currency ?? market.history[symbol]?.currency ?? '—'));
      }
      const history = market.history[market.price_series_aliases?.[symbol]?.symbol ?? symbol];
      if (history?.rows.length && Number.isFinite(listing)) {
        const listingChart = node('div');
        host.append(listingChart);
        const window = points => points.filter(point => Math.abs(point.end - listing) <= 7 * DAY)
          .map(point => ({end:point.end,value:point.close}));
        const chart = (points) => {
          const rows = window(points);
          if (rows.length) figure(label('取扱開始の前後7日', 'Closes within seven days of listing'), history.currency,
            [{label:label('日足終値', 'Daily close'), color:'var(--cyan)', rows}], {start:listing-7*DAY, end:listing+7*DAY,
              note:label('公開された開始日の前後を表示します。実測のない日は空白です。',
                'Shows prices around the published opening, with gaps where no observation exists.'),
              detections:rows.filter(point => point.end === values.after)
                .map(point => ({...point,label:label('取扱開始後の比較終値', 'Comparison close after opening')}))}, listingChart);
          else listingChart.append(node('p', label('取扱開始前後の日足は未収録です。', 'Daily closes around this opening are unavailable.'), 'caption'));
        };
        if (values.price_window?.length) chart(values.price_window);
        else if (history.rows[0].end <= listing - 7 * DAY || !ui.loadHistory) chart(history.rows);
        else void ui.loadHistory(symbol).then(chart, () => chart(history.rows));
      } else host.append(node('p', label('取扱開始前後の日足は未収録です。', 'Daily closes around this opening are unavailable.'), 'caption'));
      explanation = label('取扱開始は業者ごとに異なります。時刻が公表された場合はその時刻を使用します。',
        'Each venue has its own opening. The published time is used when available.');
      break;
    }
  }
  const grid = table([label('観測項目', 'Measurement'), label('実測', 'Observed'), label('比較基準', 'Baseline'), label('検出条件', 'Threshold')], comparisons);
  grid.classList.add('signal-measurements');
  supporting.append(grid, node('p', ranges[id] + ' · ' + explanation, 'caption'));
}

export function outcomeFigure(host, rows, ui) {
  const {node,t,chartLabels,pct} = ui;
  const title = t('平均・中央値リターン', 'Mean and median returns');
  const label = value => value < 48 ? value + t('時間', 'h') : (value / 24) + t('日', 'd');
  host.append(node('h4', title));
  pricePlot(host, [{label:t('平均', 'Mean'), rows:rows.map(row => ({end:row.hours,value:row.mean})), color:'var(--cyan)'},
    {label:t('中央値', 'Median'), rows:rows.map(row => ({end:row.hours,value:row.median})), color:'#f7c575'}],
    {...chartLabels(title, '%', pct), day:stamp=>label(Math.round(stamp)), date:label, axis:pct,
      references:[{value:0}], signed:true, minimumSpan:1});
  host.append(node('p', t('青緑は平均、金は中央値。期間別の標本数と勝率は表で確認できます。',
    'Teal is the mean and gold is the median. The table gives sample counts and positive shares.'), 'caption'));
}
