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
  // Keep the last verified cards while mobile/remote requests are unavailable.
  if (!ranked.length && list.querySelector('a[data-asset]')) {
    const times = [...list.querySelectorAll('time')].map(el=>el.dateTime).filter(Boolean).sort();
    if (times.length) note.textContent = t('保存観測 · ', 'Saved observation · ') + date(times.at(-1));
    return false;
  }
  if (ranked.length) delete list.dataset.savedRank;
  const status = loading ? t('最新の24時間騰落率を確認中です。', 'Checking the latest 24-hour returns.') : ranked.length ?
    t('USD建て · ', 'USD returns · ') + date(ranked[0][1].time) :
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

// Cross-section of the same USD 24h index. Never call with a top-three feed.
export function marketBreadth(tickers, eligible, now = Date.now()) {
  const rows = Object.entries(tickers ?? {}).flatMap(([symbol, row]) => {
    const observed = Date.parse(row?.time), retrieved = Date.parse(row?.retrieved_at);
    const change = row?.change_24h;
    return eligible.has(symbol) && row?.source_url === GAINERS_SOURCE
      && Number.isFinite(change) && change >= -1 && now - ONE_HOUR <= observed
      && observed <= retrieved && retrieved <= now ? [{symbol,change,observed}] : [];
  });
  if (!rows.length) return null;
  const end = Math.max(...rows.map(row => row.observed));
  const comparable = rows.filter(row => end - 600000 <= row.observed);
  if (comparable.length < 10) return null;
  const changes = comparable.map(row => row.change).sort((a,b) => a-b);
  const count = changes.length, middle = Math.floor(count / 2);
  const median = count % 2 ? changes[middle] : (changes[middle-1] + changes[middle]) / 2;
  const btc = comparable.find(row => row.symbol === 'BTC')?.change ?? null;
  const up = changes.filter(change => change > .0001).length;
  const down = changes.filter(change => change < -.0001).length;
  return {eligible:eligible.size,count,up,down,flat:count-up-down,median,btc,
    btc_delta:btc === null ? null : (btc-median)*100,
    ranked:comparable.map(r=>[r.symbol,r.change]).sort(([a,x],[b,y])=>x-y||(a<b?-1:a>b?1:0)),
    winners:comparable.filter(r=>r.change>.0001).sort((a,b)=>b.change-a.change||(a.symbol<b.symbol?-1:a.symbol>b.symbol?1:0)).slice(0,3).map(r=>[r.symbol,r.change]),
    losers:comparable.filter(r=>r.change<-.0001).sort((a,b)=>a.change-b.change||(a.symbol<b.symbol?-1:a.symbol>b.symbol?1:0)).slice(0,3).map(r=>[r.symbol,r.change]),
    start:Math.min(...comparable.map(row => row.observed)),end};
}

export function renderMarketBreadth(host, sample, ja, fresh = false) {
  if (!host || !sample) return;
  const node = (tag,text) => { const item = document.createElement(tag); item.textContent = text; return item; };
  const signed = number => (number >= 0 ? '+' : '') + number.toFixed(2);
  const stamp = value => new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tokyo',
    year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(value) + ' JST';
  const coverage = node('p',ja
    ? '国内で個人口座の現物取扱資料を確認した' + sample.eligible + '銘柄のうち、同一データ元で' + sample.count + '銘柄を集計。'
    : sample.count + ' of ' + sample.eligible + ' assets with documented individual-account spot access in Japan measured from one provider.');
  coverage.id = 'breadth-coverage'; coverage.className = 'market-meta';
  coverage.dataset.eligible=sample.eligible; coverage.dataset.measured=sample.count;
  const stats = node('dl',''); stats.className = 'breadth-stats';
  for (const [key,label,n] of [['up',ja?'上昇':'Up',sample.up],['flat',ja?'横ばい±0.01%':'Flat ±0.01%',sample.flat],
                               ['down',ja?'下落':'Down',sample.down]]) {
    const group = node('div',''); group.dataset.breadthGroup = key; group.dataset.count=n;
    const amount = node('dd',n + (ja?'銘柄':' assets')+' ');
    amount.append(node('small',(100*n/sample.count).toFixed(1)+'%'));
    group.append(node('dt',label),amount); stats.append(group);
  }
  const compare = node('p',''); compare.id = 'breadth-comparison';
  compare.append(node('strong',(ja?'中央値 ':'Median ') + signed(sample.median*100)+'%'),' · ',
    sample.btc === null ? (ja?'BTCの同時点データ未確認':'No comparable BTC observation')
      : 'BTC '+signed(sample.btc*100)+'% · '+(ja?'BTC − 中央値 ':'BTC minus median ')+signed(sample.btc_delta)+(ja?' ポイント':' pp'));
  const time = node('p',fresh ? (ja?'観測時刻 · ':'Observed · ') : (ja?'集計時の保存済スナップショット · ':'Saved calculation snapshot · ')); time.id='breadth-time'; time.className='market-meta';
  for (const [i,when] of [sample.start,sample.end].entries()) {
    if (i) time.append(' – ');
    const elem = node('time',stamp(when)); elem.dateTime=new Date(when).toISOString(); time.append(elem);
  }
  const note = node('p',ja
    ? '各銘柄の米ドル建て24時間変化率（騰落率）の中央値。横ばいは±0.01%以内。観測時刻は最新値から10分以内、集計時の1時間以内のものに限定。対象は全世界の市場ではなく、確認対象銘柄の部分集合です。値動きの原因を示すものではありません。 '
    : 'Median of individual USD 24-hour returns. Flat: within ±0.01%. Observations are within ten minutes of the newest and at most one hour old at calculation. This is a subset, not the global market or evidence of causation. ');
  note.className='market-meta';
  const source = node('a','Data from Alternative.me'); source.href='https://alternative.me/crypto/api/'; time.append(' · ',source);
  const method = node('details',''); method.className='home-disclosure';
  method.append(node('summary',ja?'集計条件':'Method'),note);
  function leaders(kind,rows,label,none){
    const panel=node('p','');panel.id='breadth-'+kind+'s';panel.setAttribute('data-'+kind+'-count',String(rows.length));
    panel.append(node('strong',label),' · ');
    if(!rows.length)panel.append(none);
    for(const [i,[symbol,change]] of rows.entries()){
      if(i)panel.append(' · ');
      const a=node('a',symbol+' '+signed(change*100)+'%');a.setAttribute('data-breadth-'+kind,symbol);a.dataset.change=change;
      a.href=(ja?'/':'/en/')+'assets/'+encodeURIComponent(symbol.toLowerCase())+'/';panel.append(a);
    }
    return panel;
  }
  const winners=leaders('winner',sample.winners,ja?'24時間値上がり上位3（同じ集計対象）':'Top 3 24h gains in this measured subset',ja?'該当なし':'No qualifying gains');
  const losers=leaders('loser',sample.losers,ja?'24時間値下がり上位3（同じ集計対象）':'Top 3 24h declines in this measured subset',ja?'該当なし':'No qualifying declines');
  if(!fresh && Date.now()-sample.end>ONE_HOUR)time.append(' · ',node('span',ja?'更新待ち（保存時点の値）':'Awaiting update (saved snapshot)'));
  host.replaceChildren(coverage,stats,compare,winners,losers,time,method);
}

// Keep the first-screen overview tied to the exact full breadth sample.
// Never substitute the opening TOP3 feed or imply an unmeasured asset is flat.
export function renderMarketPulse(host,sample,ja,fresh=false) {
  if(!host||!sample)return;
  const node=(tag,text='')=>{const el=document.createElement(tag);el.textContent=text;return el;};
  const link=(text,url)=>{const el=node('a',text);el.href=url;return el;};
  const signed=v=>(v>=0?'+':'')+(v*100).toFixed(2)+'%';
  const heading=node('p');heading.className='pulse-heading';heading.append(node('strong',ja?'24時間の市場動向（USD）':'24h market direction (USD)'),' · ',link(ja?'詳細':'Details','#market-breadth'));
  const counts=node('p');counts.className='pulse-counts';
  for(const [key,label,n] of [['up',ja?'上昇':'Up',sample.up],['down',ja?'下落':'Down',sample.down],['flat',ja?'横ばい':'Flat',sample.flat],['missing',ja?'同条件未集計':'Not measured',sample.eligible-sample.count]]){
    const item=node('span',label+' ');item.className='pulse-'+key;item.setAttribute('data-pulse-'+key,String(n));item.append(node('strong',String(n)));counts.append(item);
  }
  const leaders=node('p');leaders.className='pulse-leaders';
  for(const [key,label,none] of [['winners',ja?'上昇首位':'Top gain',ja?'対象内の上昇なし':'No gains in sample'],['losers',ja?'下落首位':'Top decline',ja?'対象内の下落なし':'No declines in sample']]){
    const leader=sample[key][0];const item=node('span',leader?label+' ':none);
    if(leader){const [symbol,change]=leader,a=link(symbol+' '+signed(change),(ja?'/':'/en/')+'assets/'+encodeURIComponent(symbol.toLowerCase())+'/');a.setAttribute('data-pulse-'+key,symbol);item.append(a);}
    leaders.append(item);
  }
  leaders.append(node('span',sample.btc===null?(ja?'BTC 同時点未確認':'BTC not comparable'):'BTC '+signed(sample.btc)));
  const time=node('p',(ja?'同条件で比較できた':'Comparable sample: ')+sample.count+'/'+sample.eligible+(ja?'銘柄':' assets')+' · '+(fresh?(ja?'観測時点':'Observed'):(ja?'保存時点':'Saved observation'))+' ');
  time.className='market-meta pulse-time';
  const clock=node('time',new Intl.DateTimeFormat(ja?'sv-SE':'en-GB',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(sample.end)+' JST');clock.dateTime=new Date(sample.end).toISOString();time.append(clock,' · ',link('Alternative.me','https://alternative.me/crypto/api/'));
  const meaning=node('p',ja?'上位銘柄だけでは市場全体を判断できない。':'Top gainers alone do not describe the market.');meaning.className='market-meta pulse-meaning';
  host.dataset.state=fresh?'observed':'saved';host.dataset.measured=sample.count;host.dataset.eligible=sample.eligible;
  host.replaceChildren(heading,counts,leaders,time,meaning);
}
