const production = 'https://crypto-intelligence.pages.dev';
const homePages = new Set(['/', '/en/']);
const europeanCountries = new Set(
  'AT BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LI LT LU LV MT NL NO PL PT RO SE SI SK'.split(' ')
);

function canServe(request, env, url) {
  const country = request.cf?.country;
  return request.method === 'GET' && url.origin === production && homePages.has(url.pathname)
    && !url.searchParams.has('revision')
    && env.CI_ADSENSE_SITE_READY === '1' && env.CI_ADSENSE_CMP_PUBLISHED === '1'
    && /^pub-\d{16}$/.test(env.CI_ADSENSE_PUBLISHER ?? '')
    && /^\d{10}$/.test(env.CI_ADSENSE_HOME_SLOT ?? '')
    && ((env.CI_ADSENSE_REGIONS === 'jp' && country === 'JP')
      || (env.CI_ADSENSE_REGIONS === 'jp-europe' && (country === 'JP' || europeanCountries.has(country))));
}

export async function onRequest({request, env, next}) {
  const url = new URL(request.url);
  let response = await next();
  // If advertising is later enabled, these home routes are handled by Pages
  // Functions. Preserve the same canonical header as the free static response.
  if (url.origin === production && homePages.has(url.pathname)
      && ['GET','HEAD'].includes(request.method) && response.status === 200) {
    const canonical = '<' + production + url.pathname + '>; rel="canonical"';
    if (!response.headers.get('Link')?.includes(canonical)) {
      const headers = new Headers(response.headers);
      headers.append('Link', canonical);
      response = new Response(response.body, {status:response.status,statusText:response.statusText,headers});
    }
  }
  if (!canServe(request, env, url) || response.status !== 200
      || !response.headers.get('content-type')?.startsWith('text/html')
      || response.headers.has('content-security-policy')) return response;

  const html = await response.clone().text();
  const client = `ca-${env.CI_ADSENSE_PUBLISHER}`;
  const staticPolicy = /<meta http-equiv="Content-Security-Policy" content="[^"]+">/;
  if (!staticPolicy.test(html) || !html.includes('</head>') || !html.includes('</main>')
      || !html.includes(`<meta name="google-adsense-account" content="${client}">`)) return response;

  const nonce = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(18))));
  const script = `<script nonce="${nonce}" async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${client}" crossorigin="anonymous"></script>`;
  const label = url.pathname === '/' ? '広告' : 'Advertisement';
  const unit = `<aside aria-label="${label}"><small>${label}</small>
<ins class="adsbygoogle" style="display:block" data-ad-client="${client}" data-ad-slot="${env.CI_ADSENSE_HOME_SLOT}" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script nonce="${nonce}">(window.adsbygoogle = window.adsbygoogle || []).push({});</script></aside>`;
  const content = html.replace(staticPolicy, '')
    .replace(/<script(?=[\s>])/g, `<script nonce="${nonce}"`)
    .replace(/<link rel="modulepreload"/g, `<link nonce="${nonce}" rel="modulepreload"`)
    .replace('</head>', () => script + '</head>')
    .replace('</main>', () => unit + '</main>');
  const headers = new Headers(response.headers);
  // A nonce and region never carry over into another visitor's response.
  for (const name of ['content-encoding', 'content-length', 'etag', 'last-modified']) headers.delete(name);
  headers.set('cache-control', 'private, no-store');
  headers.set('referrer-policy', 'strict-origin-when-cross-origin');
  headers.set('content-security-policy', [
    "default-src 'self'",
    `script-src 'nonce-${nonce}' 'unsafe-inline' 'unsafe-eval' 'strict-dynamic' https: http:`,
    "object-src 'none'", "base-uri 'none'", "form-action 'none'",
    "style-src 'self' 'unsafe-inline' https:", "img-src 'self' https: data:",
    "connect-src 'self' https:", "frame-src https:", "font-src 'self' https: data:",
    "media-src 'self' https: blob:", "worker-src 'self' blob:",
  ].join('; '));
  return new Response(content, {status: response.status, headers});
}
