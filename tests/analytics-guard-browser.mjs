import assert from 'node:assert/strict';
import {newQaPage,analyticsGuardTotals} from './analytics-guard.mjs';

// A local Playwright fixture at a reserved .invalid hostname: no real metrics
// or external network are used by this deliberate probe.
export async function verifyAnalyticsGuard(browser) {
  const base='https://ci-rum-guard.invalid/';
  const before=analyticsGuardTotals();
  const page=await newQaPage(browser,{},base);
  try {
    const context=page.context();
    let unaffected=0;
    await context.route(base+'fixture',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><title>Local RUM guard probe</title>'}));
    await context.route(base+'ordinary-api',route=>{
      unaffected++;
      return route.fulfill({contentType:'text/plain',body:'ordinary API still works'});
    });
    await page.goto(base+'fixture');
    const result=await page.evaluate(async ()=>{
      const beacon=navigator.sendBeacon('/cdn-cgi/rum','local guard test');
      const fetchStatus=(await fetch('/cdn-cgi/rum/',{method:'POST',body:'local guard test'})).status;
      const xhrStatus=await new Promise((resolve,reject)=>{
        const xhr=new XMLHttpRequest();
        xhr.open('POST','/cdn-cgi/rum');
        xhr.onload=()=>resolve(xhr.status);xhr.onerror=reject;
        xhr.send('local guard test');
      });
      const ordinary=await (await fetch('/ordinary-api')).text();
      return {beacon,fetchStatus,xhrStatus,ordinary};
    });
    assert.deepEqual(result,{beacon:true,fetchStatus:204,xhrStatus:204,ordinary:'ordinary API still works'});
    assert.equal(unaffected,1);
    const now=analyticsGuardTotals();
    assert.equal(now.contexts,before.contexts+1);
    assert(now.sendBeacon>before.sendBeacon,'sendBeacon did not use test-only suppression');
    assert(now.fetch>before.fetch,'fetch did not use test-only suppression');
    assert(now.network>before.network,'XHR did not use local network interception');
    console.log('Local RUM isolation probe passed: sendBeacon/fetch suppressed, XHR locally fulfilled, unrelated request unchanged.');
  }finally{await page.close();}
}
