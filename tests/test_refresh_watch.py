from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from ci.refresh_watch import current_slot, market_due, news_due, observe


class RefreshWatchTests(unittest.TestCase):
    now = datetime(2026, 12, 13, 12, 35, tzinfo=timezone.utc)

    def test_news_retries_missing_or_bad_publication_but_keeps_the_cooldown(self):
        index = dict(checked_at=(self.now - timedelta(minutes=30)).isoformat(),
                     run=dict(run_id='31', retrieved=['FSA']), market=dict(price={'BTC': {}}))
        posts = dict(run='31', image=dict(expires_at=(self.now + timedelta(minutes=20)).isoformat()))
        self.assertFalse(news_due(index, posts, self.now))
        self.assertFalse(news_due(index, dict(run='31', image=None), self.now))
        self.assertTrue(news_due(index, posts, self.now + timedelta(minutes=6)))
        self.assertTrue(news_due(index, dict(posts, run='30'), self.now))
        self.assertTrue(news_due(dict(index, run=dict(run_id='31', retrieved=[])), posts, self.now))
        self.assertFalse(news_due(dict(index, checked_at=self.now.isoformat()), {}, self.now))
        self.assertTrue(news_due(index, dict(posts, items=[{}, {}, {}], image=None), self.now))
        self.assertTrue(news_due(index, posts, self.now + timedelta(minutes=15)))
        self.assertTrue(news_due({}, {}, self.now))

    def test_market_requires_publication_of_the_current_receipt_with_bounded_retry(self):
        slot = current_slot(self.now)
        self.assertEqual(slot, 'v2:2026-12-13/2')
        self.assertTrue(market_due({}, self.now))
        receipt = dict(run_id='101', slot=slot, recorded_at=self.now.isoformat())
        public = dict(refresh=dict(slot=slot, run_id='100'))
        self.assertFalse(market_due(public, self.now, receipt))
        due_at = self.now + timedelta(minutes=25)
        self.assertTrue(market_due(public, due_at, receipt))
        self.assertFalse(market_due(public, due_at, dict(receipt, deployment_attempt=2)))
        self.assertFalse(market_due(dict(refresh=receipt), due_at, receipt))

    def test_uses_matching_news_and_posts_across_cache_aliases(self):
        index = dict(checked_at=(self.now - timedelta(minutes=30)).isoformat(),
                     run=dict(run_id='31', retrieved=['FSA']), market=dict(price={'BTC': {}}))
        posts = dict(run='31', items=[dict(symbol='BTC')])
        older = dict(index, checked_at=(self.now - timedelta(minutes=55)).isoformat(),
                     run=dict(run_id='30', retrieved=['FSA']))
        for reads in ((older, posts, index, dict(run='30'), {}),
                      (index, dict(run='30'), index, posts, {})):
            with patch('ci.refresh_watch.get_json', side_effect=reads):
                report = observe(self.now)
            self.assertFalse(report['news_due'])
            self.assertEqual(report['top3'], ['BTC'])
