"""One-shot, read-only Search Console report for Crypto Intelligence."""
import argparse
import csv
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from zipfile import ZipFile
from xml.etree import ElementTree

SITE = 'https://crypto-intelligence.pages.dev/'
SCOPE = 'https://www.googleapis.com/auth/webmasters.readonly'
PROPERTY = 'https://www.googleapis.com/webmasters/v3/sites/' + quote(SITE, safe='')
INSPECTION = 'https://searchconsole.googleapis.com/v1/urlInspection/index:inspect'
REQUEST_LIMIT = 25000
QUANTUM_URL = SITE + 'quantum-readiness/'
QUANTUM_QUERY = '仮想通貨 量子耐性'
MOBILE_TARGETS = {
    'jpn': {'暗号資産': '/', '仮想通貨': '/', '暗号資産 分析': '/', '仮想通貨 急騰': '/price-move-research/',
            '仮想通貨 予測': '/price-move-research/', '仮想通貨 ニュース': '/news/', QUANTUM_QUERY: '/quantum-readiness/',
            '仮想通貨 急騰 前兆': '/price-move-research/', '仮想通貨 出来高 急増': '/price-move-research/',
            '日本で買える仮想通貨': '/japan-crypto-listings/', '国内取引所 取扱銘柄 比較': '/japan-crypto-listings/'},
    'usa': {'Crypto': '/en/', 'Cryptocurrency': '/en/', 'Crypto Analysis': '/en/', 'Crypto Signals': '/en/price-move-research/',
            'Crypto News': '/en/news/', 'Crypto Market Intelligence': '/en/', 'Crypto Price Prediction': '/en/price-move-research/',
            'Quantum Resistant Crypto': '/en/quantum-readiness/', 'crypto volume spike': '/en/price-move-research/',
            'crypto signal backtest': '/en/price-move-research/', 'crypto exchanges in Japan': '/en/japan-crypto-listings/',
            'which crypto can you buy in Japan': '/en/japan-crypto-listings/'},
}


class Unavailable(RuntimeError):
    pass


def access_token():
    if token := os.getenv('CI_GSC_ACCESS_TOKEN'):
        return token
    try:
        from google.auth import default
        from google.auth.transport.requests import Request as AuthRequest
        credentials, _ = default(scopes=[SCOPE])
        credentials.refresh(AuthRequest())
        if credentials.token:
            return credentials.token
    except ImportError as error:
        raise Unavailable('No OAuth token supplied. Install google-auth and requests to use existing ADC.') from error
    except Exception as error:
        raise Unavailable('Existing Google credentials could not authorize Search Console.') from error
    raise Unavailable('Google OAuth did not return an access token.')


def request(url, token=None, payload=None):
    headers = {'User-Agent': 'Crypto-Intelligence-Search-Console/1.0'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    data = json.dumps(payload).encode() if payload is not None else None
    try:
        with urlopen(Request(url, headers=headers, data=data), timeout=20) as response:
            return response.read(8 * 1024 * 1024)
    except HTTPError as error:
        raise Unavailable(f'HTTP {error.code}') from error
    except (URLError, TimeoutError) as error:
        raise Unavailable('Network or timeout error') from error


def search_analytics(token, start, end, dimensions, filters=(), *, query_pattern=None):
    rows = []
    while True:
        parameters = {
            'startDate': start.isoformat(), 'endDate': end.isoformat(), 'type': 'web',
            'dataState': 'final', 'dimensions': dimensions, 'rowLimit': REQUEST_LIMIT,
            'startRow': len(rows),
        }
        clauses = [{'dimension': key, 'operator': 'equals', 'expression': value} for key, value in filters]
        if query_pattern:
            clauses.append({'dimension': 'query', 'operator': 'includingRegex', 'expression': query_pattern})
        if clauses:
            parameters['dimensionFilterGroups'] = [{'filters': clauses}]
        result = json.loads(request(PROPERTY + '/searchAnalytics/query', token, parameters))
        chunk = result.get('rows', [])
        rows.extend(chunk)
        if len(chunk) < REQUEST_LIMIT:
            return rows


def mobile_report(token, start, end):
    days = (end - start).days + 1
    periods = {'previous': (start - timedelta(days=days), start - timedelta(days=1)), 'current': (start, end)}
    markets = {}
    for country, queries in MOBILE_TARGETS.items():
        pattern = '(?i)^(?:' + '|'.join(re.escape(query.casefold()).replace(r'\ ', ' ') for query in queries) + ')$'
        filters = (('country', country), ('device', 'mobile'))
        results = {}
        for name, (first, last) in periods.items():
            totals = search_analytics(token, first, last, ['query'], filters, query_pattern=pattern)
            pages = search_analytics(token, first, last, ['query', 'page'], filters, query_pattern=pattern)
            totals_by_query = {row['keys'][0].casefold(): row for row in totals}
            leading = {}
            for row in sorted(pages, key=lambda row: row['impressions'], reverse=True):
                query, page = row['keys']
                leading.setdefault(query.casefold(), page)
            results[name] = {query: (dict(totals_by_query[query.casefold()],
                                          leading_page=leading.get(query.casefold()))
                                     if query.casefold() in totals_by_query else None) for query in queries}
        summaries = {}
        for query, path in queries.items():
            prior, current = results['previous'][query], results['current'][query]
            change = current['position'] - prior['position'] if current and prior else None
            traffic_change = ({key: current[key] - prior[key] for key in ('clicks', 'impressions', 'ctr')
                               if key in prior and key in current} if current and prior else None)
            expected = SITE.rstrip('/') + path
            if current is None:
                follow_up = 'no_search_console_row'
            elif current['leading_page'] and current['leading_page'] != expected:
                follow_up = 'review_landing_page'
            elif change is not None and change > 0:
                follow_up = 'check_lower_average_position'
            elif traffic_change and traffic_change['clicks'] < 0:
                follow_up = ('check_lost_impressions' if traffic_change['impressions'] < 0
                             else 'review_snippet_and_search_intent')
            else:
                follow_up = 'observe'
            summaries[query] = dict(canonical_target=expected, prior=prior, current=current,
                                    average_position_change=change, traffic_change=traffic_change,
                                    follow_up=follow_up)
        markets[country] = summaries
    return {'device': 'mobile', 'periods': {name: [d.isoformat() for d in span] for name, span in periods.items()},
            'markets': markets}


def inspect_urls(token, urls):
    rows = []
    error = None
    for url in urls:
        try:
            result = json.loads(request(INSPECTION, token, {'inspectionUrl': url, 'siteUrl': SITE,
                                                           'languageCode': 'en-US'}))
            status = result.get('inspectionResult', {}).get('indexStatusResult', {})
            rows.append({'url': url, **{key: status[key] for key in (
                'verdict', 'coverageState', 'lastCrawlTime', 'indexingState', 'pageFetchState',
                'googleCanonical', 'userCanonical') if key in status}})
        except Unavailable as exc:
            error = str(exc)
            break
    verdicts = Counter(row.get('verdict', 'unknown') for row in rows)
    return {'sitemap_urls': len(urls), 'inspected': len(rows), 'indexed_pass_count': verdicts['PASS'],
            'not_inspected': len(urls) - len(rows), 'verdicts': verdicts, 'error': error, 'urls': rows}


def inspect_sitemap(token):
    sitemap = ElementTree.fromstring(request(SITE + 'sitemap.xml'))
    urls = tuple(dict.fromkeys(loc.text for loc in sitemap.findall('./{*}url/{*}loc')
                               if loc.text and loc.text.startswith(SITE)))
    if not urls or len(urls) > 500:
        raise Unavailable('The production sitemap is empty or exceeds the one-shot inspection budget.')
    return inspect_urls(token, urls)


def indexing_chart(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    series = []
    for row in rows:
        day = row.get('Date') or row.get('日付')
        indexed = row.get('Indexed') or row.get('登録済み') or row.get('インデックス登録済み')
        excluded = row.get('Not indexed') or row.get('未登録') or row.get('インデックス未登録')
        if not day or indexed is None or excluded is None:
            raise ValueError('Export the English or Japanese Page indexing chart with Date, Indexed and Not indexed.')
        series.append({'date': date.fromisoformat(day).isoformat(), 'indexed': int(indexed.replace(',', '')),
                       'not_indexed': int(excluded.replace(',', ''))})
    return max(series, key=lambda row: row['date'], default=None)


def performance_export(path, start, end):
    """Read the regular Search Console UI export without requiring an API grant."""
    sections = {
        'daily': (('Chart.csv', 'グラフ.csv'), ('Date', '日付')),
        'queries': (('Queries.csv', 'クエリ.csv'), ('Top queries', '上位のクエリ', 'クエリ')),
        'pages': (('Pages.csv', 'ページ.csv'), ('Top pages', '上位のページ', 'ページ')),
    }

    def field(row, names):
        return next((row[key] for key in names if key in row), '')

    analytics = {}
    with ZipFile(path) as archive:
        for section, (filenames, keys) in sections.items():
            name = next((name for name in filenames if name in archive.namelist()), None)
            if name is None or archive.getinfo(name).file_size > 8 * 1024 * 1024:
                raise ValueError(f'Search performance export is missing {filenames[0]} or is too large.')
            rows = csv.DictReader(archive.read(name).decode('utf-8-sig').splitlines())
            observations = []
            for row in rows:
                key = field(row, keys)
                clicks = int(field(row, ('Clicks', 'クリック数')).replace(',', ''))
                impressions = int(field(row, ('Impressions', '表示回数')).replace(',', ''))
                position = field(row, ('Position', '掲載順位')).replace(',', '')
                observations.append({'keys': [key], 'clicks': clicks, 'impressions': impressions,
                                     'ctr': clicks / impressions if impressions else None,
                                     'position': float(position) if position not in ('', '—') else None})
            analytics[section] = observations
    days = {date.fromisoformat(row['keys'][0]) for row in analytics['daily']}
    if days and (min(days) < start or max(days) > end):
        raise ValueError('Date range differs from the chart. Use the same dates as the export.')
    if daily := analytics['daily']:
        clicks = sum(row['clicks'] for row in daily)
        impressions = sum(row['impressions'] for row in daily)
        positions = [row for row in daily if row['impressions'] and row['position'] is not None]
        included = sum(row['impressions'] for row in positions)
        weighted = sum(row['position'] * row['impressions'] for row in positions)
        analytics['total'] = [{'clicks': clicks, 'impressions': impressions,
                               'ctr': clicks / impressions if impressions else None,
                               'position': weighted / included if included else None,
                               'position_basis': 'weighted_from_rounded_export_rows'}]
    return analytics


def collect(start, end, inspect=False, chart=None, exported=None, *, quantum=False, mobile=False):
    report = {'site': SITE, 'captured_at': datetime.now(timezone.utc).isoformat(),
              'period': {'start': start.isoformat(), 'end': end.isoformat(), 'timezone': 'America/Los_Angeles'},
              'report_type': 'web', 'analytics': {}, 'property_indexing_export': chart,
              'sitemap_inspection': None, 'google_organic_visitors': None, 'errors': {}}
    if quantum:
        report['quantum'] = {'url': QUANTUM_URL, 'query': QUANTUM_QUERY,
                             'inspection': None, 'page_daily': None, 'target_query_daily': None}
    if mobile:
        report['mobile_targets'] = None
    if exported is not None:
        report['analytics'] = exported
        report['analytics_source'] = 'Search Console web-search CSV export'
        if not inspect and not quantum and not mobile:
            return report
    try:
        token = access_token()
    except Unavailable as error:
        report['errors']['authorization'] = str(error)
        return report
    sections = {} if exported is not None or quantum or mobile else {'total': [], 'daily': ['date'], 'queries': ['query'], 'pages': ['page']}
    if sections:
        report['analytics_source'] = 'Search Console API final web-search data'
    for section, dims in sections.items():
        try:
            report['analytics'][section] = search_analytics(token, start, end, dims)
        except Unavailable as error:
            report['errors'][section] = str(error)
            if str(error) in ('HTTP 401', 'HTTP 403'):
                return report
    if inspect:
        try:
            report['sitemap_inspection'] = inspect_sitemap(token)
        except Unavailable as error:
            report['errors']['inspection'] = str(error)
    if mobile:
        try:
            report['mobile_targets'] = mobile_report(token, start, end)
        except Unavailable as error:
            report['errors']['mobile_targets'] = str(error)
    if quantum:
        target = report['quantum']
        inspection = inspect_urls(token, (QUANTUM_URL,))
        target['inspection'] = next(iter(inspection['urls']), None)
        if inspection['error']:
            report['errors']['quantum_inspection'] = inspection['error']
        page_filter = (('page', QUANTUM_URL),)
        for key, filters in (('page_daily', page_filter),
                             ('target_query_daily', (*page_filter, ('query', QUANTUM_QUERY)))):
            try:
                target[key] = search_analytics(token, start, end, ['date'], filters)
            except Unavailable as error:
                report['errors'][key] = str(error)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=date.fromisoformat, required=True)
    parser.add_argument('--end', type=date.fromisoformat, required=True)
    parser.add_argument('--inspect-sitemap', action='store_true')
    parser.add_argument('--quantum', action='store_true', help='Inspect the Japanese comparison and read its page and exact-query metrics')
    parser.add_argument('--mobile-targets', action='store_true', help='Compare tracked Japanese and US mobile queries across equal periods')
    parser.add_argument('--page-indexing-chart', type=Path)
    parser.add_argument('--performance-export', type=Path, help='ZIP exported from the Web Search performance report')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.start > args.end or args.end > datetime.now(ZoneInfo('America/Los_Angeles')).date():
        parser.error('Choose a valid date range in US Pacific time.')
    target = args.output.resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error('Write private analytics outside the checkout.')
    chart = indexing_chart(args.page_indexing_chart) if args.page_indexing_chart else None
    exported = performance_export(args.performance_export, args.start, args.end) if args.performance_export else None
    report = collect(args.start, args.end, args.inspect_sitemap, chart, exported,
                     quantum=args.quantum, mobile=args.mobile_targets)
    with NamedTemporaryFile(mode='w', dir=target.parent, encoding='utf-8', delete=False) as temporary:
        json.dump(report, temporary, ensure_ascii=False, indent=2)
        temporary.write('\n')
    os.replace(temporary.name, target)
    incomplete = report['errors'] or (report['sitemap_inspection'] or {}).get('error')
    print('Search Console report saved with unavailable fields.' if incomplete else 'Search Console report saved.')
    return int(bool(incomplete))


if __name__ == '__main__':
    raise SystemExit(main())
