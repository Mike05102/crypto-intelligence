"""Generate crawlable asset guides from the same content as the market dashboard."""
import json
import re
import subprocess
from html import escape
from urllib.parse import quote, urlsplit
from ci.briefing import candidate_snapshot


SYMBOL = re.compile(r'[A-Z0-9][A-Z0-9.-]*')
CORE_NAMES = dict(BTC='Bitcoin', ETH='Ethereum', SOL='Solana', XRP='XRP', ADA='Cardano', DOGE='Dogecoin')
LABELS = {
    'ja': ('暗号資産の通貨解説', '日本の暗号資産市場', '公式資料・出典（外部）', 'キャラクター・取扱情報・ニュースを見る',
           ('歴史', '技術と合意方式', '用途と供給', '強みとリスク')),
    'en': ('Crypto asset guides', 'Japan crypto markets', 'Official sources (external)', 'See character, availability and news',
           ('History', 'Technology and consensus', 'Utility and supply', 'Strengths and risks')),
}


def catalog():
    command = ('import {guides} from "./web/guides.mjs"; '
               'process.stdout.write(JSON.stringify(guides));')
    return json.loads(subprocess.check_output(['node', '--input-type=module', '--eval', command]))


def routes(slug=''):
    return {'ja': f'/assets/{slug}', 'en': f'/en/assets/{slug}'}


def write_pages(output, origin, public, registry, *, market=None, news=None):
    names = {}
    operators = {operator['id']: operator['name'] for operator in registry['operators']}
    evidence = {}
    for notice in registry.get('venue_notices', []):
        if notice.get('retail_account_source_url') and notice['operator_id'] in operators:
            evidence.setdefault(notice['symbol'], []).append(notice)
    for operator in registry['operators']:
        for symbol, name in operator['assets'].items():
            names.setdefault(symbol, name)
    for symbol, source in registry.get('supplemental_assets', {}).items():
        names.setdefault(symbol, source['name'])
    records = {}
    modified = {}
    for symbol, guide in sorted(catalog().items()):
        if symbol not in names or not SYMBOL.fullmatch(symbol):
            continue
        parsed = urlsplit(guide['source'])
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None:
            raise ValueError(f'Unexpected official guide URL for {symbol}')
        if any(len(guide[language]) != 4 or any(not text.strip() for text in guide[language]) for language in LABELS):
            raise ValueError(f'Incomplete guide for {symbol}')
        records[symbol] = guide

    for language, (index_title, home_label, sources, view, sections) in LABELS.items():
        base = '/' if language == 'ja' else '/en/'
        directory = routes()[language]
        analysis_label = '銘柄分析を開く' if language == 'ja' else 'Open asset analysis'
        index = []
        for symbol, guide in records.items():
            name = names[symbol] if language == 'ja' else guide.get('name', CORE_NAMES.get(symbol, symbol))
            if language == 'ja':
                name = {'BTC': 'ビットコイン', 'ETH': 'イーサリアム', 'XRP': 'リップル（XRP）', 'SOL': 'ソラナ', 'ADA': 'カルダノ', 'DOGE': 'ドージコイン'}.get(symbol, name)
            title = name if name == symbol or f'（{symbol}）' in name else f'{name} ({symbol})'
            slug = symbol.lower() + '/'
            path = routes(slug)[language]
            index.append(f'<li><a href="{path}">{escape(title)}</a></li>')
            body = ''.join(f'<section><h2>{heading}</h2><p>{escape(text)}</p></section>'
                           for heading, text in zip(sections, guide[language]))
            if market:
                details, day = candidate_snapshot(market, symbol, language, (news or {}).get(symbol, []))
                if details:
                    body = '<section class="asset-evidence">' + details + '</section>' + body
                if day:
                    modified[path] = day
            access = evidence.get(symbol, [])
            if access:
                h2 = '国内の個人取扱資料' if language == 'ja' else 'Official disclosures for individual access in Japan'
                hint = ('下記は現物取扱と個人口座条件の照合済み業者です。' if language == 'ja' else
                        'The operators below have documented spot availability and individual account terms.')
                links = {(operators[notice['operator_id']], notice['source_url']) for notice in access}
                listed = ''.join(f'<li><a href="{escape(url, quote=True)}">{escape(operator)}</a></li>'
                                 for operator, url in sorted(links))
                body += f'<section><h2>{h2}</h2><p>{hint}</p><ul>{listed}</ul></section>'
            body += (f'<p><a href="{escape(guide["source"], quote=True)}">{sources}</a></p>'
                     f'<p><a href="{base}?lang={language}#profiles/{quote(symbol)}">{view}</a> · '
                     f'<a href="{base}?lang={language}#signals/{quote(symbol)}/chart">{analysis_label}</a></p>'
                     f'<p><a href="{directory}">{index_title}</a></p>')
            write_page(output, origin, public, language, routes(slug), title, guide[language][0], home_label, body)
        description = ('国内登録銘柄の日英解説。歴史、技術、用途、供給の仕組み、リスクと公式資料を掲載。'
                       if language == 'ja' else
                       'Browse crypto asset guides for Japan, with each asset’s history, technology, supply, risks and official sources.')
        write_page(output, origin, public, language, routes(), index_title, description, home_label,
                   f'<ul class="market-directory">{"".join(index)}</ul>')

    slugs = [symbol.lower() for symbol in records]
    return [*routes().values(), *(route for slug in slugs for route in routes(slug + '/').values())], slugs, modified


def write_page(output, origin, public, language, paths, title, description, home_label, body):
    path = paths[language]
    alternate = 'en' if language == 'ja' else 'ja'
    base = '/' if language == 'ja' else '/en/'
    privacy = 'プライバシーポリシー' if language == 'ja' else 'Privacy policy'
    terms = '利用規約・免責' if language == 'ja' else 'Terms and disclaimer'
    noindex = '' if public else '<meta name="robots" content="noindex,nofollow">'
    search_title = (f'{title}の価格・ニュース・通貨解説 | Crypto Intelligence' if language == 'ja'
                    else f'{title}: Price, News and Asset Guide | Crypto Intelligence') if path != routes()[language] else (
                        '仮想通貨・暗号資産の銘柄一覧・解説 | Crypto Intelligence' if language == 'ja'
                        else 'Cryptocurrency Directory and Asset Guides | Crypto Intelligence')
    schema = json.dumps({'@context': 'https://schema.org', '@type': 'WebPage',
                         'name': search_title, 'description': description, 'url': origin + path,
                         'inLanguage': language}, ensure_ascii=True).replace('<', '\\u003c')
    content = f'''<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{noindex}
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="description" content="{escape(description, quote=True)}">
<title>{escape(search_title)}</title>
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<meta property="og:title" content="{escape(search_title, quote=True)}">
<meta property="og:description" content="{escape(description, quote=True)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Crypto Intelligence">
<meta property="og:url" content="{origin}{path}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{schema}</script>
<link rel="canonical" href="{origin}{path}">
<link rel="alternate" hreflang="ja" href="{origin}{paths['ja']}">
<link rel="alternate" hreflang="en" href="{origin}{paths['en']}">
<link rel="alternate" hreflang="x-default" href="{origin}{paths['ja']}">
<link rel="stylesheet" href="/world.css">
<link rel="stylesheet" href="/terminal.css">
<link rel="stylesheet" href="/crypto.css">
</head>
<body>
<header class="world-header"><a href="{base}?lang={language}">{home_label}</a>
<a lang="{alternate}" href="{paths[alternate]}">{'English' if alternate == 'en' else '日本語'}</a></header>
<main class="world-main world-article"><h1>{escape(title)}</h1>{body}</main>
<footer class="world-footer"><a href="{base}privacy/">{privacy}</a><a href="{base}terms/">{terms}</a></footer>
</body></html>
'''
    target = output / path.strip('/') / 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8')
