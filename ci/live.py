"""Check the connected Pages production revision, index routes and data."""
import csv
import gzip
import io
import json
import re
import sys
import time
from html.parser import HTMLParser
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from xml.etree import ElementTree

from ci.seo_audit import Page
from ci.seo_lastmod import verify_dates
from ci.asset_pages import (SYMBOL, asset_reference_coverage, reference_archive_count,
                            reference_directory_summary, asset_access_quick, asset_access_search_metadata)
from ci.jpy_price_check import render as jpy_price_sources
from ci.network_fee_compare import render as network_fee_observations, matched_rows as measured_network_fee_rows, asset_summary as measured_network_fee_summary
from ci.transfer_cost import render as transfer_calculator
from ci.turnover_followthrough import summarize as turnover_followthrough, render as followthrough_report
from ci.turnover_position import turnover_rank_rows, ranked_asset_link, TURNOVER_FIELDS, TURNOVER_CSV, turnover_csv_rows, turnover_dataset
from ci.explainer_guides import ANNUAL_RECORD_PATHS, annual_trade_records, annual_records_teaser, turnover_rank, GUIDE_ROUTES, PATHS as EXPLAINER_PATHS, SLUGS as EXPLAINER_SLUGS, published_currency_example, official_fee_comparison, aligned_currency_comparison, minimum_order_comparison, crypto_transfer_fee_comparison, observed_minimum_order_values, jpy_withdrawal_comparison
from ci.market_topics import QUANTUM
from ci.market_comovement import comovement_report
from ci.activity_price import report as activity_price_report
from ci.volume_direction_example import report as volume_direction_case, guide_reference as volume_direction_reference
from ci.planned_access import render as planned_access_projection
from ci.return_windows import report as return_windows_report
from ci.drawdown_report import drawdown_report, select_window, path_episode, episode_fields
from ci.close_extremes import render as close_extremes, compute as extreme_data
from ci.volatility_report import report as volatility_report
from ci.asset_price_reference import render as price_reference
from ci.asset_data_status import status as asset_data_status
from ci.asset_risk import compute as risk_study, report as asset_risk_report
from ci.btc_coinlore_daily import read as read_btc_daily, report as btc_daily_report
from ci.btc_comovement import render as btc_correlation
from ci.coinlore_view import render as coinlore_render
from ci.market_breadth import render_breadth
from ci.reader_hub import market_pulse
from ci.reviewed_news import independent_edition
from ci.news_timing import canonical_receipts
from ci.price_source_comparison import render as price_feed_comparison
from ci.market_search import asset_search_names
from ci.market_periods import period_payload, period_summary
from ci.reference_archive import MAX_BYTES as REFERENCE_BYTES, coverage as reference_coverage, last_saved
from ci.search_pages import (JAPAN_LISTING_PAGES, NEWS_PAGES, PRICE_MOVE_PAGES, LISTING_CSV,
                             LISTING_FIELDS, listing_evidence_rows, listing_mode_distribution, recovery_regime_evidence, year_end_withdrawal_schedule, planned_delisting_schedule, surge_quick_answer, operator_breadth_report, multi_asset_compare, multi_asset_evidence, multi_asset_coverage_plan)
from ci.site import (CORE_GUIDES, PRODUCTION_ORIGIN, QUANTUM_PAGES, SITEMAP_GROUPS, SITEMAP_INDEX, SITEMAP_MIRROR,
                     SITEMAP_XML_MIRROR, market_cap_example, sitemap_locations, news_saved_projection)
from ci.home_simple import render_saved_table, render_saved_gainers
from ci.asset_visual_use import render as visual_use
from ci.refresh_receipt import read as read_refresh_receipt
from ci.turnover import MAX_BYTES as TURNOVER_BYTES, coverage as turnover_coverage

ORIGIN = PRODUCTION_ORIGIN
MAX_BYTES = 8 * 1024 * 1024
SEARCH_CONSOLE = 'google220f539104775fea.html'
SITEMAP_BYTES = 512 * 1024
CORE_BYTES = 8 * 1024
GOOGLEBOT = 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'
INSPECTION = 'Mozilla/5.0 (compatible; Google-InspectionTool/1.0;)'
BINGBOT = 'Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)'


def request(path, revision=None, *, media_type=None, user_agent=None, method='GET'):
    url = f'{ORIGIN}{path}' + (f'?revision={revision}' if revision else '')
    headers = {'User-Agent': user_agent or
               'Crypto-Intelligence-Release-Check/1.0 (+https://github.com/Mike05102/crypto-intelligence)'}
    if revision:
        headers['Cache-Control'] = 'no-cache'
    with urlopen(Request(url, headers=headers, method=method), timeout=12) as response:
        if response.status != 200 or not response.url.startswith(ORIGIN + '/'):
            raise ValueError(f'Unexpected response for {path}')
        if media_type and (response.url != url or response.headers.get_content_type() != media_type
                           or response.headers.get_content_charset() != 'utf-8'
                           or response.headers.get('CF-Mitigated') == 'challenge'):
            raise ValueError(f'Unexpected crawl response for {path}')
        for value in response.headers.get_all('X-Robots-Tag', []):
            if re.search(r'\b(noindex|nofollow|none)\b', value, re.I):
                raise ValueError(f'Unexpected crawl restriction on {path}')
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError(f'Oversized response for {path}')
        return body, response.headers


def get(path, revision=None, *, media_type=None, user_agent=None):
    return request(path, revision, media_type=media_type, user_agent=user_agent)[0]


def crawl_file(path, media_type):
    body, headers = request(path, media_type=media_type, user_agent=GOOGLEBOT)
    tag = headers.get('ETag')
    cache = headers.get('Cache-Control', '')
    if not tag or 'max-age=300' not in cache or 'must-revalidate' not in cache or 'no-store' in cache:
        raise ValueError(f'Unexpected crawl cache policy on {path}')
    body.decode('utf-8', 'strict')
    empty, head = request(path, media_type=media_type, user_agent=GOOGLEBOT, method='HEAD')
    if empty or head.get('ETag') != tag:
        raise ValueError(f'Googlebot profile GET and HEAD disagree on {path}')
    for agent in (None, INSPECTION, BINGBOT):
        other, other_headers = request(path, media_type=media_type, user_agent=agent)
        empty, head = request(path, media_type=media_type, user_agent=agent, method='HEAD')
        if body != other or other_headers.get('ETag') != tag or empty or head.get('ETag') != tag:
            raise ValueError(f'GET and HEAD or crawler identities disagree on {path}')
    return body


def sitemap_urls(body, budget, *, index=False):
    if len(body) > budget or not body.startswith(b'<?xml version="1.0" encoding="UTF-8"?>'):
        raise ValueError('Unexpected sitemap size or encoding')
    sitemap = ElementTree.fromstring(body)
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    if sitemap.tag != namespace + ('sitemapindex' if index else 'urlset'):
        raise ValueError('Unexpected sitemap document')
    child = 'sitemap' if index else 'url'
    locations = [node.text for node in sitemap.findall(f'{namespace}{child}/{namespace}loc')]
    if not locations or any(url is None for url in locations) or len(set(locations)) != len(locations):
        raise ValueError('Missing or repeated sitemap URL')
    return set(locations)


def verify_listing_modes(page, csv_rows, language):
    """Read static row data and compare the visible summary to the CSV evidence."""
    class Modes(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'tr' and 'data-listing-symbol' in attrs:
                self.rows.append((attrs['data-listing-symbol'], attrs.get('data-listing-mode')))

    parser = Modes()
    parser.feed(page)
    expected = []
    for row in csv_rows:
        book = int(row[3] or 0) > 0
        dealer = int(row[4] or 0) > 0 or int(row[5] or 0) > 0
        category = ('both' if dealer else 'book_only') if book else ('dealer_only' if dealer else 'unconfirmed')
        expected.append((row[0], category))
    if parser.rows != expected:
        raise ValueError('Spot-mode filter rows differ from the published listing evidence')
    summary = listing_mode_distribution((mode for _, mode in expected), language)
    if not summary or summary not in page or 'id="listing-mode"' not in page:
        raise ValueError('Missing or mismatched static spot-mode comparison')
    # Keep the primary lookup ahead of the supporting analytical sections.
    order = [page.find(f'id="{name}"') for name in ('assets-in-japan', 'listing-filter', 'listing-assets',
                                                     'listing-data', 'listing-mode-summary', 'registered-operators',
                                                     'listing-research-context')]
    if min(order) < 0 or order != sorted(set(order)) or 'href="#assets-in-japan"' not in page:
        raise ValueError('The searchable listings must precede supporting reports')


def verify_listing_operator_modes(page, evidence):
    """Exact per-operator select and row modes, independently from HTML aggregates."""
    class OperatorRows(HTMLParser):
        def __init__(self):super().__init__();self.symbol=None;self.select=False;self.options=[];self.rows={}
        def handle_starttag(self,tag,attrs):
            attrs=dict(attrs)
            if tag=='select' and attrs.get('id')=='listing-operator':self.select=True
            if tag=='option' and self.select:self.options.append(attrs.get('value'))
            if tag=='tr':self.symbol=attrs.get('data-listing-symbol')
            if tag=='li' and attrs.get('data-listing-operator-id'):
                key=(self.symbol,attrs['data-listing-operator-id'])
                if key in self.rows:raise ValueError('Duplicate operator asset evidence')
                self.rows[key]=attrs.get('data-listing-operator-mode')
        def handle_endtag(self,tag):
            if tag=='select':self.select=False
            if tag=='tr':self.symbol=None
    parsed=OperatorRows();parsed.feed(page)
    expected={}
    for operator in evidence:
        for symbol,modes in operator['assets'].items():
            book=bool(modes.get('order_book'));dealer=bool(modes.get('dealer') or modes.get('brokered_dealer'))
            category=('both' if dealer else 'book_only') if book else ('dealer_only' if dealer else 'unconfirmed')
            expected[(symbol,operator['id'])]=category
    if parsed.options!=['']+[row['id'] for row in evidence] or parsed.rows!=expected:
        raise ValueError('Operator-specific listing filters differ from source-linked venue evidence')
    return len(expected)


def canonical_crawl_identity(page, route):
    """Index-critical HTML from a canonical URL, not a revision query view."""
    p = Page(page)
    ja = not route.startswith('/en/')
    expected = {'ja': ORIGIN + (route if ja else route[3:]),
                'en': ORIGIN + ('/en' + route if ja else route)}
    expected['x-default'] = expected['ja']
    if (p.language != ('ja' if ja else 'en') or p.canonical != [ORIGIN + route]
            or p.alternates != expected or not p.title.strip() or not p.description.strip()
            or not any(heading.strip() for heading in p.h1) or not p.schema
            or re.search(r'\b(noindex|nofollow|none)\b',p.robots,re.I)):
        raise ValueError(f'Canonical crawl document is incomplete on {route}')
    # Internal static links matter for discovery. Data-specific external links
    # may vary between concurrent legitimate data updates.
    links = sorted({urlsplit(href).path for href in p.links
                    if href.startswith('/') and not href.startswith('//') and urlsplit(href).path})
    return p.language,p.title,p.description,tuple(p.h1),links


def verify_canonical_profile(route, expected_page, agent):
    # Labels are simulated request profiles, not proof of an authenticated
    # Google crawler or index registration. No spoofed IP or challenge bypass.
    expected = canonical_crawl_identity(expected_page,route)
    body = get(route,media_type='text/html',user_agent=agent).decode('utf-8','strict')
    if canonical_crawl_identity(body,route) != expected:
        raise ValueError(f'Canonical HTML profile differs from the release document on {route}')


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


def fetch_sitemap_mirror(url, media_types):
    request = Request(url, headers={'Accept': ', '.join(media_types)})
    with urlopen(request, timeout=12) as response:
        if (response.status != 200 or response.url != url
                or response.headers.get_content_type() not in media_types
                or response.headers.get_content_charset() != 'utf-8'
                or response.headers.get('CF-Mitigated') == 'challenge'
                or any(re.search(r'\b(noindex|nofollow|none)\b', value, re.I)
                       for value in response.headers.get_all('X-Robots-Tag', []))):
            raise ValueError(f'Unexpected independent sitemap response: {url}')
        body = response.read(SITEMAP_BYTES + 1)
        if len(body) > SITEMAP_BYTES:
            raise ValueError(f'Independent sitemap exceeds its size limit: {url}')
        return body


def verify_pending_editorial_overlay(saved_index):
    """Confirm all six public formats only until pending reviews enter raw.

    Public news endpoints are deliberately nonindexable projections. This does
    not invoke any external news/provider collection or change source clocks.
    """
    checked_at=saved_index.get('checked_at')
    if not checked_at:return
    now=datetime.now(timezone.utc);checked=datetime.fromisoformat(checked_at)
    pending=[row for row in independent_edition(now) if datetime.fromisoformat(row['first_retrieved_at'])>checked]
    if not pending:return
    url=ORIGIN+'/news/?format=edition'
    with urlopen(Request(url,headers={'Cache-Control':'no-cache','User-Agent':'Crypto-Intelligence-Release-Check/1.0'}),timeout=12) as response:
        if response.status!=200 or response.url!=url or response.headers.get_content_type()!='application/json' or 'noindex' not in response.headers.get('X-Robots-Tag',''):
            raise ValueError('Independent editorial JSON projection unavailable')
        body=response.read(256*1024+1);observed=response.headers.get('X-CI-News-Checked')
    if len(body)>256*1024:raise ValueError('News editorial projection too large')
    edition=json.loads(body);rows=edition['edition'];receipt=edition['checked_at']
    if receipt!=observed or not checked<=datetime.fromisoformat(receipt)<=now or len({row['url'] for row in rows})!=len(rows) or len(rows)>12:
        raise ValueError('Independent editorial projection changed raw clock or has duplicate URLs')
    expected={row['url']:row for row in rows}
    for article in pending:expected[article['url']]=article
    selected=sorted(expected.values(),key=lambda row:(row['date'],bool(row.get('priority')),row['url']),reverse=True)[:12]
    if rows!=selected:raise ValueError('Independent primary-source facts not correctly included in the public edition')
    reasons={};receipts=canonical_receipts(receipt,(),rows,diagnostics=reasons)
    if not all(receipts.values()):raise ValueError('Independent editorial six-route mismatch: '+str(reasons))
    print('Verified independent review and original raw receipt across six public routes:',receipt,reasons)


def verify(revision):
    snapshot = json.loads(get('/snapshot.json', revision))
    if snapshot.get('revision') != revision:
        raise ValueError(f"Waiting for {revision}; current revision={snapshot.get('revision')}")
    if snapshot.get('refresh') != read_refresh_receipt():
        raise ValueError('Published refresh attribution differs from the committed record')
    ads = get('/ads.txt', revision, media_type='text/plain').decode()
    publisher = re.fullmatch(r'google\.com, (pub-[0-9]{16}), DIRECT, f08c47fec0942fa0\n', ads)
    if not (ads == '# No authorized sellers configured.\n' or publisher):
        raise ValueError('Invalid ads.txt')
    account_tag = re.compile(r'<meta name="google-adsense-account" content="ca-(pub-[0-9]{16})">')
    expected_account = [publisher[1]] if publisher else []
    entry_pages = {}
    for route, language in (('/', 'ja'), ('/en/', 'en')):
        page = get(route, revision).decode('utf-8')
        entry_pages[language] = page
        if f'<html lang="{language}">' not in page or f'<link rel="canonical" href="{ORIGIN}{route}">' not in page:
            raise ValueError(f'Language/canonical mismatch on {route}')
        # The legacy query remains a compatible static URL; both HTTP and HTML
        # identify the same canonical without enabling home Pages Functions.
        for alias in (route,route+'?view=rankings'):
            for method in ('GET','HEAD'):
                body,headers=request(alias,method=method)
                links=headers.get_all('Link',[])
                canonical=f'<{ORIGIN}{route}>; rel="canonical"'
                if not any(canonical in value for value in links):
                    raise ValueError(f'Missing static canonical Link on {alias} {method}')
                if method=='GET' and f'<link rel="canonical" href="{ORIGIN}{route}">' not in body.decode('utf-8'):
                    raise ValueError(f'Conflicting HTML canonical on {alias}')
        if 'noindex,nofollow' in page:
            raise ValueError(f'Unexpected noindex on {route}')
        title = '24時間上昇率 TOP3' if language == 'ja' else 'Top 3 24-hour gainers'
        if not re.search(r'<h2 id="gainers-title"[^>]*>' + title + r'</h2>', page) or not (
                0 <= page.find('id="market-gainers"') < page.find('class="market-overview"')):
            raise ValueError(f'The home gainers section is missing or misplaced on {route}')
        if 'id="market-order"' not in page or not all(f'<option value="{mode}"' in page for mode in ('cap','up','down')):
            raise ValueError(f'Missing accessible market order controls on {route}')
        if ('id="research-links"' not in page or f'href="{route}#signals/market"' not in page
                or 'id="research-path-title"' not in page or f'href="{route}?view=rankings#signals/BTC/chart"' in page):
            raise ValueError(f'Market research and canonical ranking links are missing on {route}')
        if ('id="home-shortcuts"' not in page or 'data-home-jump="prices" href="#market-table"' not in page
                or 'data-home-jump="research" href="#research-links"' not in page
                or 'id="market-reading-resources"' not in page or 'class="reader-more"' not in page):
            raise ValueError(f'Missing compact home navigation on {route}')
        if not all(f'data-research-path="{key}"' in page for key in ('market','access','history','assets')):
            raise ValueError(f'Reader research paths are missing on {route}')
        if ('id="market-basics"' not in page or 'href="#market-basics"' not in page
                or 'https://www.boj.or.jp/about/education/oshiete/money/c27.htm' not in page
                or '15,225' not in page or '+1.5%' not in page
                or f'href="{EXPLAINER_PATHS["japan-crypto-spot-check"][language]}"' not in page):
            raise ValueError(f'The bilingual market basics and pricing explanation are missing on {route}')
        if ('id="spike-study"' not in page or 'href="/spike-research.json"' not in page
                or 'href="/market-brief.json"' not in page):
            raise ValueError(f'Spike study is missing from initial HTML on {route}')
        if not all(f'id="{anchor}"' in page for anchor in ('retail-answer','turnover-answer',
                   'holder-answer','supply-answer','quantum-comparison','spike-replication')):
            raise ValueError(f'Citable answers are missing from {route}')
        if f'href="{QUANTUM_PAGES[language]}"' not in page:
            raise ValueError(f'The topic page is not linked from {route}')
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])['@graph']
        dataset = next(item for item in graph if item['@type'] == 'Dataset')
        if (dataset['distribution']['contentUrl'] != ORIGIN + '/spike-research.json'
                or dataset['url'] != ORIGIN + PRICE_MOVE_PAGES[language]):
            raise ValueError(f'Structured dataset does not match the cited study on {route}')
        if account_tag.findall(page) != expected_account:
            raise ValueError(f'Publisher verification differs from ads.txt on {route}')
        if re.search(r'<script[^>]+(?:adsbygoogle|googleadservices|googlesyndication|fundingchoices)', page, re.I):
            raise ValueError(f'Unexpected live advertising integration on {route}')
    for alias in ('/ja', '/ja/'):
        if get(alias, revision).decode('utf-8') != entry_pages['ja']:
            raise ValueError(f'Japanese citation alias does not resolve to the home page: {alias}')
    sitemap_body = crawl_file('/sitemap.xml', 'application/xml')
    if sitemap_body != get('/sitemap.xml/', media_type='application/xml', user_agent=GOOGLEBOT):
        raise ValueError('The sitemap alias did not serve the sitemap')
    urls = sitemap_urls(sitemap_body, SITEMAP_BYTES)
    core_body = crawl_file('/sitemap-core.xml', 'application/xml')
    core_urls = sitemap_urls(core_body, CORE_BYTES)
    text = crawl_file('/sitemap.txt', 'text/plain')
    lines = text.decode('utf-8').splitlines()
    if len(text) > SITEMAP_BYTES or not text.endswith(b'\n') or set(lines) != urls or len(lines) != len(urls):
        raise ValueError('Text sitemap differs from the complete sitemap')
    policies = {'/privacy/', '/en/privacy/', '/terms/', '/en/terms/'}
    slugs = snapshot.get('guide_slugs', [])
    if not slugs or any(slug.lower() != slug or not SYMBOL.fullmatch(slug.upper()) for slug in slugs):
        raise ValueError('Unexpected static guide coverage')
    base_paths = {'/assets/', '/en/assets/'}
    guide_paths = {base + slug + '/' for base in base_paths for slug in slugs}
    quantum_routes = set(QUANTUM_PAGES.values())
    research_routes = set(PRICE_MOVE_PAGES.values()) | set(JAPAN_LISTING_PAGES.values())
    news_routes = set(NEWS_PAGES.values())
    expected_routes = {'/', '/en/'} | policies | base_paths | guide_paths | quantum_routes | research_routes | news_routes | GUIDE_ROUTES
    if urls != {ORIGIN + route for route in expected_routes}:
        raise ValueError('Sitemap language URLs mismatch')
    index_urls = sitemap_urls(crawl_file('/' + SITEMAP_INDEX, 'application/xml'), CORE_BYTES, index=True)
    if index_urls != {f'{ORIGIN}/{name}' for name in SITEMAP_GROUPS}:
        raise ValueError('Sitemap index does not point to the expected files')
    groups = (expected_routes - guide_paths,
              {route for route in guide_paths if route.startswith('/assets/')},
              {route for route in guide_paths if route.startswith('/en/assets/')})
    sitemap_variants=[core_body]
    for name, paths in zip(SITEMAP_GROUPS, groups):
        body = get('/' + name, media_type='application/xml', user_agent=GOOGLEBOT)
        sitemap_variants.append(body)
        if sitemap_urls(body, SITEMAP_BYTES) != {ORIGIN + route for route in paths}:
            raise ValueError(f'Unexpected URLs in {name}')
    core_routes = {'/', '/en/'} | policies | base_paths | quantum_routes | research_routes | news_routes | GUIDE_ROUTES | {
        base + slug + '/' for base in base_paths for slug in CORE_GUIDES if slug in slugs}
    if core_urls != {ORIGIN + route for route in core_routes}:
        raise ValueError('Core sitemap routes mismatch')
    reference_fx = json.loads(get('/reference-fx.json', revision))
    market = json.loads(get('/market.json', revision))
    network_fee_lookup={r['symbol']:r for r in measured_network_fee_rows(market)}
    turnover_positions=turnover_rank_rows(market,slugs)
    listing_pages = {}
    research_pages = {}
    asset_pages = {}
    for route in sorted(core_routes - {'/', '/en/'}):
        page = get(route, revision).decode('utf-8')
        language = 'en' if route.startswith('/en/') else 'ja'
        if f'<html lang="{language}">' not in page or f'<link rel="canonical" href="{ORIGIN}{route}">' not in page:
            raise ValueError(f'Policy language/canonical mismatch on {route}')
        if 'noindex,nofollow' in page:
            raise ValueError(f'Unexpected noindex on {route}')
        if route not in policies and account_tag.findall(page) != expected_account:
            raise ValueError(f'Publisher verification differs from ads.txt on {route}')
        if route in base_paths or route in guide_paths:
            asset_pages[route] = page
        if route in base_paths and any(f'href="{route}{slug}/"' not in page for slug in slugs):
            raise ValueError(f'Missing guide link on {route}')
        if route in quantum_routes:
            other = 'ja' if language == 'en' else 'en'
            if (f'rel="alternate" hreflang="{other}" href="{ORIGIN}{QUANTUM_PAGES[other]}"' not in page
                    or '<table class="quantum-table">' not in page
                    or any(f'id="{row["symbol"].lower()}"' not in page or f'href="{row["url"]}"' not in page
                           for row in QUANTUM['rows'])):
                raise ValueError(f'The quantum-readiness comparison is incomplete on {route}')
        if route in research_routes:
            counterpart = route[3:] if language == 'en' else '/en' + route
            other = 'ja' if language == 'en' else 'en'
            if (f'rel="alternate" hreflang="{other}" href="{ORIGIN}{counterpart}"' not in page
                    or '<table class="search-report-table">' not in page
                    or f'href="{route}"' not in entry_pages[language]):
                raise ValueError(f'The research report is incomplete or unlinked on {route}')
        if route in PRICE_MOVE_PAGES.values():
            research_pages[language] = page
        if route in JAPAN_LISTING_PAGES.values():
            listing_pages[language] = page
            match=re.search(r'<script type="application/ld\+json">(.*?)</script>',page,re.S)
            graph=json.loads(match[1])['@graph'] if match else []
            evidence=next((item for item in graph if item['@type']=='Dataset'),{})
            if (f'href="{LISTING_CSV}" download' not in page
                    or evidence.get('distribution',{}).get('contentUrl')!=ORIGIN+LISTING_CSV):
                raise ValueError(f'Missing documented spot-access CSV or Dataset on {route}')
        if route in JAPAN_LISTING_PAGES.values():
            projection=planned_access_projection(market["registry"],market["built_at"],language)
            if (projection and projection not in page) or (not projection and 'id="planned-access-projection"' in page):
                raise ValueError(f"Conditional listing access projection differs from published observations on {route}")
        if route in JAPAN_LISTING_PAGES.values() and planned_delisting_schedule(language) not in page:
            raise ValueError(f"Announced delisting and transfer schedule missing or different on {route}")
        if route in JAPAN_LISTING_PAGES.values() and year_end_withdrawal_schedule(language) not in page:
            raise ValueError(f'Published dated withdrawal comparison differs from verified editorial evidence on {route}')
        if route in JAPAN_LISTING_PAGES.values() and f'href="{ANNUAL_RECORD_PATHS[language]}"' not in page:
            raise ValueError(f'Annual transaction records are not linked from listings on {route}')
        if route in ANNUAL_RECORD_PATHS.values():
            counterpart = ANNUAL_RECORD_PATHS['ja' if language == 'en' else 'en']
            other = 'ja' if language == 'en' else 'en'
            parent = EXPLAINER_PATHS[EXPLAINER_SLUGS[2]][language]+'#annual-trade-records'
            if (annual_trade_records(language) not in page
                    or f'href="{parent}"' not in page
                    or f'rel="alternate" hreflang="{other}" href="{ORIGIN}{counterpart}"' not in page):
                raise ValueError(f'Annual records comparison, reciprocal link or hreflang mismatch on {route}')
        if route in GUIDE_ROUTES and route not in ANNUAL_RECORD_PATHS.values():
            counterpart = route[3:] if language == 'en' else '/en' + route
            parent = ('/en' if language == 'en' else '') + (
                '/price-move-research/' if route.endswith('/crypto-volume-spike/') else '/japan-crypto-listings/')
            if route.endswith('/crypto-order-book-liquidity/'):
                parent = EXPLAINER_PATHS[EXPLAINER_SLUGS[2]][language]
            other = 'ja' if language == 'en' else 'en'
            if (f'href="{route}"' not in entry_pages[language]
                    or f'rel="alternate" hreflang="{other}" href="{ORIGIN}{counterpart}"' not in page
                    or not any(f'href="{parent}{suffix}"' in page for suffix in ('', '#volume-surge', '#spot-modes'))):
                raise ValueError(f'Editorial guide is missing a reciprocal or contextual link on {route}')
        if route == EXPLAINER_PATHS[EXPLAINER_SLUGS[0]][language]:
            ranking = turnover_rank(market,language,slugs)
            if (ranking and ranking not in page) or (not ranking and 'id="turnover-ratio-ranking"' in page):
                raise ValueError(f'Turnover ranking differs from public source observations on {route}')
            match=re.search(r'<script type="application/ld\+json">(.*?)</script>',page,re.S)
            graph=json.loads(match[1])['@graph'] if match else []
            dataset=next((item for item in graph if item['@type']=='Dataset'),{})
            if dataset!=turnover_dataset(market,slugs,ORIGIN,language):
                raise ValueError(f'Turnover dataset metadata differs on {route}')
            if ranking and f'href="{TURNOVER_CSV}" download' not in page:
                raise ValueError(f'Missing complete turnover CSV download on {route}')
            report=followthrough_report(market,language)
            if (report and report not in page) or (not report and 'id="turnover-followthrough"' in page):
                raise ValueError(f'Prospective turnover report differs on {route}')
            example = volume_direction_reference(market,language)
            if (example and example not in page) or (not example and 'id="volume-direction-example-link"' in page):
                raise ValueError(f'Volume direction guide example mismatch on {route}')
        if route == EXPLAINER_PATHS[EXPLAINER_SLUGS[2]][language]:
            if annual_records_teaser(language) not in page or annual_trade_records(language) in page:
                raise ValueError(f'Annual records old anchor missing a direct link or repeats full comparison on {route}')
            if network_fee_observations(market,language) not in page:
                raise AssertionError('network fee observations differ from published market')
            if jpy_price_sources(market,language) not in page:
                raise ValueError(f'Official domestic price links or same-FX comparison differ on {route}')
            values = observed_minimum_order_values(language, market)
            if (values and values not in page) or (not values and 'id="observed-minimum-order-values"' in page):
                raise ValueError(f'Minimum order indicative values disagree with saved observations on {route}')
            if jpy_withdrawal_comparison(language) not in page:
                raise ValueError(f'Official JPY bank withdrawal fee comparison missing or different on {route}')
            if crypto_transfer_fee_comparison(language) not in page:
                raise ValueError(f'Official crypto external transfer fee comparison missing or different on {route}')
            if transfer_calculator(market,language) not in page:
                raise ValueError(f'Transfer calculator inputs do not match public observations on {route}')
            if minimum_order_comparison(language) not in page:
                raise ValueError(f'Official minimum spot order comparison missing or different on {route}')
            if official_fee_comparison(language) not in page:
                raise ValueError(f'Official fee comparison missing or different on {route}')
            aligned = aligned_currency_comparison(language,reference_fx,slugs)
            if (aligned and aligned not in page) or (not aligned and 'id="aligned-fx-returns"' in page):
                raise ValueError(f'Aligned FX comparison differs from public observations on {route}')
            expected = published_currency_example(language, reference_fx, slugs)
            if (expected and expected not in page) or (not expected and 'id="observed-fx-comparison"' in page):
                raise ValueError(f'FX comparison does not reconcile with the published dataset on {route}')
        if route in news_routes:
            other = 'ja' if language == 'en' else 'en'
            if (f'rel="alternate" hreflang="{other}" href="{ORIGIN}{NEWS_PAGES[other]}"' not in page
                    or '"CollectionPage"' not in page or f'href="{route}"' not in entry_pages[language]
                    or '/site.css' not in page):
                raise ValueError(f'The official news page is incomplete or unlinked on {route}')
        if route in guide_paths:
            counterpart = route[3:] if language == 'en' else '/en' + route
            other = 'ja' if language == 'en' else 'en'
            if (f'rel="alternate" hreflang="{other}" href="{ORIGIN}{counterpart}"' not in page or
                    f'href="{counterpart}"' not in page or 'name="description"' not in page):
                raise ValueError(f'Guide metadata or its language link is missing on {route}')
            if route in {'/assets/btc/', '/en/assets/btc/'} and (
                    'class="asset-evidence"' not in page or '<time datetime=' not in page or '#signals/BTC/chart' not in page):
                raise ValueError(f'BTC observations are missing from initial HTML on {route}')
        if route in {'/assets/lsk/', '/en/assets/lsk/', '/assets/zil/', '/en/assets/zil/'}:
            source, evidence = (('https://lisk.com/lsk-token/disclosure/', '294,770,639.12') if '/lsk/' in route else
                                ('https://www.zilliqa.com/migration.html', '2026-12-27'))
            if ('id="migration-status"' not in page or source not in page or evidence not in page):
                raise ValueError(f'Current network migration disclosure missing on {route}')
        if route in {f'{prefix}/assets/{asset}/' for prefix in ('','/en') for asset in ('gala','iost','dep')}:
            if 'id="protocol-case-study"' not in page or 'datetime="2026-12-27"' not in page:
                raise ValueError(f'Protocol case study missing on {route}')
    # Check direct canonical HTML without a revision query, in addition to
    # sitemap/robots checks. Sample the two languages and three major entry types.
    profiles = (('/',entry_pages['ja']),('/en/',entry_pages['en']),
                ('/assets/',asset_pages['/assets/']),('/en/assets/',asset_pages['/en/assets/']),
                (JAPAN_LISTING_PAGES['ja'],listing_pages['ja']),
                (JAPAN_LISTING_PAGES['en'],listing_pages['en']))
    for route,page in profiles:
        verify_canonical_profile(route,page,GOOGLEBOT)
    # The official URL Inspection fetch has its own request identity.
    for route,page in profiles[:2]:
        verify_canonical_profile(route,page,INSPECTION)
    print('Canonical HTML crawl profiles: Googlebot 6, InspectionTool 2; index registration not measured.')
    for language in ('ja','en'):
        base = '/' if language == 'ja' else '/en/'
        for symbol in ('btc','eth','xrp','sol','ada','doge'):
            route = base+'assets/'+symbol+'/'
            if route in asset_pages and (f'id="major-asset-comparison-link"' not in asset_pages[route]
                    or f'href="{base}assets/#asset-purpose-compare"' not in asset_pages[route]):
                raise ValueError(f'Major asset comparison is not reachable contextually from {route}')
    robots = crawl_file('/robots.txt', 'text/plain').decode()
    if (re.findall(r'^Sitemap:\s*(.+)$', robots, re.M | re.I) != sitemap_locations(ORIGIN)
            or re.search(r'^Disallow:', robots, re.M | re.I)):
        raise ValueError('Public crawl rules do not match the sitemap')
    if fetch_sitemap_mirror(SITEMAP_MIRROR, ('text/plain',)) != text:
        raise ValueError('The independent text sitemap does not match production')
    # GitHub Raw can label XML as plain text. Validate the sitemap document and URLs separately.
    mirror_xml = fetch_sitemap_mirror(SITEMAP_XML_MIRROR, ('application/xml', 'text/xml', 'text/plain'))
    if sitemap_urls(mirror_xml, SITEMAP_BYTES) != urls:
        raise ValueError('The independent XML sitemap does not match production')
    if get('/' + SEARCH_CONSOLE, revision) != (Path('web') / SEARCH_CONSOLE).read_bytes():
        raise ValueError('Search Console verification file differs from the committed file')
    verify_missing_sitemap()
    print('Verified source/editorial lastmod dates:',verify_dates(sitemap_body,sitemap_variants,ORIGIN,market['built_at']))
    # This is intentionally nonindexable saved data, unlike canonical HTML.
    saved_url=ORIGIN+'/news-index-saved.json?revision='+revision
    with urlopen(Request(saved_url,headers={'User-Agent':'Crypto-Intelligence-Release-Check/1.0','Cache-Control':'no-cache'}),timeout=12) as response:
        if response.status!=200 or response.url!=saved_url or 'noindex' not in response.headers.get('X-Robots-Tag',''):
            raise ValueError('Saved news receipt is not served with its nonindexable policy')
        saved_body=response.read(512*1024+1)
    if len(saved_body)>512*1024:raise ValueError('Saved news receipt exceeds its data budget')
    saved=json.loads(saved_body)
    projection=news_saved_projection(saved)
    if market.get('saved_news_receipt')!=projection:
        raise ValueError('Embedded news-only receipt differs from the same saved build observation')
    def compact_bytes(data):
        return json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
    full_bytes=compact_bytes(market);base_bytes=compact_bytes({key:value for key,value in market.items() if key!='saved_news_receipt'})
    print('Embedded saved news receipt bytes:',len(compact_bytes(projection)),
          'market raw delta',len(full_bytes)-len(base_bytes),'gzip delta',len(gzip.compress(full_bytes,mtime=0))-len(gzip.compress(base_bytes,mtime=0)))
    if saved.get('version')!=1 or saved.get('state') not in ('saved_observation','unavailable'):
        raise ValueError('Invalid saved news receipt state')
    if saved['state']=='saved_observation':
        saved_index=saved.get('index') or {}
        if (saved_index.get('version')!=1 or not isinstance(saved_index.get('sources'),dict)
            or saved.get('checked_at')!=saved_index.get('checked_at') or not isinstance(saved_index.get('edition'),list)):
            raise ValueError('Saved news receipt changed the original observation')
    elif saved.get('checked_at') is not None or saved.get('index') is not None:
        raise ValueError('Unavailable saved news receipt contains unexpected data')

    if saved['state']=='saved_observation':verify_pending_editorial_overlay(saved['index'])

    if market.get('aligned_return_periods') != period_payload(market):
        raise ValueError('Price-table period returns differ from the aligned historical cohort')
    if market.get('asset_search_names') != asset_search_names(market['registry']):
        raise ValueError('Market search names do not match official register and canonical guide records')
    if market['built_at'] != snapshot['built_at'] or set(market['sources']) != set(snapshot['sources']):
        raise ValueError('Production snapshot and market data disagree')
    if market.get('btc_coinlore_daily')!=read_btc_daily():
        raise ValueError('Published BTC standalone daily receipt differs from the committed source cache')
    for language, route in PRICE_MOVE_PAGES.items():
        page = get(route,revision).decode('utf-8')
        quick=surge_quick_answer(market['signals']['spike_research'],language,market['signals']['rules'])
        if quick and (quick not in page or ('id="research-report-jumps"' in page and page.find('id="surge-quick-answer"') > page.find('id="research-report-jumps"'))):
            raise ValueError(f'First-answer surge evidence differs from historical study on {route}')
        report = comovement_report(market,language)
        if (report and report not in page) or (not report and 'id="market-comovement"' in page):
            raise ValueError(f'Published market comovement differs from eligible observations on {route}')
        btc_relation=btc_correlation(market,language)
        if (btc_relation and btc_relation not in page) or (not btc_relation and 'id="btc-altcoin-correlation"' in page):
            raise ValueError(f'BTC-altcoin correlation differs from independently sourced aligned closes on {route}')
        example=volume_direction_case(market,language)
        if (example and example not in page) or (not example and 'id="volume-direction-case"' in page):
            raise ValueError(f'Dated DEX volume direction example mismatch on {route}')
        activity=activity_price_report(market,language)
        if (activity and activity not in page) or (not activity and 'id="activity-price"' in page):
            raise ValueError(f'Published activity-price comparison differs from same-edition observations on {route}')
        risk=drawdown_report(market,language)
        if (risk and risk not in page) or (not risk and 'id="drawdown-study"' in page):
            raise ValueError(f'Drawdown cases differ from eligible source closes on {route}')
        if risk:
            details=select_window(market,include_prices=True)
            case=next((r for r in details['rows'] if r['symbol']=='XRP'),details['rows'][0])
            print('Dated drawdown case',language,len(details['rows']),details['eligible'],case['symbol'],
                  episode_fields(path_episode(case['prices'],details['start']),language))
        extremes=close_extremes(market,language)
        if (extremes and extremes not in page) or (not extremes and 'id="close-extremes"' in page):
            raise ValueError(f'Closing high/low updates differ from aligned source observations on {language}')
        if extremes:
            d=extreme_data(market)
            print('Closing record updates',language,d['count'],d['eligible'],d['end'],
                  {days:{k:len(v) for k,v in groups.items()} for days,groups in d['windows'].items()},
                  {days:{k:v for k,v in groups.items() if k in ('high','low')} for days,groups in d['windows'].items()})
        windows=return_windows_report(market,language)
        if (windows and windows not in page) or (not windows and 'id="return-windows"' in page):
            raise ValueError(f'Published return windows differ from aligned daily observations on {route}')
        volatility=volatility_report(market,language,slugs)
        if (volatility and volatility not in page) or (not volatility and 'id="volatility"' in page):
            raise ValueError(f'Published volatility differs from aligned daily closes on {route}')
        if 'btc' in slugs and btc_daily_report(market,language):
            btc_path=('/assets/btc/' if language=='ja' else '/en/assets/btc/')+'#btc-independent-daily'
            if f'href="{btc_path}"' not in page:raise ValueError('Missing separate BTC research link')
    for language,page in entry_pages.items():
        expected_period=period_summary(market,language)
        if (expected_period and expected_period not in page) or (not expected_period and 'id="market-period-returns"' in page):
            raise ValueError('Published period return ranking differs from aligned cohort: '+language)
        pulse=market_pulse(market,language)
        if pulse not in page or not (page.find('id="market-pulse"')<page.find('id="market-gainers"')):
            raise ValueError(f'First-screen market pulse differs from the saved complete cohort on {language}')
        if render_breadth(market,language) not in page:
            raise ValueError(f'Published same-source breadth and declines do not match the saved market snapshot for {language}')
        fallback=render_saved_table(market,language,slugs)
        if (fallback and fallback not in page) or (not fallback and 'id="saved-market-prices"' in page):
            raise ValueError(f'Saved unified HTML table differs from eligible source observations on {language}')
        if 'id="saved-cap-ranking"' in page:
            raise ValueError(f'Obsolete separate saved cap ranking is present on {language}')
        if fallback:
            coverage=re.search(r'data-saved-count="([0-9]+)" data-eligible-count="([0-9]+)"',fallback)
            ranked=re.findall(r'data-saved-symbol="([^"]+)" data-cap-usd="([^"]+)"',fallback)
            print(f'Saved unified market table {language}: {coverage[1]}/{coverage[2]} assets; {ranked}')
        cards,note=render_saved_gainers(Path('web'),market,language,slugs)
        if cards and (cards not in page or note not in page or 'data-saved-rank="true"' not in page):
            raise ValueError(f'Saved TOP3 characters or observations differ from eligible ticker rows on {language}')
        if not cards and 'data-saved-rank="true"' in page:
            raise ValueError(f'Unverified saved TOP3 on {language}')
        if cards: print('Saved TOP3',language,re.findall(r'data-asset="([^"]+)" data-change=',cards))
        secondary=coinlore_render(market,{},language)
        if (secondary and secondary not in page) or (not secondary and 'id="coinlore-comparison"' in page):
            raise ValueError(f'Published CoinLore comparison differs from independently verified observations for {language}')
    for language, page in entry_pages.items():
        feed=price_feed_comparison(market,language)
        if (feed and feed not in page) or (not feed and 'id="price-feed-comparison"' in page):
            raise ValueError(f'Price reference comparison differs from eligible original source observations for {language}')
        expected = market_cap_example(market, language)
        if ((expected and expected not in page) or (not expected and 'id="market-cap-example"' in page)):
            raise ValueError(f'Market cap comparison differs from same-time provider observations for {language}')
    archived_turnover=json.loads(get('/turnover-observations.json',revision))
    if market['turnover_archive'].get('followthrough')!=turnover_followthrough(archived_turnover['rows'],market['built_at']):
        raise ValueError('Prospective turnover summary does not reproduce from saved observations')
    turnover_table=csv.reader(io.StringIO(get(TURNOVER_CSV,revision,media_type='text/csv').decode('utf-8-sig')))
    if tuple(next(turnover_table,[]))!=TURNOVER_FIELDS or list(turnover_table)!=[
            [str(v) for v in r] for r in turnover_csv_rows(market,slugs,ORIGIN)]:
        raise ValueError('Published turnover CSV differs from the ranking source')
    table=csv.reader(io.StringIO(get(LISTING_CSV,revision,media_type='text/csv').decode('utf-8-sig')))
    headers = tuple(next(table, []))
    listing_rows = list(table)
    if headers != LISTING_FIELDS or listing_rows != [
            [str(value) for value in row] for row in listing_evidence_rows(market['registry'],slugs,ORIGIN)]:
        raise ValueError('Published listing evidence CSV differs from the market registry')
    for language, page in listing_pages.items():
        verify_listing_modes(page, listing_rows, language)
        reviewed=[row for row in market['registry']['venue_notices'] if row.get('retail_account_source_url')]
        ev=multi_asset_evidence(reviewed,market['registry']['operators'],slugs)
        print('Operator-specific listing filters',language,verify_listing_operator_modes(page,ev),'venue-asset pairs')
        comparison=multi_asset_compare(reviewed,market['registry']['operators'],slugs,language)
        if (comparison and comparison not in page) or (not comparison and 'id="listing-selection-plan"' in page):
            raise ValueError(f'Selected-asset alternatives differ from the source-linked register on {language}')
        if comparison:
            ev=multi_asset_evidence(reviewed,market['registry']['operators'],slugs)
            plan=multi_asset_coverage_plan(ev,[symbol for symbol in ('BTC','ETH','XRP') if symbol.lower() in slugs],'book')
            if plan:print('Selected asset coverage',language,plan['counts'],plan['complete'],plan['pair_count'])
        breadth_report=operator_breadth_report(market['registry'],slugs,language)
        if (breadth_report and (breadth_report not in page or ('id="listing-compare"' in page and page.find('id="listing-breadth"')>page.find('id="listing-compare"')))) or (not breadth_report and 'id="listing-breadth"' in page):
            raise ValueError(f'Published one/two-operator spot coverage differs from primary-source registry on {language}')
    brief = json.loads(get('/market-brief.json', revision))
    if (brief.get('built_at') != market['built_at'] or len(brief['movers']) > 3
            or brief.get('hourly_post_material') != {'url':brief['latest_hourly_index'], 'field':'post_material'}
            or brief.get('hourly_top3') != brief['latest_hourly_index'].removesuffix('official-news.json') + 'market-posts.json'
            or any(row['values']['change_24h'] <= 0 for row in brief['movers'])
            or any(a['values']['change_24h'] < b['values']['change_24h']
                   for a,b in zip(brief['movers'], brief['movers'][1:]))):
        raise ValueError('Published market briefing does not match the current snapshot')
    for base in ('/assets/', '/en/assets/'):
        route = base + 'xrp/'
        share_path = route + '?utm_source=x&utm_medium=social&utm_campaign=market_brief&utm_content=xrp'
        for agent in (GOOGLEBOT, BINGBOT):
            landing = get(share_path, user_agent=agent).decode('utf-8')
            if (f'<link rel="canonical" href="{ORIGIN}{route}">' not in landing or 'id="quantum"' not in landing
                    or not any(f'<meta property="og:image" content="{ORIGIN}/art/{prefix}xrp.webp">' in landing
                               for prefix in ('','share/'))
                    or 'src="/asset-share.mjs"' not in landing or 'id="asset-copy"' not in landing
                    or 'noindex,nofollow' in landing or visual_use('XRP', 'en' if route.startswith('/en/') else 'ja') not in landing):
                raise ValueError(f'Shared content or crawler metadata is missing on {route}')
    for base,language in (('/assets/','ja'),('/en/assets/','en')):
        for symbol in ('ETH','SOL','ENJ'):
            route=base+symbol.lower()+'/'
            landing=get(route,revision).decode('utf-8')
            if (visual_use(symbol,language,market) not in landing or
                    f'<link rel="canonical" href="{ORIGIN}{route}">' not in landing):
                raise ValueError(symbol+' use lesson or reference observations differ on '+route)
    for item in brief['rankings']['reference_turnover']:
        source = market['rolling_turnover'][item['symbol']]
        if (item['values']['baseline_usd'] != source['volume_median_usd_30d'] or
                item['values']['volume_usd_24h'] != source['volume_usd_24h'] or
                urlsplit(item['share_urls']['x']['en']).path != urlsplit(item['url_en']).path):
            raise ValueError('Shared turnover differs from the published market observation')
    reference = market['reference_archive']
    if reference.get('path') != 'reference-observations.json':
        raise ValueError('Reference archive route missing')
    body = get('/reference-observations.json', revision)
    archive = json.loads(body)
    if (len(body) > REFERENCE_BYTES or archive.get('version') != 1 or
            reference != dict(reference_coverage(archive['observations']), path=reference['path'],
                              previous=last_saved(archive['observations'], market['indicative_usd'],
                                                  market['quote_audit']['by_asset'], market['built_at']))):
        raise ValueError('Reference archive does not match the published index')
    risk=risk_study(market)
    for route, page in asset_pages.items():
        language = 'en' if route.startswith('/en/') else 'ja'
        if route in base_paths:
            symbols = [slug.upper() for slug in slugs]
            expected = reference_directory_summary(market, symbols, language)
            if ((expected and expected not in page) or
                    (not expected and 'id="reference-archive-coverage"' in page)):
                raise ValueError(f'Reference archive summary differs from raw archive on {route}')
            class DirectoryNames(HTMLParser):
                def __init__(self):
                    super().__init__();self.rows={}
                def handle_starttag(self,tag,attrs):
                    attrs=dict(attrs)
                    if tag=='li' and 'data-directory-symbol' in attrs:
                        symbol=attrs['data-directory-symbol']
                        if symbol in self.rows:raise ValueError('Duplicate guide directory symbol')
                        self.rows[symbol]=json.loads(attrs['data-directory-names'])
            parsed=DirectoryNames();parsed.feed(page)
            if ('id="asset-directory-query"' not in page or 'src="/asset-directory-search.mjs"' not in page
                    or set(parsed.rows)!={slug.upper() for slug in slugs}
                    or any(symbol not in aliases or not set(market['asset_search_names'].get(symbol,[]))<=set(aliases) for symbol,aliases in parsed.rows.items())):
                raise ValueError(f'Directory search differs from canonical asset names on {route}')
            print('Asset directory search',language,len(parsed.rows),'canonical guides')
            for slug in slugs:
                expected_count = reference_archive_count(market, slug.upper(), language)
                if expected_count and not re.search(
                        rf'<a href="{route}{re.escape(slug)}/">[^<]*</a>{re.escape(expected_count)}</li>', page):
                    raise ValueError(f'Reference archive count differs for {slug} on {route}')
        else:
            symbol = route.rstrip('/').rsplit('/', 1)[-1].upper()
            position_expected=ranked_asset_link(turnover_positions,symbol,language)
            if (position_expected and position_expected not in page) or (not position_expected and 'id="turnover-relative-position"' in page):
                raise ValueError(f'Turnover relative position mismatch for {symbol}/{language}')
            fee_expected=measured_network_fee_summary(network_fee_lookup.get(symbol),language)
            if (fee_expected and fee_expected not in page) or (not fee_expected and 'id="asset-network-fee-comparison"' in page):
                raise ValueError(f'Asset network fee discovery differs from matched observations on {route}')
            quick_expected=asset_access_quick(market['registry'],symbol,language)
            if (quick_expected and quick_expected not in page) or (not quick_expected and 'id="asset-access-quick"' in page):
                raise ValueError(f'Asset quick access differs from official register and notice evidence on {route}')
            price_expected=price_reference(market,symbol,language)
            if (price_expected and price_expected not in page) or (not price_expected and 'id="asset-price-reference"' in page):
                raise ValueError(f'Asset price conversion differs from verified saved observation on {route}')
            expected = asset_reference_coverage(market, symbol, language)
            if ((expected and expected not in page) or
                    (not expected and 'id="reference-history-coverage"' in page)):
                raise ValueError(f'Asset reference history differs from raw archive on {route}')
            expected_risk=asset_risk_report(risk,symbol,language)
            if (expected_risk and expected_risk not in page) or (not expected_risk and 'id="historical-price-risk"' in page):
                raise ValueError(f'Asset historical-risk context differs from aligned daily closes on {route}')
            btc_expected=btc_daily_report(market,language) if symbol=='BTC' else ''
            if (btc_expected and btc_expected not in page) or (not btc_expected and 'id="btc-independent-daily"' in page):
                raise ValueError(f'BTC standalone daily report differs from saved receipt on {route}')
    # Measure only the four observed-search-intent snippet experiments, with
    # the same official access receipts as the visible page and no sitemap expansion.
    for slug in ('bat','elf'):
        if slug not in slugs:continue
        for language,base in (('ja','/assets/'),('en','/en/assets/')):
            route=base+slug+'/'
            source=get(route,revision).decode('utf-8');page=Page(source)
            title=page.h1[0].split('の' if language=='ja' else ':',1)[0]
            expected=asset_access_search_metadata(market['registry'],slug.upper(),title,language,has_moves='id="price-moves"' in source)
            if expected:
                schema=next(row for doc in page.schema for row in doc.get('@graph',[]) if row.get('@type')=='WebPage')
                if (page.title,page.description)!=expected or (schema.get('name'),schema.get('description'))!=expected or schema.get('url')!=ORIGIN+route or page.canonical!=[ORIGIN+route] or page.alternates.get(language)!=ORIGIN+route or asset_access_quick(market['registry'],slug.upper(),language) not in source:
                    raise ValueError(f'Targeted access search metadata or visible evidence mismatch on {route}')
                print('Verified targeted search metadata:',route,page.title)
    # Representative missing-data pages: one per documented limitation type,
    # capped at two, supplementing the six already checked core guides.
    checks=market.get('quote_audit',{}).get('by_asset',{})
    limited=[slug for slug in slugs if asset_data_status(market,slug.upper(),'ja')]
    selected=[];seen=set()
    for slug in limited:
        row=checks[slug.upper()]
        key=(row.get('price'),row.get('live'),row.get('turnover'),row.get('jpy'))
        if key not in seen:
            seen.add(key);selected.append(slug)
        if len(selected)>=2:break
    for slug in selected:
        for language,base in (('ja','/assets/'),('en','/en/assets/')):
            route=base+slug+'/'
            page=asset_pages.get(route) or get(route,revision).decode('utf-8')
            expected=asset_data_status(market,slug.upper(),language)
            if expected not in page:
                raise ValueError(f'Missing source-specific asset data status on {route}')
    print('Source-specific missing-data guide coverage:',len(limited),'sampled',selected)
    turnover = market['turnover_archive']
    if turnover.get('path') != 'turnover-observations.json':
        raise ValueError('Turnover archive route missing')
    body = get('/turnover-observations.json', revision)
    archive = json.loads(body)
    if (len(body) > TURNOVER_BYTES or archive.get('version') != 1 or
            any(turnover.get(key) != value for key, value in turnover_coverage(archive['rows']).items())):
        raise ValueError('Turnover archive does not match the published index')
    forward = market['signals'].get('forward')
    if forward is not None and set(forward['counts']) != set(market['signals']['rules']):
        raise ValueError('Prospective tracking does not cover the signal rules')
    signal_coverage = json.loads(get('/' + market['signals']['coverage_path'], revision))
    if (signal_coverage['built_at'] != market['built_at']
            or set(signal_coverage['assets']) != set(market['quote_audit']['by_asset'])
            or signal_coverage['totals']['possible'] != len(signal_coverage['assets']) * len(market['signals']['rules'])):
        raise ValueError('Published analysis coverage is inconsistent')
    totals = signal_coverage['totals']
    for total, current, historical in (('inputs','current_inputs','historical_only_inputs'),
                                       ('judged','current_judged','historical_only_judged')):
        if totals[total] != totals[current] + totals[historical]:
            raise ValueError('Current and historical coverage do not reconcile')
    study = json.loads(get('/spike-research.json', revision))
    for language, page in research_pages.items():
        expected = recovery_regime_evidence(study, market['signals']['rules'], language)
        if (expected and expected not in page) or (not expected and 'id="recovery-holdout-evidence"' in page):
            raise ValueError('Recovery comparison differs from the published historical study')
    recovery = next(pattern for pattern in study['patterns'] if pattern['rules'] == ['CI-S06'])
    usage = next(pattern for pattern in study['patterns'] if pattern['rules'] == ['CI-S03'])
    if (study != market['signals']['spike_research'] or brief['spike_study']['threshold'] != study['spike_return']
            or brief['spike_study']['split'] != study['split']
            or brief['spike_study']['replication'] != study['replication']
            or brief['spike_study']['reference_benchmark'] != study['reference_benchmark']
            or brief['spike_study']['usage_example'] != next(row for row in usage['horizons'] if row['hours'] == 168)
            or brief['spike_study']['example'] != next(row for row in recovery['horizons'] if row['hours'] == 168)):
        raise ValueError('Published spike study is out of sync')
    replicated = study['replication']['replicated_tails']
    if any(f'id="spike-replication" data-effect-count="{replicated}"' not in page for page in entry_pages.values()):
        raise ValueError('Citable answers do not match the study’s replication summary')
    if any(not brief['spike_study']['risk_editorial'].get(language) for language in ('ja', 'en')):
        raise ValueError('Published spike briefing lacks a downside comparison')
    if brief.get('large_transfers') != market.get('large_transfers'):
        raise ValueError('Large transfer counts differ between the briefing and the market snapshot')
    for rule in market['signals']['rules']:
        for status in forward['statuses'][rule].values():
            if (status['registered'] != status['waiting'] + status['missing_prices'] + status['measured']
                    or not 0 <= status['evaluated'] <= status['measured']):
                raise ValueError('Prospective horizon outcomes do not reconcile')
    print('Signal coverage:', signal_coverage['totals'])
    print(f'Sitemaps: XML {len(urls)} URLs / {len(sitemap_body)} B, '
          f'core {len(core_urls)} URLs / {len(core_body)} B, text {len(lines)} URLs / {len(text)} B')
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
