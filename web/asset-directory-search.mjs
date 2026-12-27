// All canonical links remain in the document; the filter never sends input.
import {marketSearchSymbols,normalizeMarketQuery} from './market-search.mjs';
export function mountAssetDirectory(root) {
  const controls=root.querySelector('#asset-directory-search');
  const list=root.querySelector('#asset-directory-list');
  if(!controls||!list)return;
  const input=controls.querySelector('#asset-directory-query'),clear=controls.querySelector('#asset-directory-clear'),count=controls.querySelector('#asset-directory-count');
  const rows=[...list.querySelectorAll('li[data-directory-symbol]')],symbols=rows.map(row=>row.dataset.directorySymbol),names={};
  if(!input||!clear||!count||!rows.length||new Set(symbols).size!==symbols.length)return;
  try{for(const row of rows){
    const values=JSON.parse(row.dataset.directoryNames);
    if(!Array.isArray(values)||values.some(value=>typeof value!=='string'))return;
    names[row.dataset.directorySymbol]=values;
  }}catch{return;}
  const ja=document.documentElement.lang==='ja';
  function render(){
    const selected=marketSearchSymbols(symbols,names,input.value);
    for(const row of rows)row.hidden=!!selected&&!selected.has(row.dataset.directorySymbol);
    const n=selected?selected.size:rows.length;
    count.textContent=(ja?'表示 '+n+'/'+rows.length+' 銘柄':'Showing '+n+' of '+rows.length+' guides')+
      (!n?(ja?'。銘柄名または記号を確認してください。':'. Check the name or ticker.'):'');
    clear.hidden=!normalizeMarketQuery(input.value);
  }
  input.addEventListener('input',render);
  input.addEventListener('search',render);
  clear.addEventListener('click',()=>{input.value='';render();input.focus();});
  controls.hidden=false;render();
}
if(typeof document!=='undefined'){
  const directory=document.getElementById('all-assets');if(directory)mountAssetDirectory(directory);
}
