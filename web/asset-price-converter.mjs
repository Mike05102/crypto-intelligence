// Compute only from the saved, verified reference value embedded in this page.
export function parseAmount(raw) {
  if (typeof raw !== 'string') return null;
  let text=raw.normalize('NFKC').trim();
  if (/^\d{1,3}(,\d{3})+(\.\d{1,12})?$/.test(text)) text=text.replaceAll(',','');
  if (!/^(?:\d{1,13}(?:\.\d{1,12})?|\.\d{1,12})$/.test(text)) return null;
  const value=Number(text);
  return Number.isFinite(value)&&value>=0&&value<=1e12 ? value:null;
}
export function convertReference(raw, rate, direction) {
  const amount=parseAmount(raw);
  if (amount===null||!Number.isFinite(rate)||rate<=0||!['yen','asset'].includes(direction)) return null;
  const result=direction==='yen'?amount/rate:amount*rate;
  return Number.isFinite(result)?result:null;
}
export function connectConverter(doc) {
  const box=doc.getElementById('asset-reference-converter');
  if(!box)return;
  const rate=Number(box.dataset.rate),symbol=box.dataset.symbol;
  const direction=doc.getElementById('asset-convert-direction'),amount=doc.getElementById('asset-convert-amount'),output=doc.getElementById('asset-convert-result');
  if(!Number.isFinite(rate)||rate<=0||!symbol||!direction||!amount||!output)return;
  const ja=doc.documentElement.lang==='ja', formatter=new Intl.NumberFormat(ja?'ja-JP':'en-US',{maximumSignificantDigits:6});
  function update(){
    const result=convertReference(amount.value,rate,direction.value);
    output.textContent=result===null?(ja?'0以上、1兆以下の数値を入力':'Enter a number from 0 to 1 trillion'):
      '≈ '+(direction.value==='yen'?formatter.format(result)+' '+symbol:'¥'+formatter.format(result));
  }
  direction.addEventListener('change',()=>{amount.value=direction.value==='yen'?'10000':'1';update();});
  amount.addEventListener('input',update);update();box.hidden=false;
}
if(typeof document!=='undefined')connectConverter(document);
