import {DAY, pricePlot} from './price-chart.mjs';

export function renderHomeQuotes(home, {node, link, t, day, format, jpy, names, sources,
  presentQuote, presentVolume, latestReading, chartLabels, $}) {
  const grid = $('home-quote-grid');
  if (!home?.rows.length) {
    grid.append(node('p', t('主要銘柄のデータがありません。', 'Leading-asset data is unavailable.')));
    return;
  }
  const {start, end, ranking_end, eligible} = home;
  $('home-window').textContent = day(start) + '–' + day(end - DAY) + ' UTC · ' +
    t('国内個人取扱の資料照合済み銘柄を同日の時価評価で順位付け ', 'Ranked by same-day valuation among assets with documented individual access ') +
    home.rows.length + '/' + eligible + ' · ' + t('評価日 ', 'Valuation date ') + day(ranking_end - DAY) + ' UTC';
  $('home-method').append(t('日足と最新観測を区別しています。参照為替はECB。休業日は直前公表値を使用し、原価格が未観測の日は空白。参考円価格で、国内取引所の実売価格は未取得。',
    'Charts use daily observations. Current quotes use the latest observations. ECB rates carry forward on non-publication days, while missing crypto prices remain gaps. Prices in yen are indicative.'), ' ',
    link(t('ECB為替', 'ECB reference rates'), home.fx_source));
  const axis = {start, end:end - 1, compact:true};
  const readers = [];
  for (const row of home.rows) {
    const asset = node('article', null, 'home-quote');
    asset.dataset.symbol = row.symbol;
    const heading = node('header', null, 'home-quote-heading');
    heading.append(node('h3', row.symbol), node('span', names.get(row.symbol) ?? row.symbol),
      link(t('分析', 'Analysis'), '#signals/' + encodeURIComponent(row.symbol) + '/chart'));
    const price = node('div');
    const volume = node('div');
    const timing = node('div');
    asset.append(heading, price);
    const update = () => {
      timing.replaceChildren();
      price.replaceChildren(latestReading(presentQuote(row.symbol, row), 'price', timing));
      volume.replaceChildren(latestReading(presentVolume(row), 'volume', timing));
    };
    readers.push(update);
    if (row.price.length) {
      const title = t('90日の参考円価格', '90-day indicative JPY price');
      asset.append(node('h4', title));
      pricePlot(asset, [{rows:row.price, color:'var(--cyan)'}], {...chartLabels(title, 'JPY', jpy), ...axis,
        date:seconds => day(seconds) + ' UTC'});
    } else asset.append(node('p', t('日足なし', 'No daily prices'), 'market-meta'));
    asset.append(volume);
    const rolling = row.volume_kind === 'rolling' || row.volume_kind === 'provider_rolling';
    if (row.volume.length) {
      const unit = rolling ? 'JPY' : row.symbol;
      const title = rolling ? t('保存した24h出来高', 'Saved rolling 24h turnover') : t('日足出来高', 'Daily volume');
      asset.append(node('h4', title));
      pricePlot(asset, [{rows:row.volume, color:'var(--volume-ink)'}],
        {...chartLabels(title, unit, rolling ? jpy : value => format.format(value) + ' ' + unit),
          ...axis, bars:true, ...(rolling ? {barInterval:21600} : {date:seconds => day(seconds) + ' UTC'})});
    } else asset.append(node('p', t('出来高履歴なし', 'No volume history'), 'market-meta'));
    const provenance = node('details', null, 'home-disclosure');
    provenance.append(node('summary', t('時点・出典', 'Timing and sources')), timing);
    for (const url of new Set([row.price_source, row.volume_source].filter(Boolean))) {
      const source = sources[url];
      provenance.append(link(source ? source.publisher + ' · ' + source.license : t('出典', 'Source'),
        source?.attribution ?? url), ' ');
    }
    if (row.sampled_boundary) provenance.append(node('p', t('BTCはUTC日末15分以内の参考観測。', 'BTC uses a quote within 15 minutes of the UTC close.')),
      link('Data from Alternative.me', row.quote_terms));
    if (rolling) provenance.append(node('p', t('保存した24時間窓は重複します。', 'Saved 24-hour windows overlap.')));
    asset.append(provenance);
    update();
    grid.append(asset);
  }
  return () => readers.forEach(update => update());
}
