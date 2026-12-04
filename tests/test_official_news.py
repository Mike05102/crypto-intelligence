import unittest
from datetime import datetime, timezone
from urllib.error import URLError

from ci.official_news import refresh
from ci.sources import FSA_NEWS, SEC_NEWS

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
            self.assertIn(url, (FSA_NEWS, SEC_NEWS))
            if url == FSA_NEWS:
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
