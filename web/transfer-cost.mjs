// Exact decimal minimum check; no wallet, price feed request or transactions.
const SCALE=10n**18n;
function units(raw){
 const text=String(raw).trim();
 if(!/^(?:\d{1,13})(?:\.\d{0,18})?$/.test(text))return null;
 const [n,d='']=text.split('.');
 const v=BigInt(n)*SCALE+BigInt((d+'0'.repeat(18)).slice(0,18));
 return v<=10n**12n*SCALE?v:null;
}
export function compareTransfer(quantity,terms){
 const q=units(quantity);
 if(q===null||q===0n)return null;
 const f=units(terms.fee),m=units(terms.minimum);
 if(f===null||m===null)return null;
 return {meetsMinimum:q>=m,feeRatio:Number(f)/Number(q)*100};
}
function bind(root){
 const data=JSON.parse(root.querySelector('[data-transfer-model]').textContent),controls=root.querySelector('[data-transfer-controls]'),asset=root.querySelector('#transfer-asset'),quantity=root.querySelector('#transfer-quantity'),out=root.querySelector('[data-transfer-result]'),rateInfo=root.querySelector('[data-transfer-rate]'),ja=root.dataset.language==='ja';
 const fmt=new Intl.NumberFormat(ja?'ja-JP':'en-US',{maximumSignificantDigits:4});
 function update(){
  const selected=data[asset.value];out.replaceChildren();
  if(!selected)return;
  for(const term of selected.terms){
   const value=compareTransfer(quantity.value,term),r=document.createElement('tr'),name=document.createElement('th');name.scope='row';name.textContent=term.name;r.append(name);
   const f=document.createElement('td'),ratio=document.createElement('td'),min=document.createElement('td');
   f.textContent=term.fee==='0'?(ja?'無料':'Free'):term.fee+' '+asset.value;
   if(term.fee!=='0'&&selected.rate){const v=Number(term.fee)*Number(selected.rate);if(Number.isFinite(v))f.append(document.createElement('br'),document.createTextNode('≈ ¥'+fmt.format(v)))}
   ratio.textContent=value?fmt.format(value.feeRatio)+'%':'—';min.textContent=term.minimum+' '+asset.value;
   if(value)min.append(document.createElement('br'),document.createTextNode(value.meetsMinimum?(ja?'最小以上':'Meets min.'):(ja?'最小未満':'Below min.')));
   r.append(f,ratio,min);out.append(r);
  }
  const invalid=compareTransfer(quantity.value,selected.terms[0])===null;
  rateInfo.textContent=invalid?(ja?'正の数量（小数18桁以内）を入力してください。':'Enter a positive quantity (up to 18 decimal places).'):(selected.rate?(ja?'参考円価格：':'Indicative JPY: ')+new Date(selected.observed).toLocaleString(ja?'ja-JP':'en-US',{timeZone:'Asia/Tokyo'})+' JST · ECB '+selected.fx_day:(ja?'参考円価格は未取得':'Indicative JPY unavailable'));
 }
 asset.addEventListener('change',()=>{quantity.value=data[asset.value].default;update()});quantity.addEventListener('input',update);update();controls.hidden=false;
}
if(typeof document!=='undefined')for(const r of document.querySelectorAll('.transfer-calc'))bind(r);
