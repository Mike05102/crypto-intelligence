"""Check the connected Pages production revision, index routes and data."""
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from ci.asset_pages import SYMBOL
from ci.refresh_receipt import read as read_refresh_receipt

ORIGIN = 'https://crypto-intelligence.pages.dev'
MAX_BYTES = 8 * 1024 * 1024
SEARCH_CONSOLE = 'google220f539104775fea.html'
GOOGLEBOT = 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'


def get(path, revision=None, *, media_type=None, user_agent=None):
    url = f'{ORIGIN}{path}' + (f'?revision={revision}' if revision else '')
    headers = {'User-Agent': user_agent or
               'Crypto-Intelligence-Release-Check/1.0 (+https://github.com/Mike05102/crypto-intelligence)'}
    if revision:
        headers['Cache-Control'] = 'no-cache'
    request = Request(url, headers=headers)
    with urlopen(request, timeout=12) as response:
        if response.status != 200 or not response.url.startswith(ORIGIN + '/'):
            raise ValueError(f'Unexpected response for {path}')
        if media_type and (response.url != url or response.headers.get_content_type() != media_type
                           or response.headers.get('CF-Mitigated') == 'challenge'):
            raise ValueError(f'Unexpected crawl response for {path}')
        for value in response.headers.get_all('X-Robots-Tag', []):
            if re.search(r'\b(noindex|nofollow|none)\b', value, re.I):
                raise ValueError(f'Unexpected crawl restriction on {path}')
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError(f'Oversized response for {path}')
        return body


def verify_missing_sitemap():
    request = Request(ORIGIN + '/sitemap-not-found.xml', headers={'User-Agent': GOOGLEBOT})
    try:
        with urlopen(request, timeout=12):
            pass
    except HTTPError as error:
        if error.code == 404:
            return
        raise
    raise ValueError('Missing sitemap returned a successful response')


def verify(revision):
    snapshot = json.loads(get('/snapshot.json', revision))
    if snapshot.get('revision') != revision:
        raise ValueError(f"Waiting for {revision}; current revision={snapshot.get('revision')}")
    if snapshot.get('refresh') != read_refresh_receipt():
        raise ValueError('Published refresh attribution differs from the committed record')
    for route, language in (('/', 'ja'), ('/en/', 'en')):
        page = get(route, revision).decode('utf-8')
        if f'<html lang="{language}">' not in page or f'href="{ORIGIN}{route}"' not in page:
            raise ValueError(f'Language/canonical mismatch on {route}')
        if 'noindex,nofollow' in page:
            raise ValueError(f'Unexpected noindex on {route}')
    ads = get('/ads.txt', revision).decode()
    if not (ads.startswith('# No authorized sellers configured.') or
            re.fullmatch(r'google\.com, pub-[0-9]{16}, DIRECT, f08c47fec0942fa0\n', ads)):
        raise ValueError('Invalid ads.txt')
    sitemap_body = get('/sitemap.xml', media_type='application/xml', user_agent=GOOGLEBOT)
    if sitemap_body != get('/sitemap.xml', media_type='application/xml'):
        raise ValueError('Sitemap differs between ordinary and crawler requests')
    if sitemap_body != get('/sitemap.xml/', media_type='application/xml', user_agent=GOOGLEBOT):
        raise ValueError('The sitemap alias did not serve the sitemap')
    sitemap = ElementTree.fromstring(sitemap_body)
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    if sitemap.tag != namespace + 'urlset':
        raise ValueError('Unexpected sitemap document')
    locations = [node.text for node in sitemap.findall(f'{namespace}url/{namespace}loc')]
    urls = set(locations)
    policies = {'/privacy/', '/en/privacy/', '/terms/', '/en/terms/'}
    slugs = snapshot.get('guide_slugs', [])
    if not slugs or any(slug.lower() != slug or not SYMBOL.fullmatch(slug.upper()) for slug in slugs):
        raise ValueError('Unexpected static guide coverage')
    base_paths = {'/assets/', '/en/assets/'}
    guide_paths = {base + slug + '/' for base in base_paths for slug in slugs}
    expected_routes = {'/', '/en/'} | policies | base_paths | guide_paths
    if len(locations) != len(urls) or urls != {ORIGIN + route for route in expected_routes}:
        raise ValueError('Sitemap language URLs mismatch')
    for route in sorted(policies | base_paths | {base + 'btc/' for base in base_paths}):
        page = get(route, revision).decode('utf-8')
        language = 'en' if route.startswith('/en/') else 'ja'
        if f'<html lang="{language}">' not in page or f'href="{ORIGIN}{route}"' not in page:
            raise ValueError(f'Policy language/canonical mismatch on {route}')
        if 'noindex,nofollow' in page:
            raise ValueError(f'Unexpected noindex on {route}')
        if route in base_paths and any(f'href="{route}{slug}/"' not in page for slug in slugs):
            raise ValueError(f'Missing guide link on {route}')
    robots = get('/robots.txt', media_type='text/plain', user_agent=GOOGLEBOT).decode()
    if f'Sitemap: {ORIGIN}/sitemap.xml' not in robots or re.search(r'^Disallow:', robots, re.M | re.I):
        raise ValueError('Public crawl rules do not match the sitemap')
    if get('/' + SEARCH_CONSOLE, revision) != (Path('web') / SEARCH_CONSOLE).read_bytes():
        raise ValueError('Search Console verification file differs from the committed file')
    verify_missing_sitemap()
    market = json.loads(get('/market.json', revision))
    if market['built_at'] != snapshot['built_at'] or set(market['sources']) != set(snapshot['sources']):
        raise ValueError('Production snapshot and market data disagree')
    forward = market['signals'].get('forward')
    if forward is not None and set(forward['counts']) != set(market['signals']['rules']):
        raise ValueError('Prospective tracking does not cover the signal rules')
    print(f"Verified {revision} at {ORIGIN}, data built {snapshot['built_at']}")


def main():
    revision = sys.argv[1]
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected a full Git commit SHA')
    for attempt in range(16):
        try:
            verify(revision)
            return
        except (ValueError, KeyError, URLError, TimeoutError, ElementTree.ParseError) as error:
            print(error, flush=True)
            if attempt < 15:
                time.sleep(12)
    raise SystemExit('Pages did not serve the expected production revision')


if __name__ == '__main__':
    main()
