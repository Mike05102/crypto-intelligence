"""Publish a small, independently refreshed index of official regulatory releases."""
import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.sources import FSA_NEWS, SEC_NEWS

FEEDS = {
    'FSA': (FSA_NEWS, 'www.fsa.go.jp', re.compile('暗号資産|仮想通貨|ステーブルコイン')),
    'SEC': (SEC_NEWS, 'www.sec.gov', re.compile(r'\b(?:crypto|digital assets?|stablecoins?|bitcoin|ethereum)\b', re.I)),
}
LIMIT = 30


def entries(body, domain, terms, retrieved_at):
    root = ElementTree.fromstring(body)
    channel = root.find('channel')
    if root.tag != 'rss' or channel is None:
        raise ValueError('Unexpected regulator feed format')
    now = datetime.fromisoformat(retrieved_at)
    result = {}
    for item in channel.findall('item'):
        title = ' '.join((item.findtext('title') or '').split())
        url = (item.findtext('link') or '').strip()
        parsed = urlsplit(url)
        if not terms.search(title) or parsed.scheme != 'https' or parsed.netloc != domain:
            continue
        try:
            published = parsedate_to_datetime((item.findtext('pubDate') or '').replace(' JST', ' +0900'))
        except ValueError:
            continue
        if published.tzinfo is None or published > now or not 0 < len(title) <= 300:
            continue
        result[url] = dict(url=url, title=title, published_at=published.astimezone(timezone.utc).isoformat(),
                           retrieved_at=retrieved_at)
    return result


def refresh(previous, now, fetch=get):
    cutoff = (now - timedelta(days=45)).isoformat()
    sources = {}
    for name, (url, domain, terms) in FEEDS.items():
        earlier = previous.get('sources', {}).get(name, {})
        articles = {row['url']: row for row in earlier.get('items', [])}
        last_success = earlier.get('last_success')
        try:
            body, retrieved_at = fetch(url, 900)
            current = entries(body, domain, terms, retrieved_at)
            for key, row in current.items():
                if key not in articles or any(articles[key][field] != row[field] for field in ('title', 'published_at')):
                    articles[key] = row
            last_success = retrieved_at
            status = 'observed'
        except (ValueError, TypeError, URLError, TimeoutError, ElementTree.ParseError):
            status = 'unavailable'
        items = sorted((row for row in articles.values() if row['published_at'] >= cutoff),
                       key=lambda row: (row['published_at'], row['url']), reverse=True)
        sources[name] = dict(status=status, last_success=last_success, items=items[:LIMIT])
    return dict(version=1, checked_at=now.isoformat(), sources=sources)


def main():
    import sys
    path = Path(sys.argv[1])
    previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    report = refresh(previous, datetime.now(timezone.utc))
    body = json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n'
    if len(body.encode()) > 64 * 1024:
        raise ValueError('Official release index exceeds its limit')
    temp = path.with_suffix('.tmp')
    temp.write_text(body, encoding='utf-8')
    temp.replace(path)
    print({name: dict(status=source['status'], items=len(source['items']), last_success=source['last_success'])
           for name, source in report['sources'].items()})


if __name__ == '__main__':
    main()
