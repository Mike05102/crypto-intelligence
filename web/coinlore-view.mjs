// Secondary provider only: no mutation of primary market data or signal inputs.
export function comparableAlternate(row, synced) {
  const t=Date.parse(row?.time), retrieved=Date.parse(row?.retrieved_at);
  return row?.source_url==='https://api.alternative.me/v2/ticker/?limit=0'
    && Number.isFinite(row.amount_usd) && row.amount_usd>0 && t<=retrieved
    && Math.abs(t-synced)<=600000 ? row : null;
}

export function checkedCoinlore(snapshot, identities, source, asOf) {
  if (snapshot?.version!==1 || snapshot?.state!=='observed' || snapshot?.source_url!==source) return null;
  const synced=Date.parse(snapshot.synced_at), retrieved=Date.parse(snapshot.retrieved_at);
  if (!Number.isFinite(synced) || !Number.isFinite(retrieved) || retrieved<synced || retrieved-synced>3600000) return null;
  if (Number.isFinite(asOf) && (synced<asOf-3600000 || retrieved>asOf)) return null;
  const rows=Object.entries(snapshot.observations ?? {}).filter(([symbol,row]) => {
    const expected=identities[symbol];
    return expected && row?.id===expected[0] && row.nameid===expected[1] && row.name===expected[2] && (!expected[3] || row.kind===expected[3])
      && (!expected[4] ? !row.canonical_contract : row.canonical_contract?.chain===expected[4].chain && row.canonical_contract?.address===expected[4].address)
      && Number.isFinite(row.amount_usd) && row.amount_usd>0;
  }).sort(([a],[b])=>a.localeCompare(b));
  return rows.length ? {synced,retrieved,rows} : null;
}

export function turnoverRatio(row) {
  const cap=row?.cap_usd,volume=row?.volume_usd_24h;
  if(!Number.isFinite(cap)||cap<=0||!Number.isFinite(volume)||volume<0)return null;
  const ratio=volume/cap;
  return Number.isFinite(ratio*100)?ratio:null;
}
export function ratioText(ratio) {
  return ratio===null?'—':ratio>0&&ratio<.0001?'<0.01%':(ratio*100).toFixed(2)+'%';
}
export function turnoverSummary(rows,ja) {
  const pairs=new Map(rows.map(([symbol,row])=>[symbol,turnoverRatio(row)]).filter(([,r])=>r!==null));
  const vals=[...pairs.values()].sort((a,b)=>a-b),n=vals.length;
  if(!n)return {count:0,text:ja?'出来高と時価総額が揃う銘柄は未取得です。':'No assets with both volume and market cap observed.'};
  const mid=ratioText(n%2?vals[(n-1)/2]:(vals[n/2-1]+vals[n/2])/2);
  const examples=['BTC','ETH','XRP'].filter(s=>pairs.has(s)).map(s=>s+' '+ratioText(pairs.get(s))).join(' · ');
  return {count:n,text:(ja?'24時間出来高÷時価総額を比較できる'+n+'銘柄の中央値は'+mid+'。':'Median 24-hour volume / market cap across '+n+' measurable assets: '+mid+'.')+(examples?' '+examples:'')};
}

export function capShareSummary(rows,ja) {
  const values=new Map(rows.filter(([,row])=>Number.isFinite(row.cap_usd)&&row.cap_usd>0).map(([s,row])=>[s,row.cap_usd]));
  const count=values.size,total=[...values.values()].reduce((a,b)=>a+b,0);
  if(count<2||!Number.isFinite(total)||total<=0)return {count,text:ja?'対象内比率を算出できる時価総額が未取得です。':'Insufficient market caps to compute a subset share.'};
  const shares=['BTC','ETH','XRP'].filter(s=>values.has(s)).map(s=>s+' '+ratioText(values.get(s)/total)).join(' · ');
  const scope=ja?'取得できた'+count+'銘柄のUSD時価総額合計に占める割合（対象内）：':'Share of the summed USD market caps of '+count+' measured assets (subset only): ';
  const caveat=ja?' 世界全体のBTCドミナンスではありません。':' Not global Bitcoin dominance.';
  return {count,text:scope+(shares||(ja?'主要3銘柄の値は未取得。':'The three major references are unobserved.'))+caveat};
}

// State of the displayed receipt, not a new quote or a claim of real-time pricing.
export function coinloreFreshness(syncedAt, retrievedAt, now) {
  const synced=typeof syncedAt==='string'?Date.parse(syncedAt):NaN;
  const received=typeof retrievedAt==='string'?Date.parse(retrievedAt):NaN;
  if(!Number.isFinite(now)||!Number.isFinite(synced)||!Number.isFinite(received)||synced>received||received>now||received-synced>3600000)return {state:'unverified',ageMinutes:null};
  const age=now-synced;
  return {state:age>3600000?'stale':'within-window',ageMinutes:Math.floor(age/60000)};
}
export function renderCoinloreFreshness(host,ja,now=Date.now()) {
  const label=host?.querySelector('[data-coinlore-freshness]');
  if(!label)return;
  const {state,ageMinutes}=coinloreFreshness(host.dataset.syncedAt,host.dataset.retrievedAt,now);
  label.dataset.coinloreFreshness=state;
  label.textContent=state==='unverified'?(ja?'保存参考値・観測時刻未確認。最新観測ではありません。':'Saved reference; observation time unverified. Not a latest observation.'):
    state==='stale'?(ja?'同期から'+ageMinutes+'分経過した保存参考値。1時間超のため最新観測は未確認。':'Saved reference from '+ageMinutes+' minutes ago; over one hour old, latest observation unverified.'):
    (ja?'保存参考値（同期から'+ageMinutes+'分）。':'Saved reference (synced '+ageMinutes+' minutes ago).');
}
export function updateCoinlore(host, snapshot, alternative, ja, now=Date.now()) {
  if (!host) return;
  renderCoinloreFreshness(host,ja,now);
  const identities=JSON.parse(host.dataset.identities);
  const sample=checkedCoinlore(snapshot,identities,host.dataset.sourceUrl,now);
  if (!sample || sample.synced<=(Date.parse(host.dataset.syncedAt)||0)) return;
  const coverage=host.querySelector('#coinlore-coverage');
  const capCount=sample.rows.filter(([,r])=>Number.isFinite(r.cap_usd)&&r.cap_usd>0).length;
  coverage.dataset.observed=sample.rows.length;
  const count=coverage.dataset.eligible, reviewed=Object.keys(identities).length;
  coverage.textContent=ja
    ? '国内個人口座の現物取扱の公式根拠を確認した'+count+'銘柄のうちID確認済み'+reviewed+'銘柄。価格'+sample.rows.length+'銘柄・時価総額'+capCount+'銘柄を取得。'
    : 'Of '+count+' assets with documented Japan retail spot access, '+reviewed+' have reviewed provider identities. Prices: '+sample.rows.length+'; market caps: '+capCount+'.';
  const shares=capShareSummary(sample.rows,ja),shareSummary=host.querySelector('#coinlore-cap-share');
  if(shareSummary){shareSummary.dataset.capShareCount=shares.count;shareSummary.textContent=shares.text;}
  const ratios=turnoverSummary(sample.rows,ja);
  const ratioSummary=host.querySelector('#coinlore-turnover-summary');
  if(ratioSummary){ratioSummary.dataset.ratioCount=ratios.count;ratioSummary.textContent=ratios.text;}
  const stamp=ms=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}).format(ms)+' JST';
  const node=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
  const time=node('time',stamp(sample.synced));time.dateTime=snapshot.synced_at;
  const received=node('time',stamp(sample.retrieved));received.dateTime=snapshot.retrieved_at;
  host.querySelector('#coinlore-timing').replaceChildren(ja?'保存済データの同期 ':'Saved snapshot synced ',time,' · '+(ja?'取得 ':'Retrieved '),received);
  const details=host.querySelector('#coinlore-details');
  const table=node('table','');table.id='coinlore-table';table.className='search-report-table';
  const headers=ja?['銘柄','CoinLore USD / 24h','Alternative.me USD / 差','時価総額・出来高USD']
    :['Asset','CoinLore USD / 24h','Alternative.me USD / difference','Market cap / volume USD'];
  const head=node('thead',''),tr=node('tr','');for(const label of headers){const th=node('th',label);th.scope='col';tr.append(th);}head.append(tr);table.append(head);
  const tbody=node('tbody','');
  const money=v=>Number.isFinite(v)&&v>=0?'$'+new Intl.NumberFormat('en-US',{maximumSignificantDigits:6}).format(v):'—';
  const signed=n=>(n>=0?'+':'')+n.toFixed(2)+'%';
  for(const [symbol,row] of sample.rows){
    const tr=node('tr','');tr.dataset.coinloreId=row.id;tr.dataset.coinloreSymbol=symbol;
    const th=node('th',''),link=node('a',symbol);th.scope='row';
    link.href='https://www.coinlore.com/coin/'+encodeURIComponent(row.nameid);th.append(link,node('br',''),node('small',row.kind==='canonical_token'?(ja?'正規契約トークン':'Canonical token'):(ja?'基軸資産':'Native asset')));
    const price=node('td',money(row.amount_usd));
    if(Number.isFinite(row.change_24h)&&row.change_24h>=-1){price.append(node('br',''),node('small','24h '+signed(row.change_24h*100)));}
    const alt=comparableAlternate(alternative[symbol],sample.synced);
    const compare=node('td',money(alt?.amount_usd));
    if(alt) compare.append(node('br',''),node('small',stamp(Date.parse(alt.time))+' · '+signed((row.amount_usd/alt.amount_usd-1)*100)));
    const cap=node('td',money(Number.isFinite(row.cap_usd)&&row.cap_usd>0?row.cap_usd:null));
    const volume=node('small',(ja?'24h出来高 ':'24h volume ')+money(row.volume_usd_24h));
    const ratio=node('span',ratioText(turnoverRatio(row)));ratio.dataset.volumeCapRatio=symbol;
    volume.append(node('br',''),document.createTextNode(ja?'出来高比 ':'Volume / cap '),ratio);
    cap.append(node('br',''),volume);tr.append(th,price,compare,cap);tbody.append(tr);
  }
  table.append(tbody);
  const prior=details.querySelector('#coinlore-table');
  if(prior)prior.replaceWith(table);else details.append(table);
  host.dataset.syncedAt=snapshot.synced_at;
  host.dataset.retrievedAt=snapshot.retrieved_at;
  renderCoinloreFreshness(host,ja,now);
}
