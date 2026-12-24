import copy
import unittest

from ci.asset_pages import (reference_coverage_metrics, reference_directory_summary,
                            reference_archive_count, asset_reference_coverage)
from ci.sources import SPECTRUM_LIVE


class ReferenceCoveragePageTests(unittest.TestCase):
    def setUp(self):
        self.market = {'reference_archive': {
            'source_url': SPECTRUM_LIVE, 'path': 'reference-observations.json',
            'first': '2026-12-01T01:00:00+00:00', 'latest': '2026-12-02T12:59:00+00:00',
            'slot_hours': 6, 'slots': 5, 'by_asset': {'BTC': 3, 'ETH': 5, 'OTHER': 2}
        }}

    def test_missing_slots_and_per_asset_missingness_are_distinct(self):
        self.assertEqual(reference_coverage_metrics(self.market)[2:4], (7, 5))
        for lang in ('ja', 'en'):
            summary = reference_directory_summary(self.market, ['BTC', 'ETH', 'BCC'], lang)
            count = reference_archive_count(self.market, 'BTC', lang)
            empty = reference_archive_count(self.market, 'BCC', lang)
            available = asset_reference_coverage(self.market, 'BTC', lang)
            absent = asset_reference_coverage(self.market, 'BCC', lang)
            for section in (summary, available, absent):
                self.assertIn(SPECTRUM_LIVE, section)
                self.assertIn('/reference-observations.json', section)
            self.assertIn('data-reference-slots="3"', count)
            self.assertIn('data-reference-slots="0"', empty)
            self.assertIn('#signals/BTC/chart', available)
            self.assertNotIn('#signals/BCC/chart', absent)
            self.assertIn('2銘柄に' if lang == 'ja' else '2 have saved', summary)
            self.assertIn('1銘柄は' if lang == 'ja' else '1 of them are represented', summary)
            self.assertIn('保存なし2枠' if lang == 'ja' else '2 slots lack an archive record', available)
            self.assertIn('銘柄別欠測2枠' if lang == 'ja' else '2 retained slots lack this asset', available)
            self.assertIn('価格0' if lang == 'ja' else 'zero price', absent)

    def test_invalid_archive_does_not_claim_zero_coverage(self):
        for key, value in [('source_url', 'https://other.example'), ('slots', 8),
                           ('slot_hours', 12), ('slots', True), ('by_asset', {'BTC': 6}),
                           ('first', '2026-12-03T00:00:00+00:00'), ('latest', 'not-a-date')]:
            market = copy.deepcopy(self.market)
            market['reference_archive'][key] = value
            self.assertIsNone(reference_coverage_metrics(market))
            self.assertEqual(reference_directory_summary(market, ['BTC'], 'ja'), '')
            self.assertEqual(asset_reference_coverage(market, 'BTC', 'en'), '')
            self.assertEqual(reference_archive_count(market, 'BTC', 'ja'), '')
        self.assertEqual(reference_archive_count(None, 'BTC', 'ja'), '')


if __name__ == '__main__':
    unittest.main()
