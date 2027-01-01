"""Generate crawl and publisher verification files for a configured Cloudflare origin."""
import json
from base64 import b64decode
import os
import re
from html import escape
from math import isclose, isfinite
from decimal import Decimal
from datetime import datetime
from pathlib import Path

from ci.answers import market_answers, quantum_comparison
from ci.asset_pages import write_page, write_pages
from ci.explainer_guides import ANNUAL_RECORD_PATHS, ANNUAL_RECORD_REVIEW_DATE, LABELS as EXPLAINER_LABELS, PATHS as EXPLAINER_PATHS, SLUGS as EXPLAINER_SLUGS
from ci.briefing import DISCOVERY, TOPICS, discovery_topic, export, href, instant, linked_news, name_map, public_index, spot_symbols, timestamp
from ci.news_context import BASE_QUANTUM, SOL_UPDATE, ZCASH_NU8
from ci.policy import write_policies
from ci.research_context import research_footer
from ci.search_pages import JAPAN_LISTING_PAGES, NEWS_PAGES, PRICE_MOVE_PAGES, write_news_pages, write_search_pages
from ci.sources import MARKET_TICKERS, PUBLIC_NEWS_INDEX
from ci.market_breadth import render_breadth
from ci.price_source_comparison import render as price_feed_comparison
from ci.market_access import market_access_evidence
from ci.market_periods import period_summary
from ci.reader_hub import research_hub, home_shortcuts, compact_links, summary as reader_observations
from ci.coinlore_view import render as coinlore_render
from ci.drawdown_report import drawdown_report
from ci.market_comovement import comovement_report
from ci.btc_comovement import render as btc_correlation
from ci.activity_price import report as activity_price_report
from ci.return_windows import report as return_windows_report
from ci.volatility_report import report as volatility_report
from ci.seo_lastmod import merge_dates
from ci.home_simple import render_saved_table, render_saved_gainers

ORIGIN = re.compile(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pages\.dev')
PUBLISHER = re.compile(r'pub-[0-9]{16}')
CORE_GUIDES = ('btc', 'eth', 'xrp', 'sol', 'ada', 'doge')
QUANTUM_PAGES = {'ja': '/quantum-readiness/', 'en': '/en/quantum-readiness/'}
XML_NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'
SITEMAP_INDEX = 'sitemap-index.xml'
SITEMAP_GROUPS = ('sitemap-pages.xml', 'sitemap-assets-ja.xml', 'sitemap-assets-en.xml')
PRODUCTION_ORIGIN = 'https://crypto-intelligence.pages.dev'
SITEMAP_MIRROR = 'https://raw.githubusercontent.com/Mike05102/crypto-intelligence/refs/heads/main/data/sitemap-mirror.txt'
SITEMAP_XML_MIRROR = SITEMAP_MIRROR.removesuffix('.txt') + '.xml'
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
    core_paths = set(entry_paths)
    core_paths.update(f'{base}{slug}/' for base in ('/assets/', '/en/assets/')
                      for slug in CORE_GUIDES if slug in slugs)
    guide_paths = tuple({f'{base}{slug}/' for slug in slugs} for base in ('/assets/', '/en/assets/'))
    groups = (set(paths) - guide_paths[0] - guide_paths[1], *guide_paths)

    def write_xml(name, element, entries):
        (output / name).write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<{element} xmlns="{XML_NS}">\n' + ''.join(entries) + f'</{element}>\n', encoding='utf-8')

    def entry(path):
        date = (modified or {}).get(path)
        lastmod = f'<lastmod>{escape(date)}</lastmod>' if date else ''
        return f'  <url><loc>{escape(origin + path)}</loc>{lastmod}</url>\n'

    for name, members in (('sitemap.xml', set(paths)), ('sitemap-core.xml', core_paths), *zip(SITEMAP_GROUPS, groups)):
        if members:
            write_xml(name, 'urlset', (entry(path) for path in paths if path in members))
    write_xml(SITEMAP_INDEX, 'sitemapindex', (f'  <sitemap><loc>{origin}/{name}</loc></sitemap>\n'
                                             for name, group in zip(SITEMAP_GROUPS, groups) if group))
    (output / 'sitemap.txt').write_text(''.join(f'{origin}{path}\n' for path in paths), encoding='utf-8')


def sitemap_locations(origin):
    locations = [f'{origin}/{SITEMAP_INDEX}']
    if origin == PRODUCTION_ORIGIN:
        locations.extend((SITEMAP_XML_MIRROR, SITEMAP_MIRROR))
    return locations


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


def saved_cap_ranking(market, language, slugs):
    """One provider, explicit receipt clocks; never a global cap ranking."""
    ja=language=='ja'
    base='/' if ja else '/en/'
    eligible=spot_symbols(market['registry']['venue_notices'])
    candidates=eligible & {slug.upper() for slug in slugs}
    rows=[]
    for symbol in candidates:
        q=market.get('latest_tickers',{}).get(symbol,{})
        cap,price,supply=(q.get(k) for k in ('cap_usd','amount_usd','reported_circulating'))
        if (q.get('source_url')!=MARKET_TICKERS or any(type(v) not in (float,int) or not isfinite(v) or v<=0 for v in (cap,price,supply))
                or not isclose(cap,price*supply,rel_tol=.02)):
            continue
        try:
            observed,retrieved,built=(datetime.fromisoformat(v) for v in (q['time'],q['retrieved_at'],market['built_at']))
            if any(t.tzinfo is None for t in (observed,retrieved,built)) or not observed<=retrieved<=built:continue
        except (KeyError,ValueError,TypeError,OverflowError):
            continue
        rows.append((symbol,cap,observed))
    if not rows:return ''
    rows.sort(key=lambda r:(-r[1],r[0]))
    n=len(rows); total=len(eligible)
    title='仮想通貨の時価総額ランキング（保存USD）' if ja else 'Crypto market cap ranking (saved USD observations)'
    summary=(f'国内個人現物の資料対象{total}銘柄中、同一Alternative.me配信の適格時価総額{n}銘柄、未取得{total-n}銘柄。'
             if ja else f'{n} of {total} assets with documented Japanese individual spot access have eligible market caps from Alternative.me; {total-n} missing.')
    note=('各行の保存観測で、観測時刻は同一とは限りません。上位10件まで、世界全体の順位・現在値・国内約定価格ではありません。'
          if ja else 'Saved observations; times can differ. Up to 10 leaders, not a global ranking, current price or Japanese executable price.')
    labels=('銘柄（順位）','時価総額 USD','観測時点') if ja else ('Asset (rank)','Market cap USD','Observed')
    table='<table><thead><tr>'+''.join(f'<th scope="col">{label}</th>' for label in labels)+'</tr></thead><tbody>'
    for rank,(symbol,cap,observed) in enumerate(rows[:10],1):
        amount=format(Decimal(format(cap,'.6g')),',f')
        table+=(f'<tr data-saved-cap-symbol="{escape(symbol,quote=True)}" data-cap-usd="{cap}">'
                f'<th scope="row">{rank}. {href(base+"assets/"+symbol.lower()+"/",symbol)}</th><td>${amount}</td>'
                f'<td>{timestamp(observed.isoformat(),language)}</td></tr>')
    table+='</tbody></table>'
    return (f'<section id="saved-cap-ranking" data-cap-count="{n}" data-eligible-count="{total}"><h3>{title}</h3>'
            f'<p class="market-meta">{escape(summary)} {escape(note)}</p>{table}<p class="market-meta">'
            +href('https://alternative.me/crypto/api/','Data from Alternative.me')+'</p></section>')


def price_fallback(market, language, slugs):
    """Saved provider observations visible before a successful dashboard load.

    This is deliberately not a live market table: only verified reference JPY
    quotes are shown with their original times, even if the dashboard fails.
    """
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    eligible = spot_symbols(market['registry']['venue_notices'])
    names = name_map(market['registry']) if 'operators' in market['registry'] else {}
    rows = []
    extra = []
    # Preserve the familiar six core assets above the fold, and include all
    # remaining verified saved observations in a native, no-script disclosure.
    for slug in (*CORE_GUIDES, *sorted(set(slugs)-set(CORE_GUIDES))):
        symbol = slug.upper()
        quote = market.get('latest_tickers', {}).get(symbol, {})
        amount = quote.get('value')
        if (slug not in slugs or symbol not in eligible or type(amount) not in (int, float)
                or not isfinite(amount) or amount <= 0 or not quote.get('time')
                or quote.get('source_url') != MARKET_TICKERS):
            continue
        try:
            observed=datetime.fromisoformat(quote['time'])
            retrieved=datetime.fromisoformat(quote['retrieved_at'])
            built=datetime.fromisoformat(market['built_at'])
            if observed.tzinfo is None or retrieved.tzinfo is None or built.tzinfo is None or not observed<=retrieved<=built:
                continue
            stamp = timestamp(quote['time'], language)
        except (KeyError,TypeError, ValueError, OverflowError):
            continue
        price = format(Decimal(format(amount, '.6g')), ',f')
        count, warning, reported = market_access_evidence(market['registry'],symbol,built)
        label = (f'資料 {count}社' if ja else f'{count} venues documented') if count else ('資料未確認' if ja else 'Evidence missing')
        label += (' · 停止等' if ja else ' · notices') if warning else ''
        target = base + 'assets/' + slug + '/#access-evidence' if reported else base + 'japan-crypto-listings/#assets-in-japan'
        name = names.get(symbol) if ja else quote.get('name')
        label_name = f'<small>{escape(name)}</small>' if isinstance(name,str) and name and name != symbol else ''
        (rows if slug in CORE_GUIDES else extra).append(f'<tr data-saved-symbol="{escape(symbol,quote=True)}"><th scope="row">{href(base + "assets/" + slug + "/", symbol)}{label_name}'
                    f'<a class="market-access-link" data-count="{count}" data-warning="{str(warning).lower()}" href="{target}">{escape(label)}</a></th>'
                    f'<td>¥{price}</td><td>{stamp}</td></tr>')
    if not rows and not extra:
        return ''
    count = len(rows) + len(extra)
    coverage = (f'国内個人現物の資料対象{len(eligible)}銘柄のうち保存参考円価格{count}銘柄。残り{len(eligible)-count}銘柄はこの保存一覧の適格価格が未取得です。0円や取扱不可という意味ではありません。' if ja else
                f'Saved indicative JPY observations for {count} of {len(eligible)} assets with documented individual spot access in Japan. The other {len(eligible)-count} are missing from this saved table, not priced at zero or necessarily unavailable.')
    note = ('海外配信から円換算した各行の観測時点の値であり、現在値や国内取引所の約定価格ではありません。'
            '市場一覧の読み込みに成功すると更新版に切り替わります。' if ja else
            'Saved indicative JPY prices from international quotes, at the observation times shown. Not current or executable prices in Japan. The updated market table replaces this view after a successful load.')
    labels = ('銘柄', '参考円価格', '観測時点') if ja else ('Asset', 'Indicative JPY price', 'Observed')
    def table(data):
        return '<table><thead><tr>'+''.join(f'<th scope="col">{label}</th>' for label in labels)+'</tr></thead><tbody>'+''.join(data)+'</tbody></table>'
    title='暗号資産の日本円参考価格一覧（保存観測）' if ja else 'Crypto indicative JPY price list (saved observations)'
    remainder = ('<details id="saved-market-more"><summary>' + (f'ほかの保存価格 {len(extra)}銘柄（記号順）' if ja else f'{len(extra)} more saved prices (ticker order)') +
                 '</summary>'+table(extra)+'</details>') if extra else ''
    return (f'<section id="saved-market-prices" data-saved-count="{count}" data-eligible-count="{len(eligible)}" aria-label="{escape(title,quote=True)}"><h3>{escape(title)}</h3><p class="market-meta">{escape(coverage)}</p><p class="market-meta">{note}</p>'
            + (table(rows) if rows else '') + remainder + '<p class="market-meta">'
            + href('https://alternative.me/crypto/api/', 'Data from Alternative.me') + '</p><noscript><p class="market-meta">' + ('JavaScriptを有効にすると市場一覧を読み込めます。' if ja else 'Enable JavaScript to load the market dashboard.') + '</p></noscript></section>')


CAP_EXAMPLE_ASSETS = ('XRP', 'SOL')


def market_cap_example(market, language):
    """Compare two fixed assets using matched provider clocks and definitions."""
    if not market:
        return ''
    rows = []
    try:
        cutoff = instant(market['built_at'])
        if cutoff.utcoffset() is None:
            return ''
        for symbol in CAP_EXAMPLE_ASSETS:
            row = market['latest_tickers'][symbol]
            if row['source_url'] != MARKET_TICKERS:
                return ''
            when, received = instant(row['time']), instant(row['retrieved_at'])
            if not (when.utcoffset() is not None and received.utcoffset() is not None
                    and when <= received <= cutoff and 0 <= (cutoff - when).total_seconds() <= 3600):
                return ''
            price, supply, cap = (row[field] for field in ('amount_usd', 'reported_circulating', 'cap_usd'))
            if any(type(number) not in (float, int) or not isfinite(number) or number <= 0
                   for number in (price, supply, cap)):
                return ''
            if not isclose(price * supply, cap, rel_tol=.02):
                return ''
            rows.append((symbol, when, price, supply, cap))
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return ''
    if rows[0][1] != rows[1][1]:
        return ''
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    heading = '1枚の価格が安いと時価総額も小さい？' if ja else 'Does a lower token price mean a smaller market cap?'
    # Use the same compact scale for both assets; retain the original numbers in JSON.
    divisor = 1e8 if ja else 1e9
    headers = ('銘柄', '1単位 (USD)', '流通量 (億単位)', '時価総額 (億USD)') if ja else (
        'Asset', 'USD/unit', 'Supply (bn)', 'Market cap ($bn)')
    cells = ''.join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    rendered = ''.join(f'<tr data-symbol="{symbol}"><th scope="row">{href(base + "assets/" + symbol.lower() + "/", symbol)}</th>'
                       f'<td>{price:.8g}</td><td>{supply/divisor:,.2f}</td><td>{cap/divisor:,.2f}</td></tr>'
                       for symbol, _, price, supply, cap in rows)
    ordered = sorted(rows, key=lambda row: row[2])
    lower, higher = ordered
    lower_name, higher_name = lower[0], higher[0]
    relation = lower[4] / higher[4]
    if lower[2] == higher[2]:
        finding = ('この観測では両銘柄の単価が同じです。流通量が異なると時価総額も異なります。' if ja else
                   'The two assets have the same unit price in this observation. Different circulating supplies can still imply different market caps.')
    elif ja:
        finding = (f'この観測では{lower_name}の1単位価格は{higher_name}の約{100*lower[2]/higher[2]:.3g}%ですが、'
                   f'時価総額は約{relation:.3g}倍です。単価だけでは市場全体の規模は比較できません。')
    else:
        finding = (f'In this observation, {lower_name} has about {100*lower[2]/higher[2]:.3g}% of the unit price of {higher_name}, '
                   f'but about {relation:.3g} times its market cap. Unit price alone does not measure market size.')
    caveat = ('同じ提供元・同じ時刻の公表値です。時価総額がUSD価格×公表流通量と2%以内で整合することを確認しています。'
              '流通量は提供元の定義・推計に基づき、全発行可能量とは異なります。時価総額は実際に流入した資金や'
              '売却可能額ではなく、単価・時価総額だけでは割安かどうかも将来の騰落も分かりません。'
              if ja else 'Both rows use the same provider and observation time. We check the reported market cap against USD price × '
              'reported circulating supply within a 2% tolerance. Circulating supply is a provider-defined estimate, not the maximum possible supply. '
              'Market cap is not capital inflow or executable liquidation value. Neither unit price nor market cap alone establishes value or future returns.')
    label = '元の観測データ（JSON）' if ja else 'Original observations (JSON)'
    source = href(MARKET_TICKERS, 'Alternative.me')
    raw = href('/market.json', label)
    return (f'<section id="market-cap-example"><h3>{heading}</h3><p>{escape(finding)}</p>'
            f'<div class="world-scroll" role="region" aria-label="{heading}" tabindex="0"><table><thead><tr>{cells}</tr></thead>'
            f'<tbody>{rendered}</tbody></table></div>'
            f'<p class="market-meta">{timestamp(rows[0][1].isoformat(), language)} · {source} · {raw}</p><p>{escape(caveat)}</p></section>')


def market_basics(language, available, market=None):
    """Answer common market-intent questions in the initial, visible HTML."""
    ja = language == 'ja'
    boj = href('https://www.boj.or.jp/about/education/oshiete/money/c27.htm',
               '日本銀行：暗号資産（仮想通貨）とは' if ja else 'Bank of Japan: what crypto-assets are (Japanese)')
    fsa = href('https://www.fsa.go.jp/policy/virtual_currency/index.html',
               '金融庁：暗号資産の利用者のみなさまへ' if ja else 'Japan FSA: information for crypto-asset users (Japanese)')
    guide = EXPLAINER_PATHS['japan-crypto-spot-check'][language]
    detail = (' ' + href(guide, '円価格の確認手順' if ja else 'How to check a JPY quote') + '。' if ja else
              ' ' + href(guide, 'How to check a JPY quote') + '.') if guide in available else ''
    deeper = (
        (EXPLAINER_PATHS['crypto-order-book-liquidity'][language], '板・スプレッドの見方' if ja else 'Order-book depth and spread'),
        (EXPLAINER_PATHS['crypto-volume-spike'][language], '出来高急増の見方' if ja else 'How to read a volume spike'),
        (PRICE_MOVE_PAGES[language], '急騰・急落前の特徴の検証' if ja else 'Research on gains and losses'),
        (JAPAN_LISTING_PAGES[language], '国内取引所の取扱銘柄比較' if ja else 'Compare Japanese exchange listings'),
    )
    links = ''.join(f'<li>{href(url, label)}</li>' for url, label in deeper if url in available)
    if ja:
        title = '暗号資産（仮想通貨）とは？価格一覧の見方'
        definition = ('暗号資産は、インターネットを通じて移転・交換できる財産的価値です。'
                      '日本円のように国が価値を保証する法定通貨とは異なり、価格が大きく変動することがあります。'
                      '日本では2020年5月の法改正施行で、法令上の「仮想通貨」という呼称が「暗号資産」に変わりました。')
        heading = '価格・騰落率・時価総額・出来高はどう違う？'
        rows = (
            ('価格（JPY）', '1単位当たりの参考円価格。国内販売所の購入価格や現物板の約定価格とは異なります。'),
            ('24時間騰落率', '提供元が公表するUSD建て価格の24時間変化。円の為替変動を含めた損益とは別です。'),
            ('時価総額', '価格と流通量を掛けた評価額。全保有者がその価格で売却できる金額でも、市場への累計流入額でもありません。'),
            ('出来高', '期間中に成立した取引の規模。買い注文の多さや将来の上昇を単独で示すわけではありません。'),
        )
        example_heading = 'なぜ円価格とUSD騰落率が一致しないのか'
        example = ('架空例：ドル価格が100ドル→105ドル（+5%）、為替が1ドル150円→145円となった場合、'
                   '参考円換算は15,000円→15,225円（+1.5%）です。USD騰落率が同じでも、円換算では異なります。'
                   '実際の国内取引価格の確認には対象ペア、売買側、時刻、数量、手数料が必要です。')
        note = 'これは計算例であり、現行価格や投資収益の予測ではありません。'
        guide_heading = 'さらに市場の数字を読み解く'
        sources = '公的な説明・登録に関する資料'
    else:
        title = 'What are crypto-assets? How to read the cryptocurrency price table'
        definition = ('Crypto-assets are items of economic value that can be transferred and exchanged electronically. Unlike legal tender such as the yen, '
                      'their value is not guaranteed by the state and their prices can be volatile. '
                      'In May 2020, Japan’s amended law changed the statutory Japanese term from virtual currency to crypto-asset.')
        heading = 'What do price, 24-hour change, market cap and volume mean?'
        rows = (
            ('Price (JPY)', 'Indicative yen price per unit, distinct from an executable quote on a Japanese exchange or a dealer’s buying price.'),
            ('24-hour change', 'The provider’s reported 24-hour USD price change, not the return in JPY including foreign-exchange movement.'),
            ('Market capitalisation', 'Price times circulating supply. It is neither the amount all holders could sell for nor cumulative money invested.'),
            ('Volume', 'Completed trading activity over a defined period. It does not by itself show buying pressure or predict future gains.'),
        )
        example_heading = 'Why JPY prices and USD returns can differ'
        example = ('Hypothetical example: if a USD price rises from $100 to $105 (+5%) while the exchange rate changes from ¥150 to ¥145 per dollar, '
                   'the indicative converted price moves from ¥15,000 to ¥15,225 (+1.5%). The JPY change differs from the USD change. '
                   'An executable Japanese quote requires the pair, trade side, timestamp, quantity and fees.')
        note = 'This is a calculation example, not a current price or a forecast of investment returns.'
        guide_heading = 'Explore the market data in more depth'
        sources = 'Public guidance and registration information'
    items = ''.join(f'<dt>{escape(term)}</dt><dd>{escape(description)}</dd>' for term, description in rows)
    return (f'<section id="market-basics" aria-labelledby="market-basics-title">'
            f'<header class="market-section-heading"><h2 id="market-basics-title">{escape(title)}</h2></header>'
            f'<p>{escape(definition)}</p><p>{escape(sources)}：{boj} · {fsa}</p>'
            f'<h3>{escape(heading)}</h3><dl class="market-basics-terms">{items}</dl>'
            f'{market_cap_example(market, language)}{price_feed_comparison(market, language)}'
            f'<h3>{escape(example_heading)}</h3><p>{escape(example)}{detail}</p>'
            f'<p class="market-meta">{escape(note)}</p>'
            + (f'<h3>{escape(guide_heading)}</h3><ul class="search-reports">{links}</ul>' if links else '')
            + '</section>')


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
        graph.append({'@type':'Dataset', '@id':dataset, 'url':origin + PRICE_MOVE_PAGES[language],
                      'name':'暗号資産の急騰・急落条件の過去検証' if language == 'ja' else 'Historical crypto signal study of sharp gains and losses',
                      'description':study['editorial'][language],
                      'creator':{'@type':'Organization','name':'Crypto Intelligence','url':origin + '/'},
                      'distribution':{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':study['url']}})
    return json.dumps({'@context':'https://schema.org','@graph':graph}, ensure_ascii=True).replace('<', '\\u003c')


def quantum_widget(output, origin, public, market, language):
    """First-party editorial comparison for voluntary third-party embedding."""
    topic = next((row for row in market['news']['topics'] if row['id'] == 'post-quantum'), None)
    if not topic:
        return ''
    ja = language == 'ja'
    index = int(not ja)
    base = '/' if ja else '/en/'
    path = base + 'widgets/quantum/'
    page_url = origin + base + 'quantum-readiness/'
    landing = page_url + '?utm_source=embed&utm_medium=referral&utm_campaign=quantum_widget'
    title = '暗号資産の量子耐性比較' if ja else 'Crypto quantum readiness'
    columns = ('銘柄', '対応段階', '今後の予定') if ja else ('Asset', 'Stage', 'Next steps')
    rows = []
    for row in topic['rows']:
        symbol = escape(row['symbol'])
        stage = escape(row.get('short_stage', row['stage'])[index])
        target = escape(row.get('short_target', row['target'])[index])
        rows.append(f'<tr><th scope="row">{symbol}</th><td>{stage}</td><td>{target}</td></tr>')
    headings = ''.join(f'<th scope="col">{escape(label)}</th>' for label in columns)
    note = ('公表された対応状況・目標。ネットワーク全体の安全性を保証するものではありません。' if ja else
            'Published stages and targets; not a guarantee of network-wide security.')
    cta = '詳細比較・出典を見る' if ja else 'Full comparison and sources'
    policy = 'noindex,follow' if public else 'noindex,nofollow'
    checked = '出典確認日' if ja else 'Sources checked'
    checked_on = escape(str(topic.get('reviewed_on', '')))
    document = f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{policy}">
<link rel="canonical" href="{escape(page_url, quote=True)}">
<title>{title} | Crypto Intelligence</title>
<style>
* {{box-sizing:border-box}} body {{margin:0;background:#111923;color:#eef5ff;font:14px/1.45 system-ui,sans-serif}}
main {{padding:12px;max-width:820px;margin:auto}} h1 {{font-size:18px;margin:0 0 10px}}
table {{width:100%;border-collapse:collapse;table-layout:fixed}} th,td {{text-align:left;padding:8px 5px;border-bottom:1px solid #344352;overflow-wrap:anywhere;vertical-align:top}}
th:first-child {{width:16%;color:#92d8e7}} thead th {{color:#c7d4df;font-size:12px}} small {{display:block;color:#c5d0dc;margin:10px 0}}
a {{color:#9de4ef}} .brand {{display:block;margin-top:8px;font-weight:600}}
@media(max-width:360px) {{body {{font-size:12px}} main {{padding:8px}} th,td {{padding:6px 3px}}}}
</style></head><body><main><h1>{title}</h1>
<table><thead><tr>{headings}</tr></thead><tbody>{''.join(rows)}</tbody></table>
<small>{note} · {checked}: {checked_on}</small>
<a class="brand" href="{escape(landing, quote=True)}" target="_blank" rel="noopener noreferrer">{cta} · Crypto Intelligence ↗</a>
</main></body></html>"""
    destination = output / path.strip('/') / 'index.html'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(document, encoding='utf-8')
    label = '無料で比較表を埋め込む' if ja else 'Embed this free comparison'
    instructions = ('以下のHTMLをブログやサイトのHTML欄に貼り付けてください。比較表はCIの公開データに連動します。' if ja else
                    'Paste this HTML into your website or blog. The widget follows CI’s published comparison data.')
    snippet = (f'<iframe src="{origin}{path}" title="{title}" width="100%" height="620" '
               'loading="lazy" style="border:0;max-width:820px" referrerpolicy="strict-origin-when-cross-origin"></iframe>')
    preview = '比較表プレビュー' if ja else 'Widget preview'
    return (f'<details class="source-details"><summary>{label}</summary><p>{instructions}</p>'
            f'<p>{href(path, preview)}</p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(snippet)}</pre>'
            '</details>')


def write_quantum_pages(output, origin, public, market):
    for language, title, description in (
        ('ja', '仮想通貨の量子耐性比較｜BTC・ETH・XRP・SOL・SUI',
         'Bitcoin、Ethereum、Solana、XRP Ledger、Suiの耐量子署名を、草案、試験、本番対応、鍵移行に分けて一次資料付きで比較します。'),
        ('en', 'Quantum-Resistant Crypto: BTC, ETH, XRP, SOL and SUI Compared',
         'Compare Bitcoin, Ethereum, Solana, XRP Ledger and Sui using primary sources, with separate stages for drafts, testing, mainnet support and key migration.'),
    ):
        comparison = quantum_comparison(market, language, as_table=True)
        if not comparison:
            return []
        explanation = (
            '耐量子署名は量子コンピューターによる署名の偽造に備える技術です。'
            'ネットワークが新しい署名方式を採用しても、利用者が既存の鍵や資産を安全に移行できるかは別の課題です。'
            '比較表では各ネットワークの公式発表に基づき、試験・本番対応・鍵移行の進捗を照合しています。'
            if language == 'ja' else
            'Post-quantum signatures are designed to withstand forgery by quantum computers. '
            'A network can support a new signature scheme before users have a way to move their existing keys or funds. '
            'The table compares testing, mainnet support and key migration using official project sources.')
        topic = next(row for row in market['news']['topics'] if row['id'] == 'post-quantum')
        checked = '出典確認' if language == 'ja' else 'Sources checked'
        picks = [row for row in topic['rows'] if row['symbol'] in ('BTC', 'SUI')]
        answer = ' · '.join(f'{href("#" + row["symbol"].lower(), row["symbol"])} '
                           f'{escape(row.get("short_stage", row["stage"])[0 if language == "ja" else 1])}'
                           for row in sorted(picks, key=lambda row: row['symbol']))
        answer += ('。既存の鍵で資産を守れるかは、別途、鍵の切替手順を確認します。'
                   if language == 'ja' else '. Check the key migration steps for assets held in existing accounts.')
        note_heading = '量子耐性の試験と本番運用の違い' if language == 'ja' else 'What a test tells us about production'
        note = (
            '金融庁が2026年12月16日に公表したIOSCO報告の概要は、Solanaの試験環境の一例で、'
            '耐量子署名方式を導入すると従来比で処理件数が約90%減ったと紹介しています。'
            'これはその試験条件での結果で、将来の本番性能や他チェーンの値を示すものではありません。'
            if language == 'ja' else
            'Japan’s FSA summary of an IOSCO report, published December 16, 2026, describes a Solana test '
            'in which throughput fell about 90% after a post-quantum signature scheme was introduced. '
            'The result applies to that test setup. Production performance and other networks require their own measurements.')
        evidence_url = 'https://www.fsa.go.jp/singi/ai_2026/shiryou/20261216/jimukyoku_2.pdf#page=14'
        custody = ('取引所が保管に使うアドレスを変える計画と、ネットワーク本体に耐量子署名を導入する計画は、それぞれ確認します。'
                   '例としてBinanceは、対象となるコールドウォレットで単回利用のアドレスへ移る目標を公表しました。'
                   if language == 'ja' else
                   'A custodian can change its wallet practices while a network is still developing new signatures. '
                   'For example, Binance published a target for moving eligible cold-wallet operations to single-use addresses.')
        custody_source = href('https://www.binance.com/en/blog/security/768346706624897972',
                              'Binanceの12月17日付の発表' if language == 'ja' else 'Binance’s December 17 disclosure')
        ja = language == 'ja'
        changes = (
            (SOL_UPDATE, 'Solanaは2027年2月を目標に前倒し。資産保護と取引の確定が対象です。',
             'Solana moved its asset security and finality targets to February 2027.'),
            (ZCASH_NU8, 'ZcashのNU8は本番で有効化。対応ウォレットによる公開アドレスへの資産移行が必要です。',
             'Zcash activated NU8 on mainnet. Funds must move to a transparent address using a compatible wallet.'),
            (BASE_QUANTUM, 'Baseは33の参加者で作業部会を発足。2027年の耐量子アカウントに向けた準備です。',
             'Base formed a group with 33 founding members to prepare for post-quantum accounts in 2027.'),
        )
        changes_list = ''.join(f'<li>{escape(jp if ja else en)} {href(url, "一次資料" if ja else "Primary source")}</li>'
                               for url, jp, en in changes)
        questions = (
            ('ビットコインは量子耐性がある？', 'Is Bitcoin quantum-resistant?',
             '現行の取引署名は耐量子署名へ移行していません。BIP-360は公開鍵の長期露出を抑える提案で、耐量子署名を導入する提案とは役割が異なります。',
             'Bitcoin has yet to switch its transaction signatures to a post-quantum scheme. BIP-360 reduces long-term public-key exposure and addresses a distinct part of the migration.'),
            ('対応済みなら、今のウォレットの資産も保護される？', 'Does network support protect funds in my existing wallet?',
             '対応するウォレットやアドレスの種類を確認します。Suiでは対応鍵への切替が利用者ごとに必要で、ZcashのNU8では対応する公開アドレスへ移す必要があります。',
             'Check the wallet and address type. Sui users must choose to migrate keys, while Zcash NU8 users must move funds to a compatible transparent address.'),
        )
        faq = ''.join(f'<section><h3>{escape(jp if ja else en)}</h3><p>{escape(answer_jp if ja else answer_en)}</p></section>'
                      for jp, en, answer_jp, answer_en in questions)
        updates = (f'<section id="quantum-updates"><h2>{"12月17日の主な進展" if ja else "Key changes on December 17"}</h2>'
                   f'<ul>{changes_list}</ul></section><section id="quantum-questions">'
                   f'<h2>{"量子耐性を確認するときのよくある質問" if ja else "Questions about evaluating quantum readiness"}</h2>{faq}</section>')
        body = (f'<p class="research-answer">{answer}</p><p>{checked} {timestamp(topic["reviewed_on"], language)}</p>'
                + comparison + updates + f'<p>{explanation}</p><section><h2>{note_heading}</h2><p>{note}</p><p>'
                + href(evidence_url, '金融庁の公表資料' if language == 'ja' else 'Japan FSA report summary')
                + f'</p><p>{custody} {custody_source}</p></section>'
                + f'<p>{href("/market-brief.json", "比較の引用用データ（JSONのquantum_readiness）" if ja else "Comparison data for citation (JSON, quantum_readiness)")}</p>'
                + research_footer(language, 'ci/market_topics.py', 'quantum-readiness')
                + quantum_widget(output, origin, public, market, language))
        write_page(output, origin, public, language, QUANTUM_PAGES, title, description, 'Crypto Intelligence',
                   body, search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                   breadcrumb_title='仮想通貨の量子耐性' if ja else 'Quantum readiness', updated=topic['reviewed_on'])
    return list(QUANTUM_PAGES.values())


def canonical_header_rules(origin, public):
    """Same language-specific canonical as HTML, using free static headers."""
    if not public or origin != PRODUCTION_ORIGIN:
        return ''
    return ('\n/\n  Link: <'+origin+'/>; rel="canonical"\n'
            '\n/en/\n  Link: <'+origin+'/en/>; rel="canonical"\n')


def saved_news_snapshot(index):
    """Copy only the already validated build observation, retaining its clock."""
    return {'version':1,'state':'saved_observation' if index else 'unavailable',
            'checked_at':index.get('checked_at'),'index':index or None}


NEWS_RECEIPT_LIMIT=256*1024
NEWS_RECEIPT_FIELDS=('version','checked_at','sources','edition','publication','editorial_health','news_health','run','last_scheduled','quantum')

def news_saved_projection(saved):
    """News-only fallback in the existing market payload, never price inputs."""
    unavailable={'version':1,'state':'unavailable','checked_at':None,'index':None}
    index=saved.get('index') if isinstance(saved,dict) else None
    if (not isinstance(index,dict) or saved.get('version')!=1 or saved.get('state')!='saved_observation'
            or index.get('version')!=1 or saved.get('checked_at')!=index.get('checked_at')
            or not isinstance(index.get('sources'),dict) or not isinstance(index.get('edition'),list)):
        return unavailable
    try:
        checked=datetime.fromisoformat(index['checked_at'])
        if checked.tzinfo is None:return unavailable
    except (KeyError,ValueError,TypeError):return unavailable
    projected={key:index[key] for key in NEWS_RECEIPT_FIELDS if key in index}
    # The dashboard exposes at most the latest 12 scheduled records.
    if isinstance(index.get('scheduled_history'),list):
        projected['scheduled_history']=index['scheduled_history'][-12:]
    result=saved_news_snapshot(projected)
    if len(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode())>NEWS_RECEIPT_LIMIT:
        return unavailable
    return result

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
    styles = ('world.css', 'terminal.css', 'crypto.css')
    (output / 'site.css').write_bytes(b'\n'.join(Path('web', sheet).read_bytes() for sheet in styles))
    page = page.replace('\n'.join(f'<link rel="stylesheet" href="{sheet}">' for sheet in styles),
                        '<link rel="stylesheet" href="/site.css">')
    public = os.getenv('CI_PUBLIC_BUILD') == '1'
    canonical_rules=canonical_header_rules(origin,public)
    if canonical_rules:
        headers_path=output/'_headers'
        headers=headers_path.read_text(encoding='utf-8') if headers_path.exists() else ''
        if canonical_rules not in headers:
            headers_path.write_text(headers+canonical_rules,encoding='utf-8')
    if public:
        page = page.replace('<meta name="robots" content="noindex,nofollow">\n', '')
    serve_ads = (public and origin == PRODUCTION_ORIGIN and bool(publisher)
                 and os.getenv('CI_ADSENSE_SITE_READY') == '1'
                 and os.getenv('CI_ADSENSE_CMP_PUBLISHED') == '1'
                 and os.getenv('CI_ADSENSE_REGIONS') in ('jp', 'jp-europe')
                 and AD_SLOT.fullmatch(os.getenv('CI_ADSENSE_HOME_SLOT', '')) is not None)
    if serve_ads:
        routes_path = output / '_routes.json'
        routes = json.loads(routes_path.read_text(encoding='utf-8'))
        routes['include'] = list(dict.fromkeys([*routes['include'], '/', '/en/']))
        routes_path.write_text(json.dumps(routes) + '\n', encoding='utf-8')
    if analytics and public:
        page = analytics_tag(page, analytics).replace(
            '現在、広告・アクセス解析は無効です。', 'サイト改善のためCloudflare Web Analyticsで集計します。広告は無効です。'
        ).replace('Advertising and analytics are currently disabled.',
                  'Cloudflare Web Analytics measures site usage. Advertising is disabled.')
    if serve_ads:
        page = page.replace('現在、広告・アクセス解析は無効です。', '対象地域では広告を表示する場合があります。'
                            ).replace('Advertising and analytics are currently disabled.', 'Ads may appear in supported regions.'
                            ).replace('広告は無効です。', '対象地域では広告を表示する場合があります。'
                            ).replace('Advertising is disabled.', 'Ads may appear in supported regions.')
    if slot:
        page = page.replace('id="guide-ad-slot"', f'id="guide-ad-slot" data-ad-client="ca-{publisher}" data-ad-slot="{slot}"')
    (output / 'favicon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#11243b"/><path d="M33 19H24a13 13 0 0 0 0 26h9M43 19v26" fill="none" stroke="#65e5df" stroke-width="6" stroke-linecap="round"/></svg>', encoding='utf-8')
    # Raster copy of the same existing brand mark for Search and legacy browsers.
    (output / 'favicon.ico').write_bytes(b64decode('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'))
    files = {'ja': '/', 'en': '/en/'}
    index = public_index() if market else {}
    if market:
        # Already retrieved by the public build; never another provider request.
        saved=saved_news_snapshot(index)
        (output/'news-index-saved.json').write_text(json.dumps(saved,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')

    brief = export(output, market, origin, index) if market else None
    if brief:
        feed = escape(brief['hourly_top3'], quote=True)
        eligible = sorted(spot_symbols(market['registry']['venue_notices']))
        config = json.dumps({
            'feed': brief['hourly_top3'], 'eligible': eligible,
            'portraits': [symbol for symbol in eligible if (output / 'art' / f'{symbol.lower()}.webp').is_file()],
            'slugs': market.get('ticker_slugs', {}), 'names': name_map(market['registry']),
        }, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        page = page.replace(PUBLIC_NEWS_INDEX, PUBLIC_NEWS_INDEX + ' ' + feed, 1)
        page = page.replace('<!-- initial-market -->',
                            f'<link rel="preload" href="{feed}" as="fetch" crossorigin referrerpolicy="no-referrer">\n'
                            '<link rel="preconnect" href="https://api.alternative.me" crossorigin>\n'
                            f'<script type="application/json" id="home-feed-config">{config}</script>\n'
                            '<script type="module" src="/home-feed.mjs" async></script>')
    quantum_paths = write_quantum_pages(output, origin, public, market) if market else []
    asset_paths, slugs, modified = (write_pages(output, origin, public, registry, market=market,
        news=linked_news(market, index) if market else None,
        listing_report=JAPAN_LISTING_PAGES if market and registry.get('retail_evidence') else None,
        price_report=PRICE_MOVE_PAGES if market else None) if registry is not None else ([], [], {}))
    search_paths = write_search_pages(output, origin, public, market, slugs) if market else []
    if market:
        search_paths += write_news_pages(output, origin, public, market, index)
    alternates = ''.join(f'<link rel="alternate" hreflang="{language}" href="{origin}{path}">\n'
                         for language, path in files.items())
    alternates += f'<link rel="alternate" hreflang="x-default" href="{origin}/">\n'
    verification = f'<meta name="google-adsense-account" content="ca-{publisher}">\n' if publisher else ''
    for language, path in files.items():
        url = origin + path
        tags = f'<link rel="canonical" href="{url}">\n{alternates}{verification}'
        content = page.replace('<html lang="ja">', f'<html lang="{language}">')
        if language == 'en':
            content = content.replace('国内暗号資産の現物市場、公式データ出典、観測シグナルの検証。',
                                      'Japanese crypto spot markets, official data sources and signal research.')
            content = content.replace('Crypto Intelligence | 国内暗号資産の市場分析',
                                      'Crypto Intelligence | Japan crypto market research')
            content = content.replace('href="/assets/">通貨解説一覧', 'href="/en/assets/">Crypto asset guides')
            content = re.sub(r'(data-en="([^"]+)">)[^<]+(?=</)', r'\1\2', content)
        title = ('仮想通貨・暗号資産の価格一覧（参考円）・時価総額・騰落ランキング | Crypto Intelligence' if language == 'ja'
                 else 'Crypto Prices in Japan (Indicative JPY), Market Cap & Returns | Crypto Intelligence')
        description = ('ビットコインなどの参考円価格一覧と24時間の値上がり・値下がりを比較。同時点の観測銘柄数・未集計数を明示し、時価総額、国内取引所の取扱比較、公式ニュースや過去検証へつなぐ。'
                       if language == 'ja' else
                       'Compare indicative JPY crypto prices and USD 24-hour gainers and losers. See comparable and unmeasured assets, market caps, Japanese spot access, official news and historical research.')
        tags += f'<script type="application/ld+json">{home_schema(origin, path, language, title, description, brief)}</script>\n'
        content = re.sub(r'<title>[^<]*</title>', lambda _: f'<title>{escape(title)}</title>', content, count=1)
        content = re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{escape(description, quote=True)}">', content, count=1)
        for key, value in (('og:title', title), ('og:description', description), ('og:url', url),
                           ('og:type', 'website'), ('og:site_name', 'Crypto Intelligence'),
                           ('og:locale', 'ja_JP' if language == 'ja' else 'en_US'),
                           ('og:image', origin + '/og-' + language + '.jpg'),
                           ('og:image:width', '1200'), ('og:image:height', '630'),
                           ('og:image:alt', 'Crypto Intelligence — ' + ('暗号資産の価格・市場情報' if language == 'ja' else 'Crypto price and market research'))):
            tags += f'<meta property="{key}" content="{escape(value, quote=True)}">\n'
        tags += '<meta name="twitter:card" content="summary_large_image">\n<link rel="icon" type="image/x-icon" sizes="64x64" href="/favicon.ico">\n'
        if market:
            english = language == 'en'
            content = content.replace('<div id="market-table"></div>',
                '<div id="market-table">' + render_saved_table(market, language, slugs) + '</div>')
            cards, rank_note = render_saved_gainers(output, market, language, slugs)
            if cards:
                content = content.replace('<div id="gainers-list"></div>', '<div id="gainers-list" data-saved-rank="true">'+cards+'</div>')
                content = re.sub(r'(<p id="gainers-note"[^>]*>).*?(</p>)', lambda m: re.sub(r' data-(?:ja|en)="[^"]*"','',m[1])+rank_note+m[2], content, count=1)
            content = content.replace('<div id="market-breadth-data"></div>',
                '<div id="market-breadth-data">' + render_breadth(market, language) + '</div>')
            content = content.replace('<!-- coinlore-comparison -->',coinlore_render(market,index,language))
            content = content.replace('<!-- market-period-returns -->',period_summary(market,language))
            content = content.replace('<!-- market-observation-summary -->',reader_observations(market,index,language)+home_shortcuts(language))
            links = [(f'{path}assets/{symbol.lower()}/#{topic}', symbol + ' · ' + TOPICS[topic][int(english)])
                     for symbol, topic in DISCOVERY if symbol.lower() in slugs and discovery_topic(market, symbol, topic)]
            links.insert(0, (path + '#signals/market', 'Market rankings' if english else '市場全体のランキング'))
            reports = [
                (QUANTUM_PAGES[language], 'Crypto quantum readiness' if english else '仮想通貨の量子耐性比較'),
                (PRICE_MOVE_PAGES[language], 'Signals before sharp gains and losses' if english else '仮想通貨の急騰・急落の前兆を検証'),
                (JAPAN_LISTING_PAGES[language], 'Crypto listings in Japan' if english else '国内取引所の取扱銘柄比較'),
                (NEWS_PAGES[language], 'Crypto news and official releases' if english else '暗号資産ニュース・公式発表'),
                *((EXPLAINER_PATHS[slug][language], EXPLAINER_LABELS[i][english])
                  for i, slug in enumerate(EXPLAINER_SLUGS)),
            ]
            reports = [(url, label) for url, label in reports if url in (*quantum_paths, *search_paths)]
            if PRICE_MOVE_PAGES[language] in search_paths and drawdown_report(market, language):
                reports += [(PRICE_MOVE_PAGES[language] + '#drawdown-study',
                             '30-day drawdowns and gains to recover' if english else '仮想通貨30日間の最大下落率と高値への回復率')]
            if PRICE_MOVE_PAGES[language] in search_paths and comovement_report(market, language):
                reports += [(PRICE_MOVE_PAGES[language] + '#market-comovement', 'Crypto market comovement' if english else '仮想通貨の市場連動性・同時下落')]
            if PRICE_MOVE_PAGES[language] in search_paths and btc_correlation(market,language):
                reports.append((PRICE_MOVE_PAGES[language]+'#btc-altcoin-correlation','BTC-altcoin correlation and shared up/down days' if english else 'BTCとアルトコインの相関・同時上昇下落'))
            if PRICE_MOVE_PAGES[language] in search_paths and activity_price_report(market,language):
                reports += [(PRICE_MOVE_PAGES[language] + '#activity-price','Activity ratios and price direction' if english else '出来高比と価格方向の比較')]
            if PRICE_MOVE_PAGES[language] in search_paths and return_windows_report(market,language):
                reports += [(PRICE_MOVE_PAGES[language] + '#return-windows','7-, 30- and 60-day returns' if english else '仮想通貨の7日・30日・60日騰落率')]
            if PRICE_MOVE_PAGES[language] in search_paths and volatility_report(market,language):
                reports += [(PRICE_MOVE_PAGES[language]+'#volatility','Daily volatility and large-loss days' if english else '仮想通貨のボラティリティと大幅下落日数')]
            if PRICE_MOVE_PAGES[language] in search_paths and market.get('signals', {}).get('coverage_path'):
                reports += [(PRICE_MOVE_PAGES[language] + '#current-rule-coverage', 'Recent assessment coverage' if english else '直近のシグナル判定範囲'),
                            ('/signal-evidence.csv', 'Asset-by-rule evidence (CSV)' if english else '全銘柄・条件別の判定データ（CSV）')]
            # Put existing, crawlable articles where their answers are needed;
            # keep the interactive news tab in the top-level navigation.
            if NEWS_PAGES[language] in search_paths:
                content = re.sub(r'<!-- news-report-link -->.*?<!-- /news-report-link -->',
                    lambda _: href(NEWS_PAGES[language], 'News archive' if english else 'ニュース一覧・公式発表'),
                    content, count=1)
            reading = [(JAPAN_LISTING_PAGES[language],
                        'Compare Japan exchange listings' if english else '国内取引所の取扱銘柄比較'),
                       (EXPLAINER_PATHS['japan-crypto-spot-check'][language],
                        'How to check an actual JPY quote' if english else '参考円価格と実際の取引価格の違い')]
            reading = [(url, label) for url, label in reading if url in search_paths]
            if price_feed_comparison(market,language):
                reading.append(('#price-feed-comparison','Why prices differ between feeds' if english else '価格サイトで数値が違う理由・実測比較'))
            reading.insert(0, ('#market-basics', 'How to read the price table' if english else '価格一覧の見方・用語'))
            if EXPLAINER_PATHS['japan-crypto-spot-check'][language] in search_paths:
                reading.append((EXPLAINER_PATHS['japan-crypto-spot-check'][language]+'#crypto-transfer-fees','BTC/ETH/XRP transfer fees and minimums' if english else 'BTC・ETH・XRP送金手数料と最小送付数量'))
            if coinlore_render(market,index,language):
                reading.append(('#coinlore-comparison','24h volume / market cap comparison' if english else '24時間出来高と時価総額の比率比較'))
            if return_windows_report(market,language):
                reading.append((PRICE_MOVE_PAGES[language]+'#return-windows','7-, 30- and 60-day historical returns' if english else '7日・30日・60日騰落率の比較'))
            if PRICE_MOVE_PAGES[language] in search_paths and volatility_report(market,language):
                reading.append((PRICE_MOVE_PAGES[language]+'#volatility','30-day volatility comparison' if english else '30日の値動き・ボラティリティ比較'))
            if reading:
                content = content.replace('<!-- market-reading-links -->',
                    '<nav id="market-reading-resources" aria-label="'+('Price table resources' if english else '価格一覧の関連資料')+'">'+compact_links(language,reading)+'</nav>')

            if slugs:
                reports.append((path + 'assets/', 'All asset guides' if english else '全銘柄の通貨解説'))
            links.append(('/market-brief.json', 'Market data for sharing and citation' if english else '共有・引用用の市場データ'))
            links.append((brief['hourly_top3'], 'Hourly TOP3 news and images (JSON)' if english else '毎時TOP3・ニュース・投稿画像（JSON）'))
            entries = ''.join(f'<li><a href="{escape(href, quote=True)}">{escape(label)}</a></li>' for href,label in links)
            heading = 'Market research and data' if english else '分析レポートとデータ'
            content = content.replace('<!-- research-links -->',
                f'<section id="research-links">' + research_hub(language,reports,purpose_available=len(set(slugs) & set(CORE_GUIDES)) >= 2) +
                f'{quantum_comparison(market, language)}'
                f'<details class="source-details"><summary>{heading}</summary><ul>{entries}</ul>{research_preview(brief, language)}'
                f'{market_answers(market, brief, language)}</details></section>' + market_basics(language, search_paths, market))
        destination = output / path.strip('/') / 'index.html'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content.replace('</head>', tags + '</head>'), encoding='utf-8')
    if public and (analytics or verification):
        for path in asset_paths + quantum_paths + search_paths:
            target = output / path.strip('/') / 'index.html'
            content = target.read_text(encoding='utf-8')
            if analytics:
                content = analytics_tag(content, analytics)
            if verification:
                content = content.replace('</head>', verification + '</head>', 1)
            target.write_text(content, encoding='utf-8')
    entry_paths = [*files.values(), *quantum_paths, *search_paths,
                   *write_policies(output, origin, public, analytics=bool(analytics and public), ads=serve_ads)]
    core_entries = [*entry_paths, *(path for path in asset_paths if path in ('/assets/', '/en/assets/'))]
    if quantum_paths:
        checked = next(row['reviewed_on'] for row in market['news']['topics'] if row['id'] == 'post-quantum')
        modified.update(dict.fromkeys(quantum_paths, checked))
    all_paths=[*entry_paths,*asset_paths]
    # Source-verified review date accompanies the dedicated annual records page.
    modified.update({path: ANNUAL_RECORD_REVIEW_DATE for path in ANNUAL_RECORD_PATHS.values() if path in search_paths})
    # Use actual source/verified editorial dates, never deployment time.
    modified=merge_dates(all_paths,modified,(market or {}).get('built_at'))
    write_sitemaps(output, origin, all_paths, slugs, core_entries, modified)
    # Publisher verification is independent of loading advertising scripts.
    (output / 'ads.txt').write_text(
        f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n' if publisher else '# No authorized sellers configured.\n',
        encoding='utf-8')
    robots = 'User-agent: *\nDisallow: /\n'
    if public:
        robots = 'User-agent: *\nAllow: /\n' + ''.join(f'Sitemap: {url}\n' for url in sitemap_locations(origin))
    (output / 'robots.txt').write_text(robots, encoding='utf-8')
    return slugs
