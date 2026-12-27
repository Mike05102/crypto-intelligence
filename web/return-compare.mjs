// Enhance a static same-window comparison. No request or storage.
export function selectedAssetReturns(selected, rows) {
  if (!Array.isArray(selected) || selected.length !== 3 || !Array.isArray(rows)) return null;
  const [a,b,c]=selected;
  if (!a || !b || !selected.every(s=>typeof s==='string'))return null;
  const picks=[a,b,...(c?[c]:[])];
  if(new Set(picks).size!==picks.length)return null;
  const map=new Map(rows.filter(r=>typeof r?.symbol==='string'&&Array.isArray(r.values)&&r.values.length===3&&
    r.values.every(v=>typeof v==='string'&&/^[+-]\d+\.\d{2}%$/.test(v))).map(r=>[r.symbol,r]));
  if (!picks.every(s=>map.has(s)))return null;
  return picks.map(s=>map.get(s));
}
function bind(root,table) {
  const inputs=[...root.querySelectorAll('[data-return-pick]')],body=root.querySelector('#return-compare-body'),
    controls=root.querySelector('#return-compare-controls'),status=root.querySelector('[data-return-pick-status]');
  if(inputs.length!==3||!body||!controls||!status)return;
  const rows=[...table.querySelectorAll('tbody tr[data-return-window-symbol]')].map(r=>({
    symbol:r.dataset.returnWindowSymbol,values:[...r.querySelectorAll('td')].map(c=>c.textContent)
  }));
  const ja=document.documentElement.lang==='ja';
  function update(){
    const picks=inputs.map(i=>i.value);
    for (const [n,input] of inputs.entries()) for(const option of input.options)
      option.disabled=Boolean(option.value)&&picks.some((s,j)=>j!==n&&s===option.value);
    const checked=selectedAssetReturns(picks,rows);
    if(!checked){status.textContent=ja?'異なる銘柄を2〜3個選択してください。':'Choose two or three distinct measured assets.';return;}
    const result=checked.map(row=>{
      const tr=document.createElement('tr');tr.dataset.returnSelected=row.symbol;
      const th=document.createElement('th');th.scope='row';th.textContent=row.symbol;tr.append(th);
      for(const value of row.values){const td=document.createElement('td');td.textContent=value;tr.append(td);}
      return tr;
    });
    body.replaceChildren(...result);
    status.textContent=ja?checked.length+'銘柄を比較中':checked.length+' assets compared';
  }
  for(const input of inputs)input.addEventListener('change',update);
  controls.hidden=false;update();
}
if(typeof document!=='undefined'){
  const root=document.getElementById('return-asset-compare'),table=document.getElementById('return-windows-table');
  if(root&&table)bind(root,table);
}
