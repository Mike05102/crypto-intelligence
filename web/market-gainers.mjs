const ONE_HOUR = 3600000;
const PROVIDER = 'https://api.alternative.me/v2/ticker/?limit=0';

export function rankGainers(tickers, eligible, now = Date.now()) {
  return Object.entries(tickers).filter(([symbol, quote]) => {
    const observed = Date.parse(quote.time);
    const retrieved = Date.parse(quote.retrieved_at);
    return eligible.has(symbol) && quote.source_url === PROVIDER &&
      Number.isFinite(quote.change_24h) && quote.change_24h >= -1 &&
      now - ONE_HOUR <= observed && observed <= retrieved && retrieved <= now;
  }).sort(([a,x],[b,y]) => y.change_24h - x.change_24h || (a < b ? -1 : 1)).slice(0,3);
}

export function renderGainers(tickers, eligible, {node, $, t, link, date, names, makePortrait}) {
  const ranked = rankGainers(tickers, eligible);
  const list = $('gainers-list');
  const positive = ranked.length === 3 && ranked.every(([, quote]) => quote.change_24h > 0);
  $('gainers-title').textContent = positive ? t('24時間上昇率 TOP3', 'Top 3 24-hour gainers') :
    t('24時間騰落率上位', 'Top 24-hour movers');
  $('gainers-note').textContent = ranked.length ?
    t('国内現物の取扱確認済み · USD建て24時間騰落率 · 取得時刻 JST',
      'Documented domestic spot access · 24-hour change in USD · Retrieval time JST') :
    t('過去1時間に取得した適格な24時間騰落率はありません。', 'No eligible 24-hour returns received in the past hour.');
  if (list.dataset.signature === JSON.stringify(ranked)) return;
  list.dataset.signature = JSON.stringify(ranked);
  const percent = new Intl.NumberFormat(document.documentElement.lang,
    {style:'percent',signDisplay:'exceptZero',maximumFractionDigits:2});
  list.replaceChildren(...ranked.map(([symbol, quote], i) => {
    const card = link('', '#signals/' + encodeURIComponent(symbol) + '/chart');
    card.dataset.asset = symbol;
    card.dataset.change = quote.change_24h;
    const rank = node('span', '#' + (i + 1), 'gainer-rank');
    const move = node('strong', percent.format(quote.change_24h), 'gainer-change');
    move.dataset.direction = quote.change_24h > 0 ? 'up' : quote.change_24h < 0 ? 'down' : 'flat';
    const clock = node('time', date(quote.retrieved_at));
    clock.dateTime = quote.retrieved_at;
    clock.title = t('観測 ', 'Observed ') + date(quote.time);
    const portrait = makePortrait(symbol);
    card.append(rank, move, node('strong', symbol, 'gainer-ticker'), node('span', names.get(symbol) ?? symbol, 'gainer-name'));
    if (portrait) card.append(portrait);
    card.append(clock);
    return card;
  }));
}
