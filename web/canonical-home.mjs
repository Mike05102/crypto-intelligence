// Canonical language URLs carry their locale in the path. Preserve legacy
// bookmarks, campaign parameters and fragment links without generating aliases.
export function normalizeLegacyHome(address, documentLanguage) {
  const url=new URL(address);
  const originalPath=url.pathname;
  const routeLanguage=documentLanguage==='en'?'en':'ja';
  const requested=url.searchParams.get('lang');
  const language=requested==='en'||requested==='ja'?requested:routeLanguage;
  let changed=false;
  if(url.searchParams.get('view')==='rankings'&&(!url.hash||/^#signals(?:\/[^/]+\/chart)?$/.test(url.hash))){
    url.searchParams.delete('view');
    if(url.hash)url.hash='signals/market';
    changed=true;
  }
  if(requested==='en'||requested==='ja'){
    url.searchParams.delete('lang');
    const target=language==='en'?'/en/':'/';
    if(url.pathname!==target)url.pathname=target;
    changed=true;
  }
  return {url,language,changed,crossRoute:url.pathname!==originalPath};
}
