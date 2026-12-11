import {DAY, pricePlot} from './price-chart.mjs';
import {coverageReason} from './market-data.mjs';

export function renderHomeQuotes(home, {node, link, t, day, date, format, jpy, names, sources, quoteAudit, chartLabels, $}) {
  const grid = $('home-quote-grid');
  if (!home?.rows.length) {
    grid.append(node('p', t('基準に合う銘柄を取得できませんでした。', 'No assets met the ranking criteria.')));
    return;
  }
  const {start, end, ranking_end, eligible} = home;
  $('home-window').textContent = day(start) + '–' + day(end - DAY) + ' UTC · ' +
    t('国内個人取扱の資料照合済み銘柄を同日の時価評価で順位付け ', 'Ranked by same-day valuation among assets with documented individual access ') +
    home.rows.length + '/' + eligible + ' · ' + t('評価日 ', 'Valuation date ') + day(ranking_end - DAY) +
    t(' UTC · 直近3日で取得銘柄数が最多日の80%以上の最新日を採用',
      ' UTC · Latest of the past three days with at least 80% of peak valuation coverage');
  $('home-method').append(t('90暦日。日次の価格観測を同日のECBレートで円換算。国内実売価格は未取得。為替がない日は空白。縦軸は銘柄別。',
    '90 calendar days. Daily price observations converted at same-date ECB rates. Domestic execution prices are unavailable. Days without FX remain blank. Each asset has its own vertical scale.'),
    ' ', link(t('ECB為替', 'ECB reference rates'), home.fx_source));
  const axis = {start, end:end - 1, compact:true};
  const attribution = url => {
    const source = sources[url];
    return link(source ? source.publisher + ' · ' + source.license : t('出典', 'Source'), source?.attribution ?? url);
  };
  for (const row of home.rows) {
    const asset = node('article', null, 'home-quote');
    asset.dataset.symbol = row.symbol;
    const heading = node('header', null, 'home-quote-heading');
    heading.append(node('h3', row.symbol), node('span', names.get(row.symbol) ?? row.symbol),
      link(t('分析', 'Analysis'), '#signals/' + encodeURIComponent(row.symbol) + '/chart'));
    asset.append(heading);
    const last = row.price.at(-1);
    asset.append(node('strong', last ? jpy(last.value) : t('参考円価格なし', 'No JPY reference'), 'home-quote-value'),
      node('p', last ? t('参考円 · ', 'Indicative JPY · ') + day(last.end) + ' UTC' :
        t('同日為替・USD終値の組がありません。', 'No matched USD close and FX observation.'), 'market-meta'));
    if (row.price.length) {
      if (row.sampled_boundary) {
        const basis = node('p', t('BTCはUTC日末15分以内に記録された参考価格。',
          'BTC uses a reference quote sampled within 15 minutes of the UTC close.'), 'market-meta');
        basis.append(' ', link('Data from Alternative.me', row.quote_terms));
        asset.append(basis);
      }
      const title = t('参考円価格', 'Indicative JPY price');
      pricePlot(asset, [{rows:row.price, color:'var(--cyan)'}], {...chartLabels(title, 'JPY', jpy), ...axis,
        date:seconds => day(seconds) + ' UTC'});
      asset.append(node('p', t('価格収録 ', 'Price days ') + row.price.length + '/90 · ' +
        t('同日為替欠測 ', 'FX missing ') + (row.close_days - row.price.length) + ' · ' +
        t('日次価格欠測 ', 'Daily prices missing ') + (90 - row.close_days), 'market-meta'));
      if (row.price_source) asset.append(attribution(row.price_source));
    }
    const providerRolling = row.volume_kind === 'provider_rolling';
    const rolling = row.volume_kind === 'rolling' || providerRolling;
    const title = providerRolling ? t('提供元の24h集計出来高', 'Provider’s rolling 24h turnover') :
      rolling ? t('保存した24h出来高', 'Saved rolling 24h turnover') :
      t('日足出来高', 'Daily volume');
    asset.append(node('h4', title));
    if (row.volume_latest) {
      const latest = row.volume_latest;
      asset.append(node('p', jpy(latest.value) + t('（参考円） · 観測 ', ' indicative JPY · Observed ') +
        date(latest.end * 1000) + (Date.now() - latest.end * 1000 > 7 * 3600000 ? t(' · 遅延', ' · delayed') : ''), 'market-meta'));
      asset.append(node('p', t('Alternative.meの取引所集計。CoinSpectrumとは集計範囲が異なります。',
        'Alternative.me aggregates a different set of markets from CoinSpectrum.') +
        ' · ECB ' + latest.fx_day, 'market-meta'), attribution(row.volume_source));
    }
    if (row.volume.length) {
      const unit = rolling ? 'JPY' : row.symbol;
      pricePlot(asset, [{rows:row.volume.map(point => ({...point, display:point.fx_day ?
        t('ECB ', 'ECB ') + point.fx_day : undefined})), color:'var(--volume-ink)'}],
      {...chartLabels(title, unit, rolling ? jpy : value => format.format(value) + ' ' + unit), ...axis, bars:true,
        ...(rolling ? {barInterval:21600} : {date:seconds => day(seconds) + ' UTC'})});
      asset.append(node('p', rolling
        ? t('参考円 · 観測直前のECB公表レートで換算。24h窓は重複。 ', 'Indicative JPY at the prior published ECB rate. Rolling windows overlap. ') +
          row.volume.length + '/' + row.rolling_count + t('観測を換算', ' observations converted')
        : t('基軸資産単位。日足 ', 'Base asset units. Daily coverage ') + row.daily_count + '/90', 'market-meta'));
      if (row.volume_source && !row.volume_latest) asset.append(attribution(row.volume_source));
    } else if (row.volume_latest) {
      asset.append(node('p', t('完了したUTC日内の履歴は収集中です。',
        'Completed-day chart history is still being collected.'), 'market-meta'));
    } else {
      const state = quoteAudit?.[row.symbol]?.turnover;
      const reason = state ? ' ' + coverageReason(t, state) : '';
      asset.append(node('p', t('期間内に表示できる出来高観測なし。', 'No usable volume observations in this window.') + reason, 'market-meta'));
    }
    grid.append(asset);
  }
}
