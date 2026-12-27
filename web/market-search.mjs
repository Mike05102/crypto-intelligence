// No network or prices are involved. Exact ticker matches stay distinct.
export function normalizeMarketQuery(value) {
  return String(value??'').normalize('NFKC').toLowerCase()
    .replace(/[ぁ-ゖ]/g,ch=>String.fromCharCode(ch.charCodeAt(0)+0x60))
    .replace(/[\s・･_-]+/g,'').trim();
}
export function marketSearchSymbols(symbols,searchNames,query) {
  const key=normalizeMarketQuery(query);
  if(!key)return null;
  const exact=symbols.filter(symbol=>normalizeMarketQuery(symbol)===key);
  if(exact.length)return new Set(exact);
  return new Set(symbols.filter(symbol=>[symbol,...(searchNames[symbol]??[])].some(name=>normalizeMarketQuery(name).includes(key))));
}
