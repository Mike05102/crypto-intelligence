const ONE_HOUR = 3600000;
export const GAINERS_SOURCE = 'https://api.alternative.me/v2/ticker/?limit=0';
export const GAINER_PORTRAIT_SIZES = '(max-width: 580px) calc((92vw - 3.4rem) / 3), 144px';

export function gainerPortraitSrcset(file) {
  return '/art/compact/' + file + ' 320w, /art/' + file + ' 512w';
}

export function directMarketTickers(payload, slugs, now = Date.now()) {
  if (payload?.metadata?.error !== null || !payload.data || Array.isArray(payload.data) ||
      typeof payload.data !== 'object') return {};
  const counts = new Map();
  for (const row of Object.values(payload.data)) {
    if (typeof row?.symbol === 'string') counts.set(row.symbol, (counts.get(row.symbol) ?? 0) + 1);
  }
  const result = {};
  for (const [id, row] of Object.entries(payload.data)) {
    const symbol = row?.symbol;
    if (!Object.hasOwn(slugs, symbol) || counts.get(symbol) !== 1 || row.website_slug !== slugs[symbol] ||
        !Number.isSafeInteger(row.id) || String(row.id) !== id || !Number.isSafeInteger(row.last_updated)) continue;
    const observed = row.last_updated * 1000;
    const usd = row.quotes?.USD;
    const change = usd?.percentage_change_24h;
    if (observed < now - ONE_HOUR || observed > now || !Number.isFinite(usd?.price) || usd.price <= 0 ||
        !Number.isFinite(change) || change < -100 || change !== usd.percent_change_24h) continue;
    result[symbol] = {time:new Date(observed).toISOString(), retrieved_at:new Date(now).toISOString(),
      source_url:GAINERS_SOURCE, change_24h:change / 100, name:typeof row.name === 'string' ? row.name : symbol};
  }
  return result;
}

export async function requestDirectTickers(slugs) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 6000);
  try {
    const response = await fetch(GAINERS_SOURCE, {signal:controller.signal, credentials:'omit',
      referrerPolicy:'no-referrer'});
    return response.ok ? directMarketTickers(await response.json(), slugs) : {};
  } catch {
    return {};
  } finally {
    clearTimeout(timeout);
  }
}

export function rankGainers(tickers, eligible, now = Date.now()) {
  return Object.entries(tickers).filter(([symbol, quote]) => {
    const observed = Date.parse(quote.time);
    const retrieved = Date.parse(quote.retrieved_at);
    return eligible.has(symbol) && quote.source_url === GAINERS_SOURCE &&
      Number.isFinite(quote.change_24h) && quote.change_24h > 0 &&
      now - ONE_HOUR <= observed && observed <= retrieved && retrieved <= now;
  }).sort(([a,x],[b,y]) => y.change_24h - x.change_24h || (a < b ? -1 : 1)).slice(0,3);
}

export function hourlyPostTickers(post, eligible, now = Date.now()) {
  const tickers = {};
  const names = new Map();
  const generated = Date.parse(post?.generated_at);
  if (post?.version !== 1 || !Array.isArray(post.items) || post.items.length > 3 ||
      !Number.isFinite(generated) || generated > now) return {tickers, names};
  for (const row of post.items) {
    const symbol = row?.symbol;
    if (!eligible.has(symbol) || row.source !== GAINERS_SOURCE ||
        !(Date.parse(row.expires_at) > now) || !(Date.parse(row.retrieved_at) <= generated)) continue;
    tickers[symbol] = {time:row.observed_at, retrieved_at:row.retrieved_at, source_url:row.source,
      change_24h:row.change_24h, name:row.name?.en ?? symbol};
    names.set(symbol, row.name?.ja ?? symbol);
  }
  return {tickers:Object.fromEntries(rankGainers(tickers, eligible, now)), names};
}

export function renderGainers(ranked, loading, {node, $, t, link, date, names, makePortrait}) {
  const list = $('gainers-list');
  const note = $('gainers-note');
  const status = loading ? t('最新の24時間騰落率を確認中です。', 'Checking the latest 24-hour returns.') : ranked.length ?
    t('国内現物・USD建て', 'Domestic spot access · USD returns') :
    t('直近1時間に表示できる上昇銘柄はありません。', 'No eligible gainers with observations in the past hour.');
  if (note.textContent !== status) note.textContent = status;
  const signature = JSON.stringify(ranked.map(([symbol, quote]) => [symbol, Date.parse(quote.time), quote.change_24h]));
  if (list.dataset.signature === signature) return false;
  list.dataset.signature = signature;
  const percent = new Intl.NumberFormat(document.documentElement.lang,
    {style:'percent',signDisplay:'exceptZero',maximumFractionDigits:2});
  list.replaceChildren(...Array.from({length:3}, (_, i) => {
    const rank = node('span', '#' + (i + 1), 'gainer-rank');
    rank.dataset.place = String(i + 1);
    if (!ranked[i]) {
      const placeholder = node('div', null, 'gainer-missing');
      placeholder.append(rank, node('span', '—', 'gainer-change'),
        node('span', t('適格データ待ち', 'Awaiting data'), 'gainer-name'));
      return placeholder;
    }
    const [symbol, quote] = ranked[i];
    const card = link('', '#signals/' + encodeURIComponent(symbol) + '/chart');
    card.dataset.asset = symbol;
    card.dataset.change = quote.change_24h;
    const move = node('strong', percent.format(quote.change_24h), 'gainer-change');
    const clock = node('time', date(quote.time));
    clock.dateTime = quote.time;
    clock.title = t('取得 ', 'Retrieved ') + date(quote.retrieved_at);
    const portrait = makePortrait(symbol, i < 2 ? 'eager' : 'lazy', true);
    card.append(rank, move, node('strong', symbol, 'gainer-ticker'),
      node('span', t(names.get(symbol) ?? symbol, quote.name ?? names.get(symbol) ?? symbol), 'gainer-name'));
    if (portrait) card.append(portrait);
    card.append(clock);
    return card;
  }));
  return true;
}
