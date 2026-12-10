"""Publish a small, independently refreshed index of official releases."""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.news import parse_releases
from ci.sources import CFTC_NEWS, EF_NEWS, FED_NEWS, FSA_NEWS, RELEASE_FEEDS, SEC_NEWS

ASSETS = r'\b(?:crypto[ -]?assets?|cryptocurrenc\w+|crypto|digital assets?|stablecoins?|bitcoin|ethereum|tokeniz\w+)\b'

FEEDS = {
    'FSA': (FSA_NEWS, 'www.fsa.go.jp', re.compile('暗号資産|仮想通貨|ステーブルコイン'), None),
    'SEC': (SEC_NEWS, 'www.sec.gov', re.compile(ASSETS, re.I), None),
    'CFTC': (CFTC_NEWS, 'www.cftc.gov', re.compile(ASSETS, re.I), None),
    'FED': (FED_NEWS, 'www.federalreserve.gov', re.compile(ASSETS + r'|\bFedNow\b', re.I), None),
    'EF': (EF_NEWS, 'blog.ethereum.org', re.compile(r'\S'),
           {'Protocol Announcements', 'Research & Development', 'Ecosystem Development'}),
}
LIMIT = 20
PROJECT_FEEDS = {symbol: RELEASE_FEEDS[symbol] for symbol in ('BTC', 'SOL', 'XRP')}


def item_key(url):
    parsed = urlsplit(url)
    query = urlencode(sorted((key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                             if not key.lower().startswith('utm_')))
    return parsed._replace(path=parsed.path.rstrip('/') or '/', query=query, fragment='').geturl()


def entries(body, domain, terms, retrieved_at, categories=None):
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
        if categories and not categories.intersection(element.text for element in item.findall('category')):
            continue
        try:
            published = parsedate_to_datetime((item.findtext('pubDate') or '').replace(' JST', ' +0900'))
        except ValueError:
            continue
        if published.tzinfo is None or published > now or not 0 < len(title) <= 300:
            continue
        url = item_key(url)
        result[url] = dict(url=url, title=title, published_at=published.astimezone(timezone.utc).isoformat(),
                           retrieved_at=retrieved_at)
    return result


def refresh(previous, now, fetch=get, *, trigger=None, run_id=None):
    cutoff = (now - timedelta(days=45)).isoformat()
    sources = {}
    urls = {name: config[0] for name, config in FEEDS.items()} | PROJECT_FEEDS
    for name, url in urls.items():
        earlier = previous.get('sources', {}).get(name, {})
        articles = {item_key(row['url']): row for row in earlier.get('items', [])}
        last_success = earlier.get('last_success')
        try:
            body, retrieved_at = fetch(url, 900)
            if name in PROJECT_FEEDS:
                current = {item_key(row['url']): dict(url=row['url'], title=row['title'][1], title_ja=row['title'][0],
                           published_at=row['published_at'], retrieved_at=row['retrieved_at'])
                           for row in parse_releases(body, name, retrieved_at)}
            else:
                _, domain, terms, categories = FEEDS[name]
                current = entries(body, domain, terms, retrieved_at, categories)
            for key, row in current.items():
                if key not in articles or any(articles[key][field] != row[field] for field in ('title', 'published_at')):
                    articles[key] = row
            last_success = retrieved_at
            status = 'observed'
        except (ValueError, KeyError, TypeError, AttributeError, URLError, TimeoutError, ElementTree.ParseError):
            status = 'unavailable'
        items = sorted((row for row in articles.values() if row['published_at'] >= cutoff),
                       key=lambda row: (row['published_at'], row['url']), reverse=True)
        sources[name] = dict(status=status, last_success=last_success, items=items[:LIMIT])
    report = dict(version=1, checked_at=now.isoformat(), sources=sources)
    scheduled = previous.get('last_scheduled')
    if trigger in {'schedule', 'workflow_dispatch'} and re.fullmatch(r'[0-9]{1,20}', run_id or ''):
        receipt = dict(trigger=trigger, run_id=run_id, checked_at=now.isoformat(),
                       retrieved=[name for name, result in sources.items() if result['status'] == 'observed'])
        report['run'] = receipt
        if trigger == 'schedule':
            scheduled = receipt
    if scheduled:
        report['last_scheduled'] = scheduled
    return report


def main():
    import sys
    path = Path(sys.argv[1])
    previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    report = refresh(previous, datetime.now(timezone.utc), trigger=os.getenv('GITHUB_EVENT_NAME'),
                     run_id=os.getenv('GITHUB_RUN_ID'))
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
