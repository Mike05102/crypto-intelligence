// Test-only isolation. The published site's analytics code is not modified.
// Cloudflare documents exactly these RUM endpoints:
// https://developers.cloudflare.com/web-analytics/data-metrics/data-origin-and-collection/
export function isRumEndpoint(input,origin) {
  try {
    const url=new URL(input,origin);
    return /^\/cdn-cgi\/rum\/?$/.test(url.pathname) &&
      (url.origin===origin || url.origin==='https://cloudflareinsights.com');
  } catch { return false; }
}

// Serialized by Playwright before any site script runs, including subframes.
// Do not inspect, collect or log metric payloads.
export function guardRumInDocument({origin}) {
  const isRum = input => {
    try {
      const url = new URL(typeof input==='object' && input?.url ? input.url : input, location.href);
      return /^\/cdn-cgi\/rum\/?$/.test(url.pathname) &&
        (url.origin===origin || url.origin==='https://cloudflareinsights.com');
    } catch { return false; }
  };
  const mark = kind => { try { void globalThis.__ciQaRumSuppressed?.(kind)?.catch?.(()=>{}); } catch {} };
  const nativeBeacon = navigator.sendBeacon;
  if (typeof nativeBeacon === 'function') {
    Object.defineProperty(navigator,'sendBeacon',{configurable:true,writable:true,value:function(input,body) {
      if (isRum(input)) { mark('sendBeacon'); return true; }
      return nativeBeacon.call(this,input,body);
    }});
  }
  const nativeFetch = globalThis.fetch;
  if (typeof nativeFetch === 'function') {
    globalThis.fetch = function(input,init) {
      if (isRum(input)) { mark('fetch'); return Promise.resolve(new Response(null,{status:204})); }
      return nativeFetch.call(this,input,init);
    };
  }
}

const totals={contexts:0,sendBeacon:0,fetch:0,network:0};
export function analyticsGuardTotals(){ return {...totals}; }

export async function installRumGuard(context,base) {
  const origin=new URL(base).origin;
  totals.contexts++;
  await context.exposeBinding('__ciQaRumSuppressed',(_source,kind)=>{
    if(kind==='sendBeacon'||kind==='fetch')totals[kind]++;
  });
  // The context route also protects script-generated XHR and every tab/frame.
  // Fulfillment is local: no request reaches Cloudflare's analytics ingestion.
  await context.route(url=>isRumEndpoint(url,origin),async route=>{
    totals.network++;
    await route.fulfill({status:204,headers:{'Access-Control-Allow-Origin':'*',
      'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'*'}});
  });
  await context.addInitScript(guardRumInDocument,{origin});
}

// Every visual, mobile, risk-link and fallback browser page uses this factory.
// Browser.newPage owns an isolated context, closed by the existing page.close().
export async function newQaPage(browser,options={},base=process.env.CI_TEST_URL??'http://127.0.0.1:3000/') {
  const page=await browser.newPage({...options,serviceWorkers:'block'});
  try { await installRumGuard(page.context(),base); return page; }
  catch(error){ await page.close(); throw error; }
}
