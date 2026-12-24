const upstream = 'https://raw.githubusercontent.com/Mike05102/crypto-intelligence/';
const section = /<!-- news-edition -->([\s\S]*?)<!-- \/news-edition -->/;
const credit = 'https://bitminer.io/ledger/enforcement/';
const entities = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#x27;'};
const escape = value => value.replace(/[&<>"']/g, char => entities[char]);
const day = 86400000;
const isoDate = /^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))?$/;
const clocks = [
  new Intl.DateTimeFormat('sv-SE', {dateStyle:'short', timeStyle:'short', timeZone:'Asia/Tokyo'}),
  new Intl.DateTimeFormat('sv-SE', {dateStyle:'short', timeStyle:'short', timeZone:'UTC'}),
];

export function mergeEdition(html, edition, language, now) {
  const block = section.exec(html);
  if (!block) return html;
  const lang = language === 'ja' ? 0 : 1;
  const items = new Map();
  for (const row of edition) {
    const date = row?.date;
    const publishedAt = Date.parse(date);
    if (!isoDate.test(date) || !Number.isFinite(publishedAt) || publishedAt > now || publishedAt < now - 14 * day
        || ![row.title, row.change, row.why].every(pair => Array.isArray(pair) && typeof pair[lang] === 'string')) continue;
    let source;
    try { source = new URL(row.url); } catch { continue; }
    if (source.protocol !== 'https:' || source.username || source.password) continue;
    const url = escape(source.href);
    const label = lang ? 'Original announcement' : '公式発表';
    const attribution = row.credit === credit ? ` · <a href="${credit}">Bitminer.io</a>` : '';
    const references = (Array.isArray(row.references) ? row.references : []).flatMap(reference => {
      if (typeof reference?.label !== 'string') return [];
      let address;
      try { address = new URL(reference.url); } catch { return []; }
      if (address.protocol !== 'https:' || address.username || address.password) return [];
      return [` · <a href="${escape(address.href)}">${escape(reference.label)}</a>`];
    }).join('');
    const symbols = Array.isArray(row.symbols) ? row.symbols.filter(s => typeof s === 'string' && /^[A-Z0-9.-]{1,12}$/.test(s)) : [];
    const affected = symbols.length ? ` · ${symbols.join(' / ')}` : '';
    const published = date.length === 10 ? date : clocks[lang].format(publishedAt) + (lang ? ' UTC' : ' JST');
    const dateLabel = row.date_kind === 'reported' ? (lang ? 'Reported ' : '報道 ') : '';
    items.set(url, {date, html:`<section data-news-date="${date}" data-news-url="${url}"><h2>${escape(row.title[lang])}</h2>
<p>${dateLabel}<time datetime="${date}">${published}</time>${affected} · <a href="${url}">${row.date_kind === 'reported' ? (lang ? 'Data and official sources' : 'データ・公式資料') : label}</a>${attribution}${references}</p>
<p>${escape(row.change[lang])} ${escape(row.why[lang])}</p></section>`});
  }
  const fresh = [...items.values()].filter(row => Date.parse(row.date) >= now - 14 * day)
    .sort((a,b) => Date.parse(b.date) - Date.parse(a.date)).slice(0, 12);
  if (!fresh.length) return html;
  return html.replace(section, () => '<!-- news-edition -->' + fresh.map(row => row.html).join('') + '<!-- /news-edition -->')
    .replace(/("dateModified":\s*")[^"]+(")/, (_, start, end) => start + fresh[0].date + end);
}

async function latestEdition(now) {
  const responses = await Promise.allSettled(['refs/heads/news-index', 'news-index'].map(async alias => {
    const response = await fetch(upstream + alias + '/news-edition.json',
      {signal:AbortSignal.timeout(2500), cf:{cacheTtl:30}});
    if (!response.ok) return null;
    const data = await response.json();
    const checked = Date.parse(data?.checked_at);
    return Number.isFinite(checked) && checked <= now && checked >= now - 2 * day
      && Array.isArray(data.edition) && data.edition.length <= 12 ? data : null;
  }));
  return responses.map(result => result.value).filter(Boolean)
    .sort((a,b) => Date.parse(b.checked_at) - Date.parse(a.checked_at))[0];
}

// Syndicate original dated editorial explanations, not scraped bodies.
const rssText = value => escape(value.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g, ''));
export function rssEdition(edition, checkedAt, language, now) {
  const lang = language === 'ja' ? 0 : 1, ja = lang === 0;
  const home = 'https://crypto-intelligence.pages.dev' + (ja ? '/news/' : '/en/news/');
  const entries = new Map();
  for (const row of edition) {
    const date = row?.date, published = Date.parse(date);
    if (!isoDate.test(date) || !Number.isFinite(published) || published > now || published < now - 14 * day
        || ![row.title, row.change, row.why].every(pair => Array.isArray(pair) && typeof pair[lang] === 'string' && pair[lang].trim())) continue;
    let source; try { source = new URL(row.url); } catch { continue; }
    if (source.protocol !== 'https:' || source.username || source.password) continue;
    const label = row.date_kind === 'reported' ? (ja ? '報道・参照日' : 'Reported') : (ja ? '公表日' : 'Published');
    const creditLine = row.credit === credit ? ' · <a href="'+credit+'">Bitminer.io</a>' : '';
    const refs = (Array.isArray(row.references) ? row.references : []).flatMap(ref => {
      try { const address = new URL(ref.url); return address.protocol === 'https:' && !address.username && !address.password && typeof ref.label === 'string' ? ['<a href="'+rssText(address.href)+'">'+rssText(ref.label)+'</a>'] : []; } catch { return []; }
    });
    const summary = '<p>'+[label + ': ' + date, row.change[lang], row.why[lang]].map(rssText).join('</p><p>')+'</p><p><a href="'+rssText(source.href)+'">'+(ja ? '公式資料' : 'Original source')+'</a>'+creditLine+(refs.length ? ' · '+refs.join(' · ') : '')+'</p>';
    const pubDate = date.length > 10 ? '<pubDate>'+new Date(published).toUTCString()+'</pubDate>' : '';
    entries.set(source.href, {published, xml:'<item><title>'+rssText(row.title[lang])+'</title><link>'+escape(home)+'</link><guid isPermaLink="false">'+escape('ci:'+language+':'+source.href)+'</guid>'+pubDate+'<description>'+rssText(summary)+'</description></item>'});
  }
  const items = [...entries.values()].sort((a,b)=>b.published-a.published).slice(0,12).map(x=>x.xml).join('');
  return '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>'+ (ja ? 'Crypto Intelligence｜暗号資産ニュース' : 'Crypto Intelligence | Crypto News') +'</title><link>'+escape(home)+'</link><description>'+ (ja ? '公式発表・一次資料と市場への意味を掲載。' : 'Official announcements, primary sources and market context.') +'</description><language>'+language+'</language><lastBuildDate>'+new Date(checkedAt).toUTCString()+'</lastBuildDate><atom:link href="'+escape(home+'?format=rss')+'" rel="self" type="application/rss+xml"/>'+items+'</channel></rss>';
}

export async function onRequest({request, next}) {
  const url = new URL(request.url);
  if (request.method === 'GET' && url.searchParams.get('format') === 'rss') {
    const now = Date.now(), edition = await latestEdition(now);
    if (!edition) return new Response('News feed temporarily unavailable', {status:503,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex'}});
    const language = url.pathname.startsWith('/en/') ? 'en' : 'ja';
    return new Response(rssEdition(edition.edition, edition.checked_at, language, now), {status:200,headers:{'Content-Type':'application/rss+xml; charset=utf-8','Cache-Control':'public, max-age=60','X-Robots-Tag':'noindex','X-CI-News-Checked':edition.checked_at}});
  }
  if (request.method === 'GET' && url.searchParams.get('format') === 'edition') {
    const edition = await latestEdition(Date.now());
    return Response.json(edition ?? {}, {status:edition ? 200 : 503, headers:{
      'Cache-Control':edition ? 'public, max-age=60' : 'no-store',
      'X-Robots-Tag':'noindex', ...(edition ? {'X-CI-News-Checked':edition.checked_at} : {}),
    }});
  }
  const response = await next();
  if (request.method !== 'GET' || response.status !== 200 || !response.headers.get('Content-Type')?.startsWith('text/html')) return response;
  const now = Date.now();
  const edition = await latestEdition(now);
  if (!edition) return response;
  const page = await response.clone().text();
  const language = url.pathname.startsWith('/en/') ? 'en' : 'ja';
  const html = mergeEdition(page, edition.edition, language, now);
  const headers = new Headers(response.headers);
  for (const name of ['content-length', 'content-encoding', 'etag', 'last-modified']) headers.delete(name);
  headers.set('Cache-Control', 'public, max-age=60');
  headers.set('X-CI-News-Checked', edition.checked_at);
  return new Response(html, {status:200, headers});
}
