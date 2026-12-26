import assert from 'node:assert/strict';
import {onRequest} from '../functions/_middleware.js';

const origin = 'https://crypto-intelligence.pages.dev';
const publisher = 'pub-1234567890123456';
const env = {
  CI_ADSENSE_PUBLISHER: publisher, CI_ADSENSE_HOME_SLOT: '1234567890',
  CI_ADSENSE_REGIONS: 'jp-europe', CI_ADSENSE_SITE_READY: '1', CI_ADSENSE_CMP_PUBLISHED: '1',
};
const html = `<!doctype html><html><head>
<meta http-equiv="Content-Security-Policy" content="script-src 'self'">
<meta name="google-adsense-account" content="ca-${publisher}">
<script type="module" src="/app.mjs"></script>
</head><body><main><h1>Market research</h1></main></body></html>`;

function serve({country, configured = env, url = origin + '/', page = html, method = 'GET', headers = {}}) {
  const request = new Request(url, {method, headers: {'CF-IPCountry': 'JP'}});
  if (country) Object.defineProperty(request, 'cf', {value: {country}});
  return onRequest({request, env: configured, next: async () => new Response(page, {
    headers: {'Content-Type': 'text/html; charset=utf-8', ETag: '"static"', ...headers},
  })});
}

for (const parameters of [
  {},
  {country: 'JP', configured: {}},
  {country: 'JP', configured: {...env, CI_ADSENSE_SITE_READY: '0'}},
  {country: 'JP', configured: {...env, CI_ADSENSE_CMP_PUBLISHED: ''}},
  {country: 'JP', configured: {...env, CI_ADSENSE_HOME_SLOT: ''}},
  {country: 'JP', configured: {...env, CI_ADSENSE_PUBLISHER: 'pub-0987654321098765'}},
  {country: 'JP', url: origin + '/?revision=check'},
  {country: 'JP', url: 'https://preview.crypto-intelligence.pages.dev/'},
  {country: 'JP', url: origin + '/en/privacy/'},
  {country: 'JP', headers: {'Content-Security-Policy': "script-src 'self'"}},
  {country: 'US'},
  {country: 'DE', configured: {...env, CI_ADSENSE_REGIONS: 'jp'}},
]) {
  const blocked = await serve(parameters);
  assert.equal(await blocked.text(), html);
  assert.equal(blocked.headers.get('ETag'), '"static"');
}

const nonces = new Set();
for (const country of ['JP', 'DE', 'GB', 'CH']) {
  const response = await serve({country, url: origin + '/en/'});
  const rendered = await response.text();
  const policy = response.headers.get('Content-Security-Policy');
  const nonce = policy.match(/'nonce-([^']+)'/)[1];
  nonces.add(nonce);
  assert.equal(response.headers.get('Cache-Control'), 'private, no-store');
  assert.equal(response.headers.get('ETag'), null);
  assert.equal(response.headers.get('Referrer-Policy'), 'strict-origin-when-cross-origin');
  assert.equal((rendered.match(/adsbygoogle\.js/g) ?? []).length, 1);
  assert.equal((rendered.match(/adsbygoogle.*\.push\(\{\}\)/g) ?? []).length, 1);
  assert.match(rendered, /data-ad-slot="1234567890"/);
  assert.match(rendered, /aria-label="Advertisement"/);
  assert.doesNotMatch(rendered, /http-equiv="Content-Security-Policy"/);
  for (const [tag] of rendered.matchAll(/<script[^>]*>/g)) assert(tag.includes(`nonce="${nonce}"`));
}
assert.equal(nonces.size, 4);
console.log('AdSense approval, CMP, region and non-cacheable CSP controls verified');

// Only the obsolete, exact rankings query redirects on the production home.
// Canonical, language-selection, campaign and release-check requests remain intact.
for (const path of ['/', '/en/']) for (const method of ['GET','HEAD']) {
  const response=await serve({url:origin+path+'?view=rankings',method,configured:{}});
  assert.equal(response.status,301);
  assert.equal(response.headers.get('Location'),origin+path);
  assert.equal(await response.text(),'');
}
for (const url of [origin+'/?view=rankings&lang=en',origin+'/?view=rankings&utm_source=x',
                   origin+'/?view=rankings&revision=check',origin+'/?view=rankings&view=rankings',
                   origin+'/?view=prices',origin+'/assets/xrp/?view=rankings',
                   'https://preview.crypto-intelligence.pages.dev/?view=rankings']) {
  assert.equal((await serve({url,configured:{}})).status,200);
}
assert.equal((await serve({url:origin+'/?view=rankings',method:'POST',configured:{}})).status,200);
console.log('Exact legacy rankings redirects and parameter-preservation verified');
