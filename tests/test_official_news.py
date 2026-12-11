import json
import re
import unittest
from datetime import datetime, timezone
from urllib.error import URLError

from ci.official_news import PROJECT_FEEDS, URLS, catalog, entries, item_key, refresh, strategy_filings
from ci.sources import SEC_NEWS, STRATEGY_FILINGS

FEED = """<rss><channel>
<item><title>SEC digital assets notice</title><link>https://www.sec.gov/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
<item><title>Crypto notice from another host</title><link>https://example.invalid/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
</channel></rss>""".encode()
EMPTY = b'<rss><channel/></rss>'
ISSUER = dict(cik='0001050446', filings={'recent':dict(form=['8-K', '8-K'], items=['7.01,8.01', '8.01'],
    accessionNumber=['0001193125-26-488929', '0001193125-26-488930'],
    primaryDocument=['mstr-20261207.htm', 'mstr-20261207.htm'],
    acceptanceDateTime=['2026-12-07T13:00:16Z', '2026-12-07T13:00:17Z'])})


def payload(url):
    if url in PROJECT_FEEDS.values():
        return b'[]'
    if url == STRATEGY_FILINGS:
        return json.dumps(ISSUER).encode()
    return FEED if url == SEC_NEWS else EMPTY


class OfficialNews(unittest.TestCase):
    def test_stale_sources_retain_first_receipt_and_visible_failure(self):
        when = datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)

        def fetch(url, ttl):
            self.assertIn(url, URLS.values())
            return payload(url), when.isoformat()

        first = refresh({}, when, fetch)
        self.assertEqual(len(first['sources']['SEC']['items']), 1)
        self.assertEqual(first['sources']['SEC']['items'][0]['published_at'], '2026-12-04T14:00:00+00:00')

        def interrupted(url, ttl):
            if url == SEC_NEWS:
                raise URLError('temporarily unavailable')
            return fetch(url, ttl)

        second = refresh(first, when.replace(hour=15), interrupted)
        self.assertEqual(second['sources']['SEC']['status'], 'unavailable')
        self.assertEqual(second['sources']['SEC']['items'], first['sources']['SEC']['items'])
        self.assertEqual(second['sources']['SEC']['last_success'], when.isoformat())
        self.assertNotEqual(second['checked_at'], second['sources']['SEC']['last_success'])

    def test_manual_refresh_cannot_replace_scheduled_receipt(self):
        when = datetime(2026, 12, 4, 14, 41, tzinfo=timezone.utc)
        def fetch(url, _ttl):
            return payload(url), when.isoformat()
        scheduled = refresh({}, when, fetch, trigger='schedule', run_id='914')
        manual = refresh(scheduled, when.replace(hour=15), fetch, trigger='workflow_dispatch', run_id='917')
        self.assertEqual(manual['last_scheduled']['run_id'], '914')
        self.assertEqual(manual['run']['run_id'], '917')
        self.assertEqual(scheduled['last_scheduled']['retrieved'], list(URLS))
        self.assertEqual(manual['scheduled_history'], [scheduled['run']])
        second = refresh(manual, when.replace(hour=16), fetch, trigger='schedule', run_id='919')
        self.assertEqual([run['run_id'] for run in second['scheduled_history']], ['914', '919'])
        self.assertEqual(item_key('https://www.cftc.gov/release/?utm_source=index&edition=2#content'),
                         'https://www.cftc.gov/release?edition=2')

    def test_company_and_exchange_publish_only_factual_metadata_and_original_text(self):
        when = '2026-12-10T22:00:00+00:00'
        filing, = strategy_filings(json.dumps(ISSUER), when).values()
        self.assertEqual(filing['published_at'], '2026-12-07T13:00:16+00:00')
        self.assertIn('bitcoin purchases', filing['title'])
        feed = '''<rss><channel><item><title>特別な文章（ETH）の送付を一時停止</title>
        <link>https://coin.z.com/jp/news/2026/12/1/</link><pubDate>10 Dec 2026 03:01:00 +0000</pubDate>
        <description>本文</description></item></channel></rss>'''
        article, = entries(feed, 'coin.z.com', re.compile(r'\S'), when, feed='GMO').values()
        self.assertEqual(article['symbols'], ['ETH'])
        self.assertEqual(article['category'], 'service')
        self.assertNotIn('特別な文章', str(article))
        self.assertNotIn('本文', str(article))
        self.assertEqual(len({feed['source'] for feed in catalog()}), len(URLS))
