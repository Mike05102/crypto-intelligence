import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import {isRumEndpoint,guardRumInDocument,installRumGuard} from './analytics-guard.mjs';
const origin='https://crypto-intelligence.pages.dev';
for(const path of ['/cdn-cgi/rum','/cdn-cgi/rum/','/cdn-cgi/rum?x=1','https://cloudflareinsights.com/cdn-cgi/rum'])assert(isRumEndpoint(path,origin));
for(const path of ['/market.json','/cdn-cgi/trace','/cdn-cgi/rum-other','https://static.cloudflareinsights.com/beacon.min.js',
  'https://cloudflareinsights.com/ordinary','https://another.invalid/cdn-cgi/rum','https://cloudflareinsights.com.evil.invalid/cdn-cgi/rum'])assert(!isRumEndpoint(path,origin));

const forwarded=[],suppressed=[];
const fake={location:{href:origin+'/assets/ape/'},URL,Response,
  navigator:{sendBeacon:(input,body)=>{forwarded.push(['beacon',input,body]);return false;}},
  fetch:async(input,init)=>{forwarded.push(['fetch',input,init]);return 'forwarded';},
  __ciQaRumSuppressed:kind=>{suppressed.push(kind);return Promise.resolve();}};
runInNewContext('('+guardRumInDocument.toString()+')('+JSON.stringify({origin})+')',fake);
assert.equal(fake.navigator.sendBeacon('/cdn-cgi/rum','fixture'),true);
assert.equal(fake.navigator.sendBeacon('https://cloudflareinsights.com/cdn-cgi/rum','fixture'),true);
assert.equal((await fake.fetch({url:'https://cloudflareinsights.com/cdn-cgi/rum'},{method:'POST'})).status,204);
assert.equal((await fake.fetch('/cdn-cgi/rum/',{method:'POST'})).status,204);
assert.equal(fake.navigator.sendBeacon('/other','non-RUM'),false);
assert.equal(await fake.fetch('/market.json',{method:'GET'}),'forwarded');
assert.deepEqual(suppressed,['sendBeacon','sendBeacon','fetch','fetch']);
assert.equal(forwarded.length,2);

let callback,predicate,init;
const context={async exposeBinding(){},async route(p,h){predicate=p;callback=h;},async addInitScript(f,arg){init={f,arg};}};
await installRumGuard(context,origin+'/');
assert.equal(init.f,guardRumInDocument);
assert.equal(init.arg.origin,origin);
assert(predicate(new URL(origin+'/cdn-cgi/rum')));
assert(!predicate(new URL(origin+'/market.json')));
let local=0;await callback({fulfill:async cfg=>{assert.equal(cfg.status,204);local++;}});
assert.equal(local,1);

// Prevent the original failure from recurring when a new test page is added.
for(const path of ['browser.mjs','visual.mjs','asset-signal-visual.mjs','portrait-motion.mjs','analytics-guard-browser.mjs']){
  const code=readFileSync(new URL(path,import.meta.url),'utf8');
  assert(!/\.new(?:Page|Context)\s*\(/.test(code),path+' bypasses the shared test-only RUM guard');
  assert(code.includes('newQaPage'),path+' must use the isolated page factory');
}
console.log('RUM endpoint scope, per-context guard, isolated local fulfillment, non-RUM passthrough and all QA context creation verified.');
