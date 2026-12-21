"""Report when newly indexed priority stories became verifiably public."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SITE = 'https://crypto-intelligence.pages.dev'
INDEXNOW_KEY = 'c299903fff1c97381b6cec5dc4f45e9e'
USER_AGENT = 'Crypto-Intelligence-News-Release-Check/1.0'


def on_publication(previous, current, verified_at):
    existing = {row['url'] for row in previous.get('edition', [])}
    stories = [row for row in current.get('edition', []) if row['priority'] and row['url'] not in existing]
    dated = [datetime.fromisoformat(row['date']) for row in stories]
    timed = [stamp for stamp in dated if stamp.tzinfo and timedelta(0) <= verified_at - stamp <= timedelta(days=3)]
    minutes = [(verified_at - stamp).total_seconds() / 60 for stamp in timed]
    return dict(priority_new_timed_past_72h=len(minutes), public_within_60m=sum(n <= 60 for n in minutes),
                slowest_minutes=round(max(minutes), 1) if minutes else None,
                priority_new_date_only=sum(stamp.tzinfo is None for stamp in dated))


def canonical_receipts(checked_at):
    receipts = {}
    for path in ('/news/', '/en/news/'):
        url = SITE + path
        request = Request(url, headers={'User-Agent':USER_AGENT,
                                        'Cache-Control':'no-cache'})
        try:
            with urlopen(request, timeout=5) as response:
                html = response.read(256 * 1024)
                receipts[path] = (response.url == url and response.headers.get('X-CI-News-Checked') == checked_at
                                  and f'rel="canonical" href="{url}"'.encode() in html
                                  and b'<!-- news-edition -->' in html)
        except (URLError, TimeoutError):
            receipts[path] = False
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


if __name__ == '__main__':
    previous, current = map(Path, sys.argv[1:])
    prior = json.loads(previous.read_bytes()) if previous.is_file() else {}
    current = json.loads(current.read_bytes())
    if not prior.get('edition'):
        for source in prior.get('sources', {}).values():
            prior.setdefault('edition', []).extend(source['items'])
    print('Priority stories, verified on the public feed')
    print(json.dumps(on_publication(prior, current, datetime.now(timezone.utc))))
    receipts = canonical_receipts(current['checked_at'])
    print('Hourly news edition on both canonical pages')
    print(json.dumps(receipts))
    if all(receipts.values()):
        print('Priority stories, verified on both canonical pages')
        summary = on_publication(prior, current, datetime.now(timezone.utc))
        print(json.dumps(summary))
        if summary['priority_new_timed_past_72h'] or summary['priority_new_date_only']:
            print('IndexNow:', notify_indexnow(receipts))
