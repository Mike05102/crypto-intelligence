"""Report when newly indexed priority stories became verifiably public."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from xml.etree import ElementTree as ET
from email.utils import format_datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SITE = 'https://crypto-intelligence.pages.dev'
INDEXNOW_KEY = 'c299903fff1c97381b6cec5dc4f45e9e'
USER_AGENT = 'Crypto-Intelligence-News-Release-Check/1.0'
NEWS_PAGES = ('/news/', '/en/news/')
NEWS_ENDPOINTS = tuple(page + suffix for page in NEWS_PAGES for suffix in ('', '?format=edition', '?format=rss'))


def new_priority_stories(previous, current):
    existing = {row['url'] for row in previous.get('edition', [])}
    return [row for row in current.get('edition', []) if row['priority'] and row['url'] not in existing]


def pending_stories(previous, current, pending):
    awaiting = {row['url'] for row in pending} | {
        row['url'] for row in new_priority_stories(previous, current)
    }
    return [row for row in current.get('edition', []) if row['priority'] and row['url'] in awaiting]


def on_publication(previous, current, verified_at):
    dated = [datetime.fromisoformat(row['date']) for row in new_priority_stories(previous, current)
             if row.get('date_kind') != 'reported']
    timed = [stamp for stamp in dated if stamp.tzinfo and timedelta(0) <= verified_at - stamp <= timedelta(days=3)]
    minutes = [(verified_at - stamp).total_seconds() / 60 for stamp in timed]
    return dict(priority_new_timed_past_72h=len(minutes), public_within_60m=sum(n <= 60 for n in minutes),
                slowest_minutes=round(max(minutes), 1) if minutes else None,
                priority_new_date_only=sum(stamp.tzinfo is None for stamp in dated))


class NewsArticleLinks(HTMLParser):
    """Read actual HTML attributes rather than matching escaped URL strings."""
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        self.urls.extend(value for key, value in attrs if key == 'data-news-url' and value)


def canonical_receipts(checked_at, stories=(), expected_edition=None, *, diagnostics=None):
    """Verify both canonical HTML pages, editions and RSS with real checked_at receipts."""
    required = {row['url'] for row in stories}

    def read(path):
        home = path.split('?', 1)[0]
        language = 'en' if home.startswith('/en/') else 'ja'
        url = SITE + path
        request = Request(url, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
        try:
            with urlopen(request, timeout=8) as response:
                if response.url != url:
                    return False, None, 'unexpected_redirect'
                if response.headers.get('X-CI-News-Checked') != checked_at:
                    return False, None, 'checked_at_mismatch'
                content_type = response.headers.get('Content-Type', '')
                body = response.read(256 * 1024 + 1)
                if len(body)>256*1024:
                    return False, None, 'oversized_body'
            if path.endswith('?format=edition'):
                data = json.loads(body)
                if not content_type.startswith('application/json') or data['checked_at'] != checked_at:
                    return False, None, 'edition_type_or_timestamp'
                rows = [row['url'] for row in data['edition']]
                urls = set(rows)
                ok=required <= urls and len(urls) == len(rows) <= 12
                return ok, rows, 'ok' if ok else 'edition_urls'
            if path.endswith('?format=rss'):
                if not content_type.startswith('application/rss+xml'):
                    return False, None, 'rss_content_type'
                root = ET.fromstring(body)
                channel = root.find('channel')
                if root.tag != 'rss' or channel is None or channel.findtext('language') != language or channel.findtext('link') != SITE + home:
                    return False, None, 'rss_language_or_link'
                if channel.findtext('lastBuildDate') != format_datetime(datetime.fromisoformat(checked_at).astimezone(timezone.utc), usegmt=True):
                    return False, None, 'rss_timestamp'
                guids = [item.findtext('guid', '') for item in channel.findall('item')]
                prefix = 'ci:' + language + ':'
                urls = {g[len(prefix):] for g in guids if g.startswith(prefix)}
                if len(urls) != len(guids) or len(urls) > 12:
                    return False, None, 'rss_duplicate_or_invalid_guid'
                ok=required <= urls
                return ok, [g[len(prefix):] for g in guids], 'ok' if ok else 'rss_priority_urls'
            parser = NewsArticleLinks()
            parser.feed(body.decode('utf-8'))
            urls = set(parser.urls)
            ok = (content_type.startswith('text/html')
                    and f'rel="canonical" href="{url}"'.encode() in body
                    and b'<!-- news-edition -->' in body
                    and required <= urls and len(urls) == len(parser.urls) <= 12)
            return ok, parser.urls, 'ok' if ok else 'html_type_canonical_or_urls'
        except HTTPError as error:
            return False, None, f'http_{error.code}'
        except TimeoutError:
            return False, None, 'timeout'
        except URLError as error:
            return False, None, 'timeout' if isinstance(error.reason,TimeoutError) else 'network_error'
        except (ValueError,KeyError,TypeError,AttributeError,ET.ParseError):
            return False, None, 'invalid_body'


    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(zip(NEWS_ENDPOINTS, pool.map(read, NEWS_ENDPOINTS)))
    receipts = {path: ok for path, (ok, _, _) in results.items()}
    details = {path: reason for path, (_, _, reason) in results.items()}
    # Compare all six receipts against the actual index, or the canonical edition
    # when the caller has no local edition. A timestamp alone is not delivery.
    reference = ([row['url'] for row in expected_edition] if expected_edition is not None
                 else results[NEWS_PAGES[0] + '?format=edition'][1])
    for path in NEWS_ENDPOINTS:
        if reference is None or results[path][1] != reference:
            receipts[path] = False
            if details[path]=='ok': details[path]='edition_order_or_urls_mismatch'
    if diagnostics is not None: diagnostics.update(details)
    return receipts


def notify_indexnow(paths):
    key_url = f'{SITE}/{INDEXNOW_KEY}.txt'
    headers = {'User-Agent': USER_AGENT}
    try:
        with urlopen(Request(key_url, headers=headers), timeout=5) as response:
            if response.url != key_url or response.read(128).decode('ascii').strip() != INDEXNOW_KEY:
                return 'key_mismatch'
        payload = {'host': 'crypto-intelligence.pages.dev', 'key': INDEXNOW_KEY,
                   'keyLocation': key_url, 'urlList': [SITE + path for path in paths]}
        request = Request('https://api.indexnow.org/indexnow', data=json.dumps(payload).encode(),
                          headers={**headers, 'Content-Type': 'application/json; charset=utf-8'})
        with urlopen(request, timeout=10) as response:
            return f'HTTP {response.status}'
    except HTTPError as error:
        return f'HTTP {error.code}'
    except (URLError, TimeoutError, UnicodeError):
        return 'unavailable'


def read_state(path, default):
    return json.loads(path.read_bytes()) if path.is_file() else default


def prepare(previous, current, delivery):
    prior = read_state(previous, {})
    if not prior.get('edition'):
        for source in prior.get('sources', {}).values():
            prior.setdefault('edition', []).extend(source['items'])
    rows = pending_stories(prior, current, read_state(delivery, []))
    pending = [{key: row[key] for key in ('url', 'date', 'priority')} for row in rows]
    for receipt, row in zip(pending, rows):
        if row.get('date_kind'):
            receipt['date_kind'] = row['date_kind']
    delivery.write_text(json.dumps(pending, ensure_ascii=False) + '\n', encoding='utf-8')


def verify(current, delivery, *, raw_edge_verified=True):
    stories = read_state(delivery, [])
    edition = {'edition': stories}
    print('Priority stories, awaiting public verification')
    print(json.dumps({'pending_priority_stories': len(stories)}))
    diagnostics={}
    receipts = canonical_receipts(current['checked_at'], stories, current['edition'], diagnostics=diagnostics)
    for delay in (25, 50, 60):
        if all(receipts.values()):
            break
        sleep(delay)
        print('Public receipt attempt:',json.dumps(diagnostics))
        diagnostics={}
        receipts = canonical_receipts(current['checked_at'], stories, current['edition'], diagnostics=diagnostics)
    print('Hourly news edition receipts: bilingual HTML, JSON and RSS')
    print(json.dumps(receipts))
    print('Public receipt reasons:',json.dumps(diagnostics))
    if not all(receipts.values()):
        print('::warning::The latest edition or its priority headlines could not be verified across all six public endpoints. Pending stories stay queued.')
        return False
    if not raw_edge_verified:
        print('::error::The six public news receipts matched, but public raw branch delivery was not verified. Pending stories stay queued.')
        return False
    print('Priority stories, verified across all six public endpoints')
    print(json.dumps(on_publication({}, edition, datetime.now(timezone.utc))))
    if stories:
        print('IndexNow:', notify_indexnow(NEWS_PAGES))
        delivery.write_text('[]\n', encoding='utf-8')
    return True


if __name__ == '__main__':
    action, path, pending, *extras = sys.argv[1:]
    current = json.loads(Path(path).read_bytes())
    delivery = Path(pending)
    if action == 'prepare':
        previous, = extras
        prepare(Path(previous), current, delivery)
    elif action == 'verify':
        if extras not in ([], ['--raw-edge-unverified']):
            raise SystemExit('Unexpected verification argument')
        if not verify(current, delivery, raw_edge_verified=not extras):
            raise SystemExit('Public news delivery not yet verified across all six endpoints')
    else:
        raise SystemExit('Expected prepare or verify')
