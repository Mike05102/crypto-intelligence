"""Report when newly indexed priority stories became verifiably public."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SITE = 'https://crypto-intelligence.pages.dev'
INDEXNOW_KEY = 'c299903fff1c97381b6cec5dc4f45e9e'
USER_AGENT = 'Crypto-Intelligence-News-Release-Check/1.0'
NEWS_PAGES = ('/news/', '/en/news/')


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


def canonical_receipts(checked_at, stories=()):
    anchors = [f'data-news-url="{escape(row["url"])}"'.encode() for row in stories]

    def read(path):
        url = SITE + path
        request = Request(url, headers={'User-Agent':USER_AGENT,
                                        'Cache-Control':'no-cache'})
        try:
            with urlopen(request, timeout=5) as response:
                html = response.read(256 * 1024)
                return (response.url == url and response.headers.get('X-CI-News-Checked') == checked_at
                        and f'rel="canonical" href="{url}"'.encode() in html
                        and b'<!-- news-edition -->' in html and all(anchor in html for anchor in anchors))
        except (URLError, TimeoutError):
            return False

    def shared_edition():
        url = SITE + '/news/?format=edition'
        request = Request(url, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
        try:
            with urlopen(request, timeout=5) as response:
                body = json.loads(response.read(48 * 1024))
                return (response.url == url and body.get('checked_at') == checked_at
                        and {row['url'] for row in stories} <= {row['url'] for row in body['edition']})
        except (URLError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            return False

    with ThreadPoolExecutor(max_workers=3) as pool:
        shared = pool.submit(shared_edition)
        pages = dict(zip(NEWS_PAGES, pool.map(read, NEWS_PAGES)))
        if not shared.result():
            return dict.fromkeys(NEWS_PAGES, False)
        return pages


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


def verify(current, delivery):
    stories = read_state(delivery, [])
    edition = {'edition': stories}
    print('Priority stories, verified on the public feed')
    print(json.dumps(on_publication({}, edition, datetime.now(timezone.utc))))
    receipts = canonical_receipts(current['checked_at'], stories)
    for delay in (25, 50, 60):
        if all(receipts.values()):
            break
        sleep(delay)
        receipts = canonical_receipts(current['checked_at'], stories)
    print('Hourly news edition on both canonical pages')
    print(json.dumps(receipts))
    if not all(receipts.values()):
        print('::warning::The latest edition or its priority headlines could not be verified on both canonical pages. Pending stories stay queued.')
        return
    print('Priority stories, verified on both canonical pages')
    print(json.dumps(on_publication({}, edition, datetime.now(timezone.utc))))
    if stories:
        print('IndexNow:', notify_indexnow(receipts))
        delivery.write_text('[]\n', encoding='utf-8')


if __name__ == '__main__':
    action, path, pending, *extras = sys.argv[1:]
    current = json.loads(Path(path).read_bytes())
    delivery = Path(pending)
    if action == 'prepare':
        previous, = extras
        prepare(Path(previous), current, delivery)
    elif action == 'verify':
        verify(current, delivery)
    else:
        raise SystemExit('Expected prepare or verify')
