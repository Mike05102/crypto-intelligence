"""Generate crawl and publisher verification files for a configured Cloudflare origin."""
import json
import os
import re
from html import escape

from ci.asset_pages import write_pages
from ci.policy import write_policies

ORIGIN = re.compile(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pages\.dev')
PUBLISHER = re.compile(r'pub-[0-9]{16}')
AD_SLOT = re.compile(r'[0-9]{10}')


def metadata(output, registry=None):
    origin = os.getenv('CI_SITE_ORIGIN', '')
    publisher = os.getenv('CI_ADSENSE_PUBLISHER', '')
    slot = os.getenv('CI_ADSENSE_GUIDE_SLOT', '')
    if not origin and not publisher and not slot:
        return []
    if not ORIGIN.fullmatch(origin):
        raise ValueError('CI_SITE_ORIGIN must be the project HTTPS origin without a trailing slash')
    if publisher and not PUBLISHER.fullmatch(publisher):
        raise ValueError('CI_ADSENSE_PUBLISHER must match the publisher ID from Google')
    if slot and (not publisher or not AD_SLOT.fullmatch(slot)):
        raise ValueError('A guide slot requires a matching publisher and ten-digit slot ID')
    page = (output / 'index.html').read_text(encoding='utf-8')
    public = os.getenv('CI_PUBLIC_BUILD') == '1'
    if public:
        page = page.replace('<meta name="robots" content="noindex,nofollow">\n', '')
    if slot:
        page = page.replace('id="guide-ad-slot"', f'id="guide-ad-slot" data-ad-client="ca-{publisher}" data-ad-slot="{slot}"')
    files = {'ja': '/', 'en': '/en/'}
    alternates = ''.join(f'<link rel="alternate" hreflang="{language}" href="{origin}{path}">\n'
                         for language, path in files.items())
    verification = f'<meta name="google-adsense-account" content="ca-{publisher}">\n' if publisher else ''
    for language, path in files.items():
        url = origin + path
        schema = json.dumps(dict(name='Crypto Intelligence', url=url, inLanguage=language,
                                   **{'@context': 'https://schema.org', '@type': 'WebSite'}))
        tags = f'<link rel="canonical" href="{url}">\n{alternates}{verification}'
        tags += f'<script type="application/ld+json">{schema}</script>\n'
        content = page.replace('<html lang="ja">', f'<html lang="{language}">')
        if language == 'en':
            # Local resources are resolved from the English route without relying on base tags.
            content = content.replace('href="world.css"', 'href="/world.css"').replace(
                'href="terminal.css"', 'href="/terminal.css"').replace('href="crypto.css"', 'href="/crypto.css"').replace(
                'src="app.mjs"', 'src="/app.mjs"')
            content = content.replace('国内暗号資産の現物市場、公式データ出典、観測シグナルの検証。',
                                      'Japanese crypto spot markets, official data sources and signal research.')
            content = content.replace('Crypto Intelligence | 国内暗号資産の市場分析',
                                      'Crypto Intelligence | Japan crypto market research')
            content = content.replace('href="/assets/">通貨解説一覧', 'href="/en/assets/">Crypto asset guides')
        destination = output / path.strip('/') / 'index.html'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content.replace('</head>', tags + '</head>'), encoding='utf-8')
    asset_paths, slugs = write_pages(output, origin, public, registry) if registry is not None else ([], [])
    paths = [*files.values(), *write_policies(output, origin, public), *asset_paths]
    urls = ''.join(f'  <url><loc>{escape(origin + path)}</loc></url>\n' for path in paths)
    (output / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n', encoding='utf-8')
    # Publisher verification is independent of loading advertising scripts.
    (output / 'ads.txt').write_text(
        f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n' if publisher else '# No authorized sellers configured.\n',
        encoding='utf-8')
    (output / 'robots.txt').write_text(
        f'User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n' if public else
        'User-agent: *\nDisallow: /\n', encoding='utf-8')
    return slugs
