import json
import unittest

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
