import reviewedNews from '../data/reviewed-news.mjs';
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

export function mergeReviewedEdition(raw, now, reviewed=reviewedNews) {
  if(!raw||!Array.isArray(raw.edition))return raw;
  const rows=new Map(raw.edition.map(row=>[row.url,row]));
  const supplements=[];
  const checked=Date.parse(raw.checked_at);
  for(const article of reviewed.articles){
    const published=Date.parse(article.date),reviewedAt=Date.parse(article.reviewed_at),received=Date.parse(article.first_retrieved_at);
    const independent=article.independent_review===true;
    if(!Number.isFinite(published)||published>now||published<now-14*day||!Number.isFinite(reviewedAt)||reviewedAt>now
      ||!Number.isFinite(received)||published>received||received>reviewedAt||!Number.isFinite(checked)
      ||(!independent&&received>checked)||rows.has(article.url))continue;
    if(independent){
      let address;try{address=new URL(article.url);}catch{continue;}
      if(address.protocol!=='https:'||address.username||address.password||article.date.length===10&&article.date_kind!=='date')continue;
    }
    const {feed,...publicArticle}=article;
    publicArticle.symbols=[...publicArticle.symbols].sort();
    publicArticle.credit=null;
    rows.set(article.url,publicArticle);supplements.push(article.url);
  }
  const edition=[...rows.values()].sort((a,b)=>Date.parse(b.date)-Date.parse(a.date)||Number(Boolean(b.priority))-Number(Boolean(a.priority))||
    (a.url<b.url?1:-1)).slice(0,12);
  if(!supplements.length&&raw.editorial_health)return {...raw,edition};
  const snapshot=reviewed.source_snapshot;
  const coverage=reviewed.coverage_snapshot?.checked_at===raw.checked_at?reviewed.coverage_snapshot:null;
  const independent=edition.filter(row=>row.independent_review===true);
  const latestIndependent=independent.map(row=>row.reviewed_at).filter(Boolean).sort().at(-1)??null;
  const original=raw.editorial_health?.unreviewed_timed_candidates_72h ??
    (snapshot.checked_at===raw.checked_at?snapshot.unreviewed_timed_candidates_72h:null);
  const removed=snapshot.checked_at===raw.checked_at?supplements.filter(url=>snapshot.reviewed_candidate_urls.includes(url)).length:0;
  return {...raw,edition,editorial_health:{...raw.editorial_health,...(coverage?{source_observed:coverage.source_observed,source_expected:coverage.source_expected,editorial_source_observed:coverage.editorial_source_observed,editorial_source_expected:coverage.editorial_source_expected,unavailable_sources:coverage.unavailable_sources}:{}),
    latest_editorial_publication:edition[0]?.date??null,independently_reviewed_articles:independent.length,latest_independent_review:latestIndependent,
    unreviewed_timed_candidates_72h:Number.isInteger(original)?Math.max(0,original-removed):null,
    candidate_basis:'Timed source items, including technical logs; not published editorial news',
    supplement_count:supplements.filter(url=>edition.some(r=>r.url===url)).length,
    ...(supplements.length?{reviewed_at:edition.filter(row=>supplements.includes(row.url)).map(row=>row.reviewed_at).filter(Boolean).sort().at(-1)}:{}),source_checked_at:raw.checked_at}};
}

function editorialStatus(health,checked,language) {
  const ja=language==='ja';
  const latest=health?.latest_editorial_publication;
  const stamp=date=>!Number.isFinite(Date.parse(date))?'—':typeof date==='string'&&date.length===10?date:clocks[ja?0:1].format(Date.parse(date))+(ja?' JST':' UTC');
  const candidate=Number.isInteger(health?.unreviewed_timed_candidates_72h)
    ? (ja?'未編集の時刻付き候補（72時間、技術ログ含む）':'Unreviewed timed candidates (72h, including technical logs)')+': '+health.unreviewed_timed_candidates_72h
    : (ja?'未編集候補数は未確認':'Unreviewed candidate count unavailable');
  const overlay=health?.supplement_count ? ' · '+(ja?'公式原文確認済みの編集補足':'Reviewed editorial additions')+': '+health.supplement_count : '';
  const coverage=Number.isInteger(health?.source_expected)&&Number.isInteger(health?.source_observed)?' · '+(ja?'自動収集成功':'Automatic sources retrieved')+': '+health.source_observed+'/'+health.source_expected:'';
  const independent=Number.isInteger(health?.independently_reviewed_articles)&&health.independently_reviewed_articles>0?' · '+(ja?'独立一次情報確認':'Independently reviewed primary sources')+': '+health.independently_reviewed_articles+' ('+stamp(health.latest_independent_review)+')':'';
  return '<p class="research-answer" id="news-editorial-health">'+escape((ja?'自動収集確認':'Automatic collection checked')+': '+stamp(checked)+coverage+' · '+(ja?'掲載記事の最新発表日':'Latest article publication')+': '+stamp(latest)+' · '+candidate+overlay+independent)+'</p>';
}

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
    const publisher=Array.isArray(row.publisher)&&typeof row.publisher[lang]==='string'?' · '+escape(row.publisher[lang]):'';
    const published = date.length === 10 ? date : clocks[lang].format(publishedAt) + (lang ? ' UTC' : ' JST');
    const dateLabel = row.date_kind === 'reported' ? (lang ? 'Reported ' : '報道 ') : (row.date_kind==='date'&&row.independent_review===true?(lang?'Published date (time unconfirmed) ':'発表日（時刻未確認） '):'');
    const review=typeof row.reviewed_at==='string'&&Number.isFinite(Date.parse(row.reviewed_at))&&Date.parse(row.reviewed_at)<=now ? ' · '+(row.independent_review===true?(lang?'Independent review ':'独立確認 '):(lang?'Reviewed ':'編集確認 '))+clocks[lang].format(Date.parse(row.reviewed_at))+(lang?' UTC':' JST') : '';
    items.set(url, {date, html:`<section data-news-date="${date}" data-news-url="${url}"><h2>${escape(row.title[lang])}</h2>
<p>${dateLabel}<time datetime="${date}">${published}</time>${affected} · <a href="${url}">${row.date_kind === 'reported' ? (lang ? 'Data and official sources' : 'データ・公式資料') : label}</a>${publisher}${attribution}${references}${review}</p>
<p>${escape(row.change[lang])} ${escape(row.why[lang])}</p></section>`});
  }
  const fresh = [...items.values()].filter(row => Date.parse(row.date) >= now - 14 * day)
    .sort((a,b) => Date.parse(b.date) - Date.parse(a.date)).slice(0, 12);
  if (!fresh.length) return html;
  return html.replace(section, () => '<!-- news-edition -->' + fresh.map(row => row.html).join('') + '<!-- /news-edition -->')
    .replace(/("dateModified":\s*")[^"]+(")/, (_, start, end) => start + fresh[0].date + end);
}

// Same-origin view of the already-public, repository-owned index. No arbitrary
// upstream address, credential, permission bypass, or new data source.
const INDEX_LIMIT=512*1024;
export async function readPublicIndex(now, fetcher=fetch) {
  async function read(alias) {
    const address=upstream+alias+'/official-news.json';
    // Pages projects predating the 2026-12-22 Worker compatibility date may
    // reject redirect:"error" before sending a request. Manual mode is supported
    // across compatibility dates; reject every redirect rather than following it.
    let response;
    try{
      response=await fetcher(address,{signal:AbortSignal.timeout(5000),redirect:'manual',cf:{cacheTtl:30}});
    }catch(error){
      return {reason:error?.name==='TimeoutError'||error?.name==='AbortError'?'fetch_timeout':
        error?.name==='TypeError'?'fetch_typeerror':'fetch_error'};
    }
    if ([401,403,429].includes(response.status)) return {denied:true,reason:'upstream_'+response.status};
    if(response.redirected||response.status===0||(response.status>=300&&response.status<400))
      return {denied:true,reason:'unexpected_redirect'};
    if (!response.ok) return {reason:'upstream_'+response.status};
    if(!response.body)return {reason:'missing_body'};
    let bytes;
    try{
      const reader=response.body.getReader();
      let size=0; const chunks=[];
      try {
        while(true){
          const {done,value}=await reader.read();
          if(done)break;
          size+=value.byteLength;
          if(size>INDEX_LIMIT){await reader.cancel();return {reason:'oversized_body'};}
          chunks.push(value);
        }
      } finally {reader.releaseLock();}
      bytes=new Uint8Array(size);
      let offset=0;
      for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength;}
    }catch(error){
      return {reason:error?.name==='TimeoutError'||error?.name==='AbortError'?'body_timeout':'body_read_error'};
    }
    let data;
    try{data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));}
    catch{return {reason:'invalid_utf8_or_json'};}
    const checked=Date.parse(data?.checked_at);
    if(data?.version!==1||!data.sources||typeof data.sources!=='object'||Array.isArray(data.sources)
      ||!Array.isArray(data.edition)||data.edition.length>12||!Number.isFinite(checked)||checked>now||checked<now-2*day) return {reason:'invalid_index_or_clock'};
    return {bytes,checked,checked_at:data.checked_at};
  }
  const primary=await read('refs/heads/news-index');
  if(primary.denied)return primary;
  if(primary.bytes&&now-primary.checked<15*60000)return primary;
  const alternate=await read('news-index');
  if(alternate.bytes&&(!primary.bytes||alternate.checked>primary.checked))return alternate;
  return primary.bytes?primary:{reason:primary.reason+';'+(alternate.reason??'unavailable')};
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
  const raw=responses.map(result=>result.value).filter(Boolean).sort((a,b)=>Date.parse(b.checked_at)-Date.parse(a.checked_at))[0];
  return mergeReviewedEdition(raw,now);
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
    const label = row.date_kind === 'reported' ? (ja ? '報道・参照日' : 'Reported') : row.independent_review===true&&row.date_kind==='date'?(ja?'発表日（時刻未確認）':'Published date (time unconfirmed)'):(ja?'公表日':'Published');
    const creditLine = row.credit === credit ? ' · <a href="'+credit+'">Bitminer.io</a>' : '';
    const refs = (Array.isArray(row.references) ? row.references : []).flatMap(ref => {
      try { const address = new URL(ref.url); return address.protocol === 'https:' && !address.username && !address.password && typeof ref.label === 'string' ? ['<a href="'+rssText(address.href)+'">'+rssText(ref.label)+'</a>'] : []; } catch { return []; }
    });
    const reviewLine = typeof row.reviewed_at==='string'&&Number.isFinite(Date.parse(row.reviewed_at))&&Date.parse(row.reviewed_at)<=now ? [(row.independent_review===true?(ja?'独立確認: ':'Independent review: '):(ja?'編集確認: ':'Reviewed: '))+row.reviewed_at] : [];
    const summary = '<p>'+[label + ': ' + date, ...reviewLine, row.change[lang], row.why[lang]].map(rssText).join('</p><p>')+'</p><p><a href="'+rssText(source.href)+'">'+(ja ? '公式資料' : 'Original source')+'</a>'+creditLine+(refs.length ? ' · '+refs.join(' · ') : '')+'</p>';
    const pubDate = date.length > 10 ? '<pubDate>'+new Date(published).toUTCString()+'</pubDate>' : '';
    entries.set(source.href, {published, xml:'<item><title>'+rssText(row.title[lang])+'</title><link>'+escape(home)+'</link><guid isPermaLink="false">'+escape('ci:'+language+':'+source.href)+'</guid>'+pubDate+'<description>'+rssText(summary)+'</description></item>'});
  }
  const items = [...entries.values()].sort((a,b)=>b.published-a.published).slice(0,12).map(x=>x.xml).join('');
  return '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>'+ (ja ? 'Crypto Intelligence｜暗号資産ニュース' : 'Crypto Intelligence | Crypto News') +'</title><link>'+escape(home)+'</link><description>'+ (ja ? '公式発表・一次資料と市場への意味を掲載。' : 'Official announcements, primary sources and market context.') +'</description><language>'+language+'</language><lastBuildDate>'+new Date(checkedAt).toUTCString()+'</lastBuildDate><atom:link href="'+escape(home+'?format=rss')+'" rel="self" type="application/rss+xml"/>'+items+'</channel></rss>';
}

export async function onRequest({request, next}) {
  const url = new URL(request.url);
  if (request.method === 'GET' && url.searchParams.get('format') === 'index') {
    const data=await readPublicIndex(Date.now());
    if(!data?.bytes)return Response.json({state:'unavailable',reason:data?.reason??'unavailable'}, {status:503,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex','X-CI-News-Index-Status':data?.reason??'unavailable'}});
    return new Response(data.bytes,{headers:{'Content-Type':'application/json; charset=utf-8',
      'Cache-Control':'public, max-age=60','X-Robots-Tag':'noindex','X-CI-News-Checked':data.checked_at}});
  }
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
  const html = mergeEdition(page, edition.edition, language, now).replace(/<!-- editorial-health -->(?:[\s\S]*?<!-- \/editorial-health -->)?/,editorialStatus(edition.editorial_health,edition.checked_at,language));
  const headers = new Headers(response.headers);
  for (const name of ['content-length', 'content-encoding', 'etag', 'last-modified']) headers.delete(name);
  headers.set('Cache-Control', 'public, max-age=60');
  headers.set('X-CI-News-Checked', edition.checked_at);
  return new Response(html, {status:200, headers});
}
