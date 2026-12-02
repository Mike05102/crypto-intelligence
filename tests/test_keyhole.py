import json
import unittest
from datetime import datetime, timezone

from ci.keyhole import DAY, parse


class DailyIndexTests(unittest.TestCase):
    def test_accepts_only_exact_completed_days(self):
        sample = dict(interval='24h', metric=dict(id='eth.PriceUSD', unit='USD/ETH', method=dict(
            sourceName='CryptoKeyhole price index', timestampConvention='utc_period_start_exclusive_end')),
            reduction=dict(method='exact'), points=[
                dict(t=DAY, v='42.5', finality='final'),
                dict(t=DAY*2, v='43', finality='partial'),
                dict(t=DAY*3, v='43.1', finality='final'),
            ])
        self.assertEqual(parse(json.dumps(sample), 'eth.PriceUSD', DAY*3), {DAY*2: 42.5})
        sample['reduction']['method'] = 'downsampled'
        with self.assertRaises(ValueError):
            parse(json.dumps(sample), 'eth.PriceUSD', DAY*3)


    def test_excludes_pre_migration_index_history(self):
        start = int(datetime(2025, 7, 11, tzinfo=timezone.utc).timestamp())
        sample = dict(interval='24h', metric=dict(id='sky.PriceUSD', unit='USD/SKY', method=dict(
            sourceName='CryptoKeyhole price index', timestampConvention='utc_period_start_exclusive_end')),
            reduction=dict(method='exact'), points=[
                dict(t=start-DAY, v='0.01', finality='final'),
                dict(t=start, v='0.02', finality='final'),
            ])
        self.assertEqual(parse(json.dumps(sample), 'sky.PriceUSD', start+DAY), {start+DAY: 0.02})
