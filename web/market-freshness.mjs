// Distinct source clocks, not a combined "last updated" claim.
export function newestVerified(values, now) {
  const times=values.flatMap(value=>{
    const time=typeof value==='string'?Date.parse(value):NaN;
    return Number.isFinite(time)&&time>0&&time<=now?[time]:[];
  });
  return Math.max(0,...times);
}
export function renderFreshnessTimes(host, clocks, ja, formatter) {
  const ordered=[
    ['price',ja?'価格 最新観測':'Price latest observation'],
    ['news',ja?'ニュース 取得成功':'News latest retrieval'],
    ['analysis',ja?'分析 実行記録':'Research recorded refresh']
  ];
  host.hidden=!ordered.some(([key])=>clocks[key]>0);
  if(host.hidden)return;
  host.replaceChildren(...ordered.map(([key,label])=>{
    const row=document.createElement('span');row.dataset.freshnessClock=key;
    row.append(label+' ');
    const value=clocks[key];
    if(value>0){
      const time=document.createElement('time');time.dateTime=new Date(value).toISOString();
      time.textContent=formatter.format(value)+' JST';row.append(time);
    }else row.append(ja?'未確認':'Unverified');
    return row;
  }));
}
