import re
import unittest
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError

from PIL import Image
from ci.briefing import hourly_post_material
from ci.official_news import PROJECT_FEEDS, URLS, catalog, entries, item_key, refresh, strategy_filings
from ci.outreach import top3_posts
from ci.share_art import POST_ART_LIMIT, save_top3_image
from ci.sources import MARKET_TICKERS, SEC_NEWS, STRATEGY_FILINGS

FEED = """<rss><channel>
<item><title>SEC digital assets notice</title><link>https://www.sec.gov/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
<item><title>Crypto notice from another host</title><link>https://example.invalid/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
</channel></rss>""".encode()
EMPTY = b'<rss><channel/></rss>'
ISSUER = b'''<feed xmlns="http://www.w3.org/2005/Atom"><company-info><cik>0001050446</cik></company-info>
<entry><content><accession-number>0001193125-26-488929</accession-number><filing-type>8-K</filing-type>
<items-desc>items 7.01 and 8.01</items-desc>
<filing-href>https://www.sec.gov/Archives/edgar/data/1050446/000119312526488929/0001193125-26-488929-index.htm</filing-href>
</content><updated>2026-12-07T08:00:16-05:00</updated></entry></feed>'''


def payload(url):
    if url in PROJECT_FEEDS.values():
        return b'[]'
    if url == STRATEGY_FILINGS:
        return ISSUER
    return FEED if url == SEC_NEWS else EMPTY


class OfficialNews(unittest.TestCase):
    def test_post_rank_is_retail_wide_and_expired_values_drop_out(self):
        when = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        quote = dict(time=(when - timedelta(minutes=15)).isoformat(), retrieved_at=when.isoformat(),
                     source_url=MARKET_TICKERS, change_24h=.07, name='aelf')
        table = dict(ELF=quote, BTC=quote | {'change_24h':.04}, SOL=quote | {'change_24h':.02},
                     XRP=quote | {'change_24h':.10, 'time':(when - timedelta(hours=2)).isoformat()},
                     TEST=quote | {'change_24h':.30})
        origin = 'https://crypto-intelligence.pages.dev'
        result = top3_posts(dict(table=table, volume={}), {'ELF','BTC','SOL','XRP'}, {'ELF':'aelf'}, {}, when, origin)
        self.assertEqual([(r['rank'],r['symbol']) for r in result['items']], [(1,'ELF'),(2,'BTC'),(3,'SOL')])
        first = result['items'][0]
        self.assertIn('/assets/elf/?utm_source=x&', first['post']['ja'])
        self.assertIn('ELF +7.00%', first['post']['en'])
        self.assertIn('107.00', first['graph']['svg'])
        self.assertIsNone(first['turnover'])
        self.assertIsNone(first['official_news'])
        with TemporaryDirectory() as folder:
            meta = save_top3_image(Path(folder), result)
            picture = Path(folder, Path(meta['path']).name)
            self.assertEqual(sha256(picture.read_bytes()).hexdigest(), meta['sha256'])
            self.assertLessEqual(meta['bytes'], POST_ART_LIMIT)
            self.assertEqual(meta['expires_at'], first['expires_at'])
            self.assertEqual(meta['observation_ids'], [row['observation_id'] for row in result['items']])
            with Image.open(picture) as image:
                self.assertEqual((image.format, image.size), ('PNG', (1200, 630)))
        later = top3_posts(dict(table=table, volume={}), {'ELF'}, {}, {}, when + timedelta(hours=1), origin)
        self.assertEqual(later['items'], [])
        self.assertEqual(later['fallback']['field'], 'spike_study')

    def test_hourly_post_material_excludes_stale_and_unverified_prices(self):
        now = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        quote = dict(time=(now - timedelta(minutes=10)).isoformat(), retrieved_at=now.isoformat(),
                     source_url=MARKET_TICKERS, change_24h=-.02)
        table = dict(BTC=quote, ETH=quote | {'time':(now - timedelta(hours=1)).isoformat()},
                     XRP=quote | {'retrieved_at':(now + timedelta(minutes=1)).isoformat()},
                     SOL=quote | {'source_url':'https://example.invalid/'})
        material = hourly_post_material(table, now, 'https://crypto-intelligence.pages.dev')
        self.assertEqual(material['time_slots_jst'], ('06:00', '12:00', '21:00'))
        self.assertEqual(material['fallback']['field'], 'spike_study')
        item, = material['items']
        self.assertEqual(item['symbol'], 'BTC')
        self.assertEqual(item['expires_at'], '2026-12-12T03:50:00+00:00')
        self.assertIn('11:50 JST', item['summary']['ja'])
        self.assertIn('-2.00%', item['summary']['en'])
        self.assertIn('/en/assets/btc/?utm_source=x&', item['share_urls']['x']['en'])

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
        filing, = strategy_filings(ISSUER, when).values()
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
