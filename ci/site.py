"""Generate crawl and publisher verification files for a configured Cloudflare origin."""
import json
import os
import re
from html import escape

from ci.answers import market_answers, quantum_comparison
from ci.asset_pages import write_page, write_pages
from ci.briefing import DISCOVERY, TOPICS, discovery_topic, export, href, linked_news, public_index, timestamp
from ci.policy import write_policies

ORIGIN = re.compile(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pages\.dev')
PUBLISHER = re.compile(r'pub-[0-9]{16}')
CORE_GUIDES = ('btc', 'eth', 'xrp', 'sol', 'ada', 'doge')
QUANTUM_PAGES = {'ja': '/quantum-readiness/', 'en': '/en/quantum-readiness/'}
XML_NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'
AD_SLOT = re.compile(r'[0-9]{10}')
WEB_ANALYTICS = re.compile(r'[a-f0-9]{32}')


def analytics_tag(page, token):
    csp = re.compile(r'(<meta http-equiv="Content-Security-Policy" content=")([^"]+)(">)')
    def extend(match):
        policy = match[2]
        for directive, url in (('script-src', 'https://static.cloudflareinsights.com/beacon.min.js'),
                               ('connect-src', 'https://cloudflareinsights.com/cdn-cgi/rum')):
            if directive + ' ' in policy:
                policy = re.sub(rf'{directive} [^;]+', lambda current: current[0] + ' ' + url, policy)
            else:
                policy += f"; {directive} 'self' {url}"
        return match[1] + policy + match[3]
    page = csp.sub(extend, page)
    beacon = json.dumps({'token': token}, separators=(',', ':'))
    tag = f"""<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{beacon}'></script>"""
    return page.replace('</head>', tag + '\n</head>')


def write_sitemaps(output, origin, paths, slugs, entry_paths, modified=None):
    urls = [origin + path for path in paths]
    core_paths = set(entry_paths)
    core_paths.update(f'{base}{slug}/' for base in ('/assets/', '/en/assets/')
                      for slug in CORE_GUIDES if slug in slugs)
    core = [origin + path for path in paths if path in core_paths]
    for name, members in (('sitemap.xml', urls), ('sitemap-core.xml', core)):
        def entry(url):
            date = (modified or {}).get(url.removeprefix(origin))
            lastmod = f'<lastmod>{escape(date)}</lastmod>' if date else ''
            return f'  <url><loc>{escape(url)}</loc>{lastmod}</url>\n'
        entries = ''.join(map(entry, members))
        (output / name).write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="{XML_NS}">\n' + entries + '</urlset>\n', encoding='utf-8')
    (output / 'sitemap.txt').write_text('\n'.join(urls) + '\n', encoding='utf-8')


def research_preview(brief, language):
    ja = language == 'ja'
    valuation = ''
    if groups := brief['rankings']['CI-S04']:
        entry = groups[0]['items'][0]
        count = groups[0]['comparable_assets']
        values = entry['values']
        value = f'{values["multiple"] / values["peer_median"]:.2f}×'
        chart = entry['chart'] if ja else entry['chart_en']
        credit = entry['attribution']
        valuation = (f'<p>{"利用当たり評価額の同種中央値比" if ja else "Valuation per unit of activity vs. peer median"} · '
                     f'{href(chart, entry["symbol"])} {value} · {count} {"銘柄" if ja else "assets"} · '
                     f'{timestamp(entry["observed_at"], language)} · '
                     f'{href(credit.get("attribution", entry["source"]), credit.get("publisher", "Source"))}</p>')
    study = brief['spike_study']
    horizon = study['example']
    replication = study['replication']
    title = '急騰前の特徴と急落リスクを過去データで検証' if ja else 'Historical study of signals before sharp gains and losses'
    method = ('次のUTC終値を起点に、24時間から90日までの上昇・下落を比較。同じ価格系列で評価期間を重ねず、差と比率には多重比較を補正した区間を付けています。'
              if ja else 'From the next UTC close, gains and losses are compared over 24 hours to 90 days. Windows do not overlap per price series. Differences and ratios include multiplicity-adjusted intervals.')
    summary = []
    for period, name in [('early', '分割前' if ja else 'Before the split'), ('late', '分割後' if ja else 'After the split')]:
        counts = []
        for key in ('matched', 'comparison'):
            group = horizon[period][key]
            counts.append(f'{group["spikes"]} / {group["count"]}' if group['count'] else '—')
        summary.append(f'<li>{name} · {"回復条件あり／なし" if ja else "Recovery matched / comparison"} '
                       f'{counts[0]} · {counts[1]}</li>')
    since = timestamp(study['split'], language)
    eligible = replication['eligible_pattern_windows']
    compared = replication['compared_tails']
    effect = replication['replicated_tails']
    verdict = (f'両期間で標本数の基準を満たした{eligible}組について、上昇・下落の{compared}比較を検証しました。多重比較補正後に両期間で同じ方向の差が確認できたのは{effect}件です。'
               if ja else f'Across {eligible} rule-window pairs that met the sample floor in both periods, we tested {compared} gain and loss comparisons. After adjustment for multiple testing, {effect} had a confirmed difference in the same direction in both periods.')
    return (valuation + f'<section id="spike-study"><h3>{title}</h3><p>{method}</p>'
            f'<p id="spike-replication" data-effect-count="{effect}">{escape(verdict)} '
            f'{"集計基準時刻" if ja else "Analysis cutoff"} {timestamp(study["cutoff"], language)}</p>'
            f'<p>{escape(study["editorial"][language])} · {timestamp(brief["built_at"], language)}</p>'
            f'<p>{escape(study["risk_editorial"][language])}</p>'
            f'<p>{"7日後の回復条件と急騰件数／標本数。分割日" if ja else "Seven-day sharp gains / observations for the recovery rule. Split"} {since}</p>'
            f'<ul>{"".join(summary)}</ul><p><a href="/spike-research.json">'
            f'{"全条件・比較群・データ（JSON）" if ja else "All rules, comparison groups and data (JSON)"}</a> · '
            f'{href(("/" if ja else "/en/") + "terms/#research-policy", "出典と編集方針" if ja else "Sources and editorial policy")}</p></section>')


def home_schema(origin, path, language, title, description, brief):
    website = origin + '/#website'
    url = origin + path
    page = {'@type':'WebPage', '@id':url + '#webpage', 'url':url, 'name':title,
            'description':description, 'inLanguage':language, 'isPartOf':{'@id':website}}
    graph = [{'@type':'WebSite', '@id':website, 'url':origin + '/', 'name':'Crypto Intelligence',
              'inLanguage':['ja','en']}, page]
    if brief:
        study = brief['spike_study']
        dataset = study['url'] + '#dataset'
        page['hasPart'] = {'@id':dataset}
        graph.append({'@type':'Dataset', '@id':dataset, 'url':url + '#spike-study',
                      'name':'暗号資産の急騰・急落条件の過去検証' if language == 'ja' else 'Historical crypto signal study of sharp gains and losses',
                      'description':study['editorial'][language],
                      'creator':{'@type':'Organization','name':'Crypto Intelligence','url':origin + '/'},
                      'distribution':{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':study['url']}})
    return json.dumps({'@context':'https://schema.org','@graph':graph}, ensure_ascii=True).replace('<', '\\u003c')


def write_quantum_pages(output, origin, public, market):
    for language, title, description, note in (
        ('ja', '暗号資産5銘柄の量子耐性比較',
         'Bitcoin、Ethereum、Solana、XRP Ledger、Suiの耐量子署名を、草案、試験、本番対応、鍵移行に分けて一次資料付きで比較します。',
         '比較表では、研究・仕様草案、試験網、本番対応、利用者の鍵移行を区別します。日付は各プロジェクトが公表した目標か、一次資料を確認した日です。対応済みの機能があっても、保有中の鍵が自動で切り替わるとは限りません。'),
        ('en', 'Post-quantum readiness across five crypto networks',
         'Compare Bitcoin, Ethereum, Solana, XRP Ledger and Sui using primary sources, with separate stages for drafts, testing, mainnet support and key migration.',
         'The comparison distinguishes research and drafts, test networks, mainnet support and user key migration. Dates are either published targets or the dates on which we checked the sources. Support for a post-quantum feature does not establish that existing keys have migrated.'),
    ):
        comparison = quantum_comparison(market, language, as_table=True)
        if not comparison:
            return []
        body = f'<p>{escape(description)}</p><p>{escape(note)}</p>{comparison}'
        write_page(output, origin, public, language, QUANTUM_PAGES, title, description, 'Crypto Intelligence',
                   body, search=f'{title} | Crypto Intelligence', guide_breadcrumb=False)
    return list(QUANTUM_PAGES.values())


def metadata(output, registry=None, *, market=None):
    origin = os.getenv('CI_SITE_ORIGIN', '')
    publisher = os.getenv('CI_ADSENSE_PUBLISHER', '')
    slot = os.getenv('CI_ADSENSE_GUIDE_SLOT', '')
    analytics = os.getenv('CI_CF_WEB_ANALYTICS_TOKEN', '')
    if not origin and not publisher and not slot:
        return []
    if not ORIGIN.fullmatch(origin):
        raise ValueError('CI_SITE_ORIGIN must be the project HTTPS origin without a trailing slash')
    if publisher and not PUBLISHER.fullmatch(publisher):
        raise ValueError('CI_ADSENSE_PUBLISHER must match the publisher ID from Google')
    if slot and (not publisher or not AD_SLOT.fullmatch(slot)):
        raise ValueError('A guide slot requires a matching publisher and ten-digit slot ID')
    if analytics and not WEB_ANALYTICS.fullmatch(analytics):
        raise ValueError('Expected a Cloudflare Web Analytics site token')
    page = (output / 'index.html').read_text(encoding='utf-8')
    public = os.getenv('CI_PUBLIC_BUILD') == '1'
    if public:
        page = page.replace('<meta name="robots" content="noindex,nofollow">\n', '')
    if analytics and public:
        page = analytics_tag(page, analytics).replace(
            '現在、広告・アクセス解析は無効です。', 'サイト改善のためCloudflare Web Analyticsで集計します。広告は無効です。'
        ).replace('Advertising and analytics are currently disabled.',
                  'Cloudflare Web Analytics measures site usage. Advertising is disabled.')
    if slot:
        page = page.replace('id="guide-ad-slot"', f'id="guide-ad-slot" data-ad-client="ca-{publisher}" data-ad-slot="{slot}"')
    (output / 'favicon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#11243b"/><path d="M33 19H24a13 13 0 0 0 0 26h9M43 19v26" fill="none" stroke="#65e5df" stroke-width="6" stroke-linecap="round"/></svg>', encoding='utf-8')
    files = {'ja': '/', 'en': '/en/'}
    index = public_index() if market else {}
    brief = export(output, market, origin, index) if market else None
    quantum_paths = write_quantum_pages(output, origin, public, market) if market else []
    asset_paths, slugs, modified = (write_pages(output, origin, public, registry, market=market,
        news=linked_news(market, index) if market else None) if registry is not None else ([], [], {}))
    alternates = ''.join(f'<link rel="alternate" hreflang="{language}" href="{origin}{path}">\n'
                         for language, path in files.items())
    alternates += f'<link rel="alternate" hreflang="x-default" href="{origin}/">\n'
    verification = f'<meta name="google-adsense-account" content="ca-{publisher}">\n' if publisher else ''
    for language, path in files.items():
        url = origin + path
        tags = f'<link rel="canonical" href="{url}">\n{alternates}{verification}'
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
            content = re.sub(r'(id="gainers-(?:title|note)"[^>]*data-en="([^"]+)">)[^<]+', r'\1\2', content)
        title = ('仮想通貨の価格・市場分析と急騰急落の検証 | Crypto Intelligence' if language == 'ja'
                 else 'Japan Crypto Market: Prices, Sharp Gains and Losses | Crypto Intelligence')
        description = ('ビットコイン（BTC）、イーサリアム（ETH）、リップル（XRP）などの価格、出来高、公式ニュース。急騰前の特徴と急落リスクを、観測日・比較群・標本数つきで検証。'
                       if language == 'ja' else
                       'Track prices, volume and official news for Japan-listed crypto assets. Compare historical signals before sharp gains and losses with dates and sample counts.')
        tags += f'<script type="application/ld+json">{home_schema(origin, path, language, title, description, brief)}</script>\n'
        content = re.sub(r'<title>[^<]*</title>', lambda _: f'<title>{escape(title)}</title>', content, count=1)
        content = re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{escape(description, quote=True)}">', content, count=1)
        for key, value in (('og:title', title), ('og:description', description), ('og:url', url),
                           ('og:type', 'website'), ('og:site_name', 'Crypto Intelligence'),
                           ('og:locale', 'ja_JP' if language == 'ja' else 'en_US')):
            tags += f'<meta property="{key}" content="{escape(value, quote=True)}">\n'
        tags += '<meta name="twitter:card" content="summary">\n<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        if market:
            english = language == 'en'
            links = [(f'{path}assets/{symbol.lower()}/#{topic}', symbol + ' · ' + TOPICS[topic][int(english)])
                     for symbol, topic in DISCOVERY if symbol.lower() in slugs and discovery_topic(market, symbol, topic)]
            links.insert(0, (path + '?view=rankings#signals/BTC/chart', 'Market rankings' if english else '市場全体のランキング'))
            if quantum_paths:
                links.append((QUANTUM_PAGES[language], 'Post-quantum readiness across five networks' if english else '暗号資産5銘柄の量子耐性比較'))
            links.append(('/market-brief.json', 'Market data for sharing and citation' if english else '共有・引用用の市場データ'))
            links.append((brief['hourly_top3'], 'Hourly TOP3 news and images (JSON)' if english else '毎時TOP3・ニュース・投稿画像（JSON）'))
            entries = ''.join(f'<li><a href="{escape(href, quote=True)}">{escape(label)}</a></li>' for href,label in links)
            heading = 'Market research and sources' if english else '注目の分析と出典'
            content = content.replace('<!-- research-links -->',
                f'<section id="research-links"><h2>{heading}</h2><ul>{entries}</ul>{research_preview(brief, language)}'
                f'{market_answers(market, brief, language)}{quantum_comparison(market, language)}</section>')
        destination = output / path.strip('/') / 'index.html'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content.replace('</head>', tags + '</head>'), encoding='utf-8')
    if analytics and public:
        for path in asset_paths + quantum_paths:
            target = output / path.strip('/') / 'index.html'
            target.write_text(analytics_tag(target.read_text(encoding='utf-8'), analytics), encoding='utf-8')
    entry_paths = [*files.values(), *quantum_paths, *write_policies(output, origin, public, analytics=bool(analytics and public))]
    core_entries = [*entry_paths, *(path for path in asset_paths if path in ('/assets/', '/en/assets/'))]
    write_sitemaps(output, origin, [*entry_paths, *asset_paths], slugs, core_entries, modified)
    # Publisher verification is independent of loading advertising scripts.
    (output / 'ads.txt').write_text(
        f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n' if publisher else '# No authorized sellers configured.\n',
        encoding='utf-8')
    (output / 'robots.txt').write_text(
        ('User-agent: *\nAllow: /\n' + ''.join(f'Sitemap: {origin}/{name}\n'
           for name in ('sitemap.xml', 'sitemap-core.xml', 'sitemap.txt'))) if public else
        'User-agent: *\nDisallow: /\n', encoding='utf-8')
    return slugs
