import {marketBreadth} from './market-gainers.mjs';
import {marketAccessEvidence,retailSpotSymbols} from './market-access.mjs';
import {marketSearchSymbols,normalizeMarketQuery} from './market-search.mjs';

export function rankedChangeSymbols(tickers,eligible,now,mode) {
  const sample=marketBreadth(tickers,eligible,now);
  if(!sample)return null;
  if(mode==='down')return sample.ranked;
  if(mode==='up')return [...sample.ranked].sort(([a,x],[b,y])=>y-x||(a<b?-1:a>b?1:0));
  return null;
}

export function alignedPeriodRanking(data,mode) {
  const match=/^(7|30)(up|down)$/.exec(mode);
  if(!match||data?.version!==1||data.currency!=='USD'||data.source!=='https://cryptokeyhole.com/data-access/'||
     !Number.isFinite(Date.parse(data.end))||!Array.isArray(data.rows))return null;
  const key='days'+match[1],direction=match[2]==='up'?-1:1;
  const seen=new Set();
  const rows=[];
  for(const row of data.rows) {
    if(typeof row.symbol!=='string'||seen.has(row.symbol)||!Number.isFinite(row[key]))return null;
    seen.add(row.symbol);rows.push([row.symbol,row[key]]);
  }
  return {days:match[1],ascending:direction===1,end:data.end,eligible:data.eligible,
    ranked:rows.sort(([a,x],[b,y])=>direction*(x-y)||(a<b?-1:a>b?1:0))};
}

export function marketCapCoverage(rows,now) {
  const total=rows.length;
  const measured=rows.filter(row=>row.cap && Number.isFinite(row.cap.amount_usd)&&row.cap.amount_usd>0);
  const ticker=measured.filter(row=>row.capKind==='ticker');
  const recent=ticker.filter(row=>{
    const age=now-Date.parse(row.cap.time);
    return Number.isFinite(age)&&age>=0&&age<=3600000;
  }).length;
  return {total,measured:measured.length,recent,older:ticker.length-recent,other:measured.length-ticker.length,missing:total-measured.length};
}

export function mountMarketTable(ui, readTickers) {
  const {node, link, t, names, symbols, market, presentQuote, newer, yenAt, $} = ui;
  const locale = t('ja-JP', 'en-US');
  const clock = new Intl.DateTimeFormat(locale, {
    month:'numeric', day:'numeric', hour:'2-digit', minute:'2-digit', hourCycle:'h23', timeZone:'Asia/Tokyo',
  });
  const day = new Intl.DateTimeFormat(locale, {month:'numeric', day:'numeric', timeZone:'Asia/Tokyo'});
  const quoteFormat = new Intl.NumberFormat(locale, {maximumSignificantDigits:6});
  const capFormat = new Intl.NumberFormat(locale, {notation:'compact', maximumSignificantDigits:4});
  const percent = new Intl.NumberFormat(locale, {style:'percent', signDisplay:'exceptZero', maximumFractionDigits:2});
  const host = $('market-table');
  const expand = $('market-expand');
  const controls=$('market-order-controls'),order=$('market-order'),status=$('market-order-status');
  const searchControls=$('market-search-controls'),search=$('market-search'),clear=$('market-search-clear'),searchStatus=$('market-search-status');
  search.placeholder=t('例：BTC、リップル、ソラナ','e.g. BTC, XRP, Solana');
  const searchNames=Object.fromEntries(symbols.map(symbol=>[symbol,[names.get(symbol)??symbol,...(market.asset_search_names?.[symbol]??[])]]));


  const table = node('table');
  const headings = [t('銘柄', 'Asset'), t('時価総額', 'Market cap'), t('参考価格 円', 'Price JPY'), t('24h騰落', '24h change')];
  table.setAttribute('aria-label', t('市場一覧・時価総額降順', 'Market overview, ordered by market cap'));
  const header = table.createTHead().insertRow();
  for (const title of headings) {
    const th = node('th', title);
    th.scope = 'col';
    if (header.cells.length === 1) th.setAttribute('aria-sort', 'descending');
    header.append(th);
  }
  const body = table.createTBody();
  let expanded = false;
  function measure(cell, text, when, stale, estimated = false) {
    if (!text || !when) {
      cell.textContent = '—';
      return;
    }
    const time = new Date(when);
    if (!Number.isFinite(time.valueOf())) {
      cell.textContent = '—';
      return;
    }
    const style = cell.cellIndex === 1 ? day : clock;
    const stamp = node('time', style.format(time));
    stamp.dateTime = time.toISOString();
    stamp.title = clock.format(time) + ' JST';
    cell.append(node('span', (estimated ? t('約 ', '≈ ') : '') + text, 'market-value'), stamp);
    if (stale) cell.append(node('small', t('更新遅れ', 'Delayed'), 'market-stale'));
  }

  function render() {
    const tickers = readTickers();
    const now = Date.now();
    const eligible=retailSpotSymbols(market.registry.venue_notices??[],now);
    const commonYen = yenAt(1, new Date(now));
    let rows = symbols.map(symbol => {
      const ticker = tickers[symbol];
      const marketCap = market.market_caps?.[symbol];
      // FET's archive is an Ethereum-holdings proxy with a different scope.
      const historical = symbol !== 'FET' && marketCap?.amount_usd > 0 ? marketCap : null;
      const reported = ticker?.cap_usd > 0 ? {amount_usd:ticker.cap_usd,time:ticker.time} : null;
      const cap = reported && (!historical || Date.parse(reported.time) >= Date.parse(historical.time)) ? reported : historical;
      return {symbol, ticker, cap, capKind: cap===reported && cap ? "ticker" : cap ? "other" : "missing", quote:newer([ticker,presentQuote(symbol, market.home_market?.rows.find(row => row.symbol === symbol))])};
    }).sort((a,b) => (b.cap?.amount_usd ?? 0) - (a.cap?.amount_usd ?? 0) || a.symbol.localeCompare(b.symbol));
    const mode=order.value;
    const periodMode=/^(7|30)(up|down)$/.test(mode);
    const period=alignedPeriodRanking(market.aligned_return_periods,mode);
    header.cells[3].textContent=periodMode ? (mode.startsWith('30')?'30':'7')+t('日確定USD','d closed USD') : t('24h騰落','24h change');
    if(periodMode){
      const map=new Map(rows.map(row=>[row.symbol,row]));
      rows=(period?.ranked??[]).flatMap(([symbol,change])=>map.has(symbol)?[{...map.get(symbol),rankChange:change}]:[]);
      status.textContent=rows.length
        ? t('確定日足USD・同一61日要件 ','Closed daily USD, same 61-close cohort: ')+rows.length+'/'+period.eligible+t(' 銘柄 · 共通終点 ',' assets · common end ')+
          clock.format(new Date(period.end))+' JST · CryptoKeyhole'+t('（現在からの騰落ではない）',' (not rolling live returns)')
        : t('同一61日終値の適格データが未取得です。','No eligible aligned daily-close cohort.');
      table.setAttribute('aria-label',(mode.startsWith('30')?'30':'7')+t('日確定USD騰落率','-day closed USD returns')+
        (mode.endsWith('up')?t(' 高い順',' high to low'):t(' 低い順',' low to high')));
      header.cells[1].removeAttribute('aria-sort');header.cells[3].setAttribute('aria-sort',mode.endsWith('up')?'descending':'ascending');
    }else if(mode==='up'||mode==='down'){
      const comparable=rankedChangeSymbols(tickers,eligible,now,mode);
      const map=new Map(rows.map(row=>[row.symbol,row]));
      rows=(comparable??[]).flatMap(([symbol,change])=>map.has(symbol)?[{...map.get(symbol),rankChange:change}]:[]);
      status.textContent=rows.length
        ? t('同じ提供元・同時点のUSD 24h騰落 ', 'Comparable USD 24h returns: ')+rows.length+'/'+eligible.size+t(' 銘柄（未取得は除外）',' assets (missing excluded)')
        : t('同時点の適格USD騰落が未取得です。','Comparable USD returns are unavailable.');
      table.setAttribute('aria-label',mode==='up'?t('24時間騰落率の高い順','24h change high to low'):t('24時間騰落率の低い順','24h change low to high'));
      header.cells[1].removeAttribute('aria-sort');header.cells[3].setAttribute('aria-sort',mode==='up'?'descending':'ascending');
    }else{
      const coverage=marketCapCoverage(rows,now);
      status.textContent=t('全候補 '+coverage.total+'銘柄中、時価総額参考値 '+coverage.measured+'件（ticker観測1h以内 '+coverage.recent+'・以前・時刻不明のticker '+coverage.older+'・その他の観測 '+coverage.other+'）、未取得 '+coverage.missing+'件。異時点・異系列を含む参考順。未取得は末尾。世界全体の順位ではありません。',
       coverage.measured+'/'+coverage.total+' candidates with a reference market cap (ticker ≤1h '+coverage.recent+', older/unknown-time ticker '+coverage.older+', other observations '+coverage.other+'); '+coverage.missing+' missing. Mixed observation times/sources, missing last. Not a global ranking.');
      table.setAttribute('aria-label',t('市場一覧・時価総額降順','Market overview, ordered by market cap'));
      header.cells[3].removeAttribute('aria-sort');header.cells[1].setAttribute('aria-sort','descending');
    }
    const selected=marketSearchSymbols(symbols,searchNames,search.value);
    if (selected) {
      rows=rows.filter(row=>selected.has(row.symbol));
      searchStatus.textContent=t('検索結果 ','Matches: ')+rows.length+'/'+selected.size+t(' 銘柄（現在の表示順）',' assets in this view')+
        (selected.size===0?t('。銘柄名・記号を確認してください。','. Check name or ticker.'):
          rows.length===0&&mode!=='cap'?(periodMode?t('。この確定期間の適格日足が未取得です。時価総額順で候補を確認できます。','. No eligible daily closes for this period. Switch to market cap to view candidates.'):t('。同時点騰落が未取得です。時価総額順で候補を確認できます。','. No eligible return. Switch to market cap to view candidates.')):'');
    } else {
      searchStatus.textContent = t('全候補から銘柄名・記号で検索できます。','Search all candidates by name or ticker.');
    }
    clear.hidden=!normalizeMarketQuery(search.value);
    table.dataset.order=mode;
    body.replaceChildren();
    for (const {symbol, ticker, cap, quote,rankChange} of expanded ? rows : rows.slice(0,10)) {
      const row = body.insertRow();
      row.dataset.symbol = symbol;
      if(Number.isFinite(rankChange))row.dataset.rankChange=rankChange;
      if (cap) row.dataset.capUsd = cap.amount_usd;
      const name = node('th');
      name.scope = 'row';
      name.append(link(symbol, '#signals/' + encodeURIComponent(symbol) + '/chart'), node('small', names.get(symbol) ?? symbol));
      const access=marketAccessEvidence(market.registry,symbol,now);
      const base=t('/','/en/');
      const target=access.reported ? base+'assets/'+encodeURIComponent(symbol.toLowerCase())+'/#access-evidence' : base+'japan-crypto-listings/#assets-in-japan';
      const accessLabel=access.count ? t('資料 '+access.count+'社',access.count+' venues documented') : t('資料未確認','Evidence missing');
      const evidence=link(accessLabel+(access.warning?t(' · 停止等',' · notices'):''),target);
      evidence.className='market-access-link';
      evidence.dataset.count=String(access.count);
      evidence.dataset.warning=String(access.warning);
      evidence.setAttribute('aria-label',symbol+' '+t('国内取扱・個人口座資料、届出照合：','Japan spot and individual-account evidence, register matched: ')+accessLabel+
        (access.warning?t('、停止・予定の告知あり',', suspension or cutoff notices'):''));
      name.append(evidence);
      row.append(name);
      measure(row.insertCell(), cap && ((commonYen ? '¥' : '$') + capFormat.format(cap.amount_usd * (commonYen || 1))),
        cap?.time, now - Date.parse(cap?.time) > 36 * 3600000, cap?.estimated);
      measure(row.insertCell(), quote && '¥' + quoteFormat.format(quote.value), quote?.time,
        now - Date.parse(quote?.time) > 3600000);
      const change = row.insertCell();
      if(periodMode && Number.isFinite(rankChange) && period){
        change.dataset.direction=rankChange>0?'up':rankChange<0?'down':'flat';
        measure(change,percent.format(rankChange),period.end,false);
      }else if (Number.isFinite(ticker?.change_24h)) {
        change.dataset.direction = ticker.change_24h > 0 ? 'up' : ticker.change_24h < 0 ? 'down' : 'flat';
        measure(change, percent.format(ticker.change_24h), ticker.time, now - Date.parse(ticker.time) > 3600000);
      } else change.textContent = '—';
    }
    expand.textContent = expanded ? t('上位10銘柄に戻す', 'Show top 10') :
      t('全', 'Show all ') + rows.length + t('銘柄を表示', ' assets');
    expand.setAttribute('aria-expanded', String(expanded));
    expand.hidden = rows.length <= 10;
  }
  expand.addEventListener('click', () => {
    expanded = !expanded;
    render();
    if (!expanded) host.scrollIntoView({block:'nearest'});
  });
  order.addEventListener('change',()=>{expanded=false;render();});
  search.addEventListener('input',()=>{expanded=false;render();});
  clear.addEventListener('click',()=>{search.value='';expanded=false;render();search.focus();});
  // Keep the dated static observation table if rendering fails.
  render();
  host.replaceChildren(table);
  controls.hidden=false;
  searchControls.hidden=false;
  return render;
}
