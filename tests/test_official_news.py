import unittest
from datetime import datetime, timezone
from urllib.error import URLError

from ci.official_news import PROJECT_FEEDS, item_key, refresh
from ci.sources import CFTC_NEWS, EF_NEWS, FED_NEWS, FSA_NEWS, SEC_NEWS

FEED = """<rss><channel>
<item><title>SEC digital assets notice</title><link>https://www.sec.gov/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
<item><title>Crypto notice from another host</title><link>https://example.invalid/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
</channel></rss>""".encode()


class OfficialNews(unittest.TestCase):
    def test_stale_sources_retain_first_receipt_and_visible_failure(self):
        when = datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)

        def fetch(url, ttl):
            if url in PROJECT_FEEDS.values():
                return b'[]', when.isoformat()
            self.assertIn(url, (FSA_NEWS, SEC_NEWS, CFTC_NEWS, FED_NEWS, EF_NEWS))
            if url != SEC_NEWS:
                return b'<rss><channel/></rss>', when.isoformat()
            return FEED, when.isoformat()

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
            return (b'[]' if url in PROJECT_FEEDS.values() else b'<rss><channel/></rss>'), when.isoformat()
        scheduled = refresh({}, when, fetch, trigger='schedule', run_id='914')
        manual = refresh(scheduled, when.replace(hour=15), fetch, trigger='workflow_dispatch', run_id='917')
        self.assertEqual(manual['last_scheduled']['run_id'], '914')
        self.assertEqual(manual['run']['run_id'], '917')
        self.assertEqual(scheduled['last_scheduled']['retrieved'], ['FSA', 'SEC', 'CFTC', 'FED', 'EF', 'BTC', 'SOL', 'XRP'])
        self.assertEqual(item_key('https://www.cftc.gov/release/?utm_source=index&edition=2#content'),
                         'https://www.cftc.gov/release?edition=2')
