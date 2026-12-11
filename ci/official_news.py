"""Publish a small, independently refreshed index of official releases."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.news import parse_releases
from ci.sources import (BTC_BULLETINS, CFTC_NEWS, EF_NEWS, FED_NEWS, FSA_NEWS, GMO_NEWS, HOURLY_RELEASE_ASSETS,
                        RELEASE_FEEDS, RELEASE_REPOSITORIES, SEC_NEWS, SOURCES, STRATEGY_FILINGS, ZAIF_NEWS)

ASSETS = r'\b(?:crypto[ -]?assets?|cryptocurrenc\w+|crypto|digital assets?|stablecoins?|bitcoin|ethereum|tokeniz\w+)\b'

FEEDS = {
    'FSA': (FSA_NEWS, 'www.fsa.go.jp', re.compile('暗号資産|仮想通貨|ステーブルコイン'), None),
    'SEC': (SEC_NEWS, 'www.sec.gov', re.compile(ASSETS, re.I), None),
    'CFTC': (CFTC_NEWS, 'www.cftc.gov', re.compile(ASSETS, re.I), None),
    'FED': (FED_NEWS, 'www.federalreserve.gov', re.compile(ASSETS + r'|\bFedNow\b', re.I), None),
    'EF': (EF_NEWS, 'blog.ethereum.org', re.compile(r'\S'),
           {'Protocol Announcements', 'Research & Development', 'Ecosystem Development'}),
    'BTC-BLOG': (BTC_BULLETINS, 'bitcoincore.org', re.compile(r'\bCVE-\d{4}-\d+\b', re.I), None),
}
EXCHANGE_TOPICS = (
    (re.compile(r'上場|取扱い?(?:開始|終了|廃止|停止)'), 'listing', '現物取扱に関する告知', 'Spot availability notice'),
    (re.compile(r'ステーキング|報酬|入出金|入金|出金|送付|メンテナンス|障害|取引停止'),
     'service', 'サービス運用に関する告知', 'Service update'),
    (re.compile(r'定期情報開示|ハードフォーク'), 'protocol', '銘柄に関する告知', 'Asset disclosure'),
)
EXCHANGES = {'GMO': (GMO_NEWS, 'coin.z.com', 'GMOコイン', 'GMO Coin'),
             'ZAIF': (ZAIF_NEWS, 'corp.zaif.jp', 'Zaif', 'Zaif')}
LIMIT = 20
PROJECT_FEEDS = {symbol: RELEASE_FEEDS[symbol] for symbol in HOURLY_RELEASE_ASSETS}
URLS = ({name: config[0] for name, config in FEEDS.items()} | PROJECT_FEEDS
        | {name: config[0] for name, config in EXCHANGES.items()} | {'MSTR': STRATEGY_FILINGS})
NOTES = {
    'https://coin.z.com/jp/news/2026/12/16851': (
        'GMOコイン、ステーキング報酬の配布完了を発表', 'GMO Coin says it completed a staking payout'),
    'https://corp.zaif.jp/info/20261208-1': (
        'Zaif、Symbolネットワークの事象がXYMの報酬に及ぼす影響を公表',
        'Zaif reports how a Symbol network incident affects XYM staking rewards'),
    'https://www.sec.gov/Archives/edgar/data/1050446/000119312526488929/0001193125-26-488929-index.htm': (
        'Strategy、株式売却を原資にビットコインを追加取得',
        'Strategy reports additional bitcoin purchases funded through stock sales'),
}


def catalog():
    publishers = {'EF': ('ETH', ['イーサリアム財団', 'Ethereum Foundation']),
                  'BTC-BLOG': ('BTC', ['Bitcoin Coreの技術告知', 'Bitcoin Core bulletins'])}
    feeds = []
    for name, (_, domain, _, _) in FEEDS.items():
        asset, label = publishers.get(name, ('', [name, name]))
        feeds.append(dict(id=name, host=domain, asset=asset, category='protocol' if asset else 'regulation', name=label))
    feeds.extend(dict(id=symbol, host='github.com', asset=symbol, category='protocol',
                      name=[RELEASE_REPOSITORIES[symbol]] * 2) for symbol in PROJECT_FEEDS)
    feeds.extend(dict(id=name, host=host, asset='', category='service', name=[ja, en])
                 for name, (_, host, ja, en) in EXCHANGES.items())
    feeds.append(dict(id='MSTR', host='www.sec.gov', asset='BTC', category='adoption',
                      name=['Strategy（SEC提出資料）', 'Strategy (SEC filings)']))
    return [dict(row, source=URLS[row['id']], terms=SOURCES[URLS[row['id']]]['terms']) for row in feeds]


def item_key(url):
    parsed = urlsplit(url)
    query = urlencode(sorted((key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                             if not key.lower().startswith('utm_')))
    return parsed._replace(path=parsed.path.rstrip('/') or '/', query=query, fragment='').geturl()


def entries(body, domain, terms, retrieved_at, categories=None, *, feed=None):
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
        row = dict(url=url, published_at=published.astimezone(timezone.utc).isoformat(), retrieved_at=retrieved_at)
        if feed in EXCHANGES:
            _, _, ja, en = EXCHANGES[feed]
            topic = next((topic for topic in EXCHANGE_TOPICS if topic[0].search(title)), None)
            if topic is None or re.search('キャンペーン|プレゼント', title):
                continue
            row['category'] = topic[1]
            row['symbols'] = sorted(set(re.findall(r'[（(]([A-Z][A-Z0-9-]{1,11})[）)]', title))
                                    | ({'XYM'} if 'XYMステーキング' in title else set()))
            row['title_ja'], row['title'] = NOTES.get(url, (f'{ja}、{topic[2]}を公表', f'{en} publishes a {topic[3].lower()}'))
        elif feed == 'BTC-BLOG':
            if '/disclose-' not in parsed.path:
                continue
            notice = terms.search(title).group(0).upper()
            row['title_ja'] = f'Bitcoin Coreがセキュリティ情報を公開（{notice}）'
            row['title'] = f'Bitcoin Core publishes a security bulletin ({notice})'
        else:
            row['title'] = title
        result[url] = row
    return result


def strategy_filings(body, retrieved_at):
    document = ElementTree.fromstring(body)
    ns = {'a': 'http://www.w3.org/2005/Atom'}
    if document.findtext('a:company-info/a:cik', namespaces=ns) != '0001050446':
        raise ValueError('Unexpected EDGAR issuer')
    result = {}
    cutoff = datetime.fromisoformat(retrieved_at)
    for entry in document.findall('a:entry', ns):
        content = entry.find('a:content', ns)
        if content is None or content.findtext('a:filing-type', namespaces=ns) != '8-K':
            continue
        accession = content.findtext('a:accession-number', '', ns)
        items = re.findall(r'\d+\.\d+', content.findtext('a:items-desc', '', ns))
        if not {'7.01', '8.01'} <= set(items) or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
            continue
        publication = datetime.fromisoformat(entry.findtext('a:updated', '', ns))
        url = ('https://www.sec.gov/Archives/edgar/data/1050446/' + accession.replace('-', '')
               + '/' + accession + '-index.htm')
        if publication.tzinfo is None or publication > cutoff or content.findtext('a:filing-href', '', ns) != url:
            continue
        ja, en = NOTES.get(url, ('Strategy、重要事象に関する臨時報告書を提出',
                                 'Strategy files a current report on material events'))
        result[url] = dict(url=url, title=en, title_ja=ja, category='adoption',
                           published_at=publication.astimezone(timezone.utc).isoformat(), retrieved_at=retrieved_at)
        if len(result) == LIMIT:
            break
    return result


def refresh(previous, now, fetch=get, *, trigger=None, run_id=None):
    cutoff = (now - timedelta(days=45)).isoformat()

    def collect(name):
        earlier = previous.get('sources', {}).get(name, {})
        articles = {item_key(row['url']): row for row in earlier.get('items', [])}
        last_success = earlier.get('last_success')
        try:
            body, retrieved_at = fetch(URLS[name], 900)
            if name in PROJECT_FEEDS:
                current = {item_key(row['url']): dict(url=row['url'], title=row['title'][1], title_ja=row['title'][0],
                           published_at=row['published_at'], retrieved_at=row['retrieved_at'])
                           for row in parse_releases(body, name, retrieved_at)}
            elif name in EXCHANGES:
                _, domain, _, _ = EXCHANGES[name]
                current = entries(body, domain, re.compile(r'\S'), retrieved_at, feed=name)
            elif name == 'MSTR':
                current = strategy_filings(body, retrieved_at)
            else:
                _, domain, terms, categories = FEEDS[name]
                current = entries(body, domain, terms, retrieved_at, categories, feed=name)
            for key, row in current.items():
                if key not in articles or any(articles[key][field] != row[field] for field in ('title', 'published_at')):
                    articles[key] = row
            last_success = retrieved_at
            status = 'observed'
        except (ValueError, KeyError, TypeError, AttributeError, URLError, TimeoutError, ElementTree.ParseError):
            status = 'unavailable'
        items = sorted((row for row in articles.values() if row['published_at'] >= cutoff),
                       key=lambda row: (row['published_at'], row['url']), reverse=True)
        return name, dict(status=status, last_success=last_success, items=items[:LIMIT])

    with ThreadPoolExecutor(max_workers=6) as pool:
        sources = dict(pool.map(collect, URLS))
    report = dict(version=1, checked_at=now.isoformat(), sources=sources)
    scheduled = previous.get('last_scheduled')
    history = previous.get('scheduled_history', [scheduled] if scheduled else [])
    if trigger in {'schedule', 'workflow_dispatch'} and re.fullmatch(r'[0-9]{1,20}', run_id or ''):
        receipt = dict(trigger=trigger, run_id=run_id, checked_at=now.isoformat(), source_count=len(sources),
                       retrieved=[name for name, result in sources.items() if result['status'] == 'observed'])
        report['run'] = receipt
        if trigger == 'schedule':
            scheduled = receipt
            history = [*filter(lambda run: run['run_id'] != run_id, history), receipt]
    if scheduled:
        report['last_scheduled'] = scheduled
    report['scheduled_history'] = history[-48:]
    return report


def main():
    import sys
    path = Path(sys.argv[1])
    previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    report = refresh(previous, datetime.now(timezone.utc), trigger=os.getenv('GITHUB_EVENT_NAME'),
                     run_id=os.getenv('GITHUB_RUN_ID'))
    body = json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n'
    if len(body.encode()) > 160 * 1024:
        raise ValueError('Official release index exceeds its limit')
    temp = path.with_suffix('.tmp')
    temp.write_text(body, encoding='utf-8')
    temp.replace(path)
    print('Checked at', report['checked_at'])
    print({name: dict(status=source['status'], items=len(source['items']), last_success=source['last_success'])
           for name, source in report['sources'].items()})


if __name__ == '__main__':
    main()
