"""Generate crawl and publisher verification files for a configured Cloudflare origin."""
import json
import os
import re
from html import escape

from ci.asset_pages import write_pages
from ci.policy import write_policies

ORIGIN = re.compile(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pages\.dev')
PUBLISHER = re.compile(r'pub-[0-9]{16}')
CORE_GUIDES = ('btc', 'eth', 'xrp', 'sol', 'ada', 'doge')
XML_NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'
AD_SLOT = re.compile(r'[0-9]{10}')


def write_sitemaps(output, origin, paths, slugs, entry_paths):
    urls = [origin + path for path in paths]
    core_paths = set(entry_paths)
    core_paths.update(f'{base}{slug}/' for base in ('/assets/', '/en/assets/')
                      for slug in CORE_GUIDES if slug in slugs)
    core = [origin + path for path in paths if path in core_paths]
    for name, members in (('sitemap.xml', urls), ('sitemap-core.xml', core)):
        entries = ''.join(f'  <url><loc>{escape(url)}</loc></url>\n' for url in members)
        (output / name).write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="{XML_NS}">\n' + entries + '</urlset>\n', encoding='utf-8')
    (output / 'sitemap.txt').write_text('\n'.join(urls) + '\n', encoding='utf-8')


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
    (output / 'favicon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#11243b"/><path d="M33 19H24a13 13 0 0 0 0 26h9M43 19v26" fill="none" stroke="#65e5df" stroke-width="6" stroke-linecap="round"/></svg>', encoding='utf-8')
    files = {'ja': '/', 'en': '/en/'}
    alternates = ''.join(f'<link rel="alternate" hreflang="{language}" href="{origin}{path}">\n'
                         for language, path in files.items())
    alternates += f'<link rel="alternate" hreflang="x-default" href="{origin}/">\n'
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
        title = ('仮想通貨・暗号資産の価格・市場分析 | Crypto Intelligence' if language == 'ja'
                 else 'Cryptocurrency Prices and Japan Crypto Market Analysis | Crypto Intelligence')
        description = ('ビットコイン（BTC）、イーサリアム（ETH）、リップル（XRP）などの仮想通貨・暗号資産の価格、出来高、市場動向、ニュース、分析と公式出典を確認。'
                       if language == 'ja' else
                       'Research Bitcoin, Ethereum, XRP and other crypto assets in Japan: prices, volume, market trends, news, analysis and official sources.')
        content = re.sub(r'<title>[^<]*</title>', lambda _: f'<title>{escape(title)}</title>', content, count=1)
        content = re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{escape(description, quote=True)}">', content, count=1)
        for key, value in (('og:title', title), ('og:description', description), ('og:url', url),
                           ('og:type', 'website'), ('og:site_name', 'Crypto Intelligence'),
                           ('og:locale', 'ja_JP' if language == 'ja' else 'en_US')):
            tags += f'<meta property="{key}" content="{escape(value, quote=True)}">\n'
        tags += '<meta name="twitter:card" content="summary">\n<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        destination = output / path.strip('/') / 'index.html'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content.replace('</head>', tags + '</head>'), encoding='utf-8')
    asset_paths, slugs = write_pages(output, origin, public, registry) if registry is not None else ([], [])
    entry_paths = [*files.values(), *write_policies(output, origin, public)]
    core_entries = [*entry_paths, *(path for path in asset_paths if path in ('/assets/', '/en/assets/'))]
    write_sitemaps(output, origin, [*entry_paths, *asset_paths], slugs, core_entries)
    # Publisher verification is independent of loading advertising scripts.
    (output / 'ads.txt').write_text(
        f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n' if publisher else '# No authorized sellers configured.\n',
        encoding='utf-8')
    (output / 'robots.txt').write_text(
        ('User-agent: *\nAllow: /\n' + ''.join(f'Sitemap: {origin}/{name}\n'
           for name in ('sitemap.xml', 'sitemap-core.xml', 'sitemap.txt'))) if public else
        'User-agent: *\nDisallow: /\n', encoding='utf-8')
    return slugs
