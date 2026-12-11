import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from ci.btc_cap import DAY, boundary_values, collect, issuance
from ci.sources import BTC_BOUNDARY_QUOTE_TERMS


def sample(points):
    return json.dumps(dict(
        interval='24h', reduction=dict(method='exact'), metric=dict(
            id='ckh.CumulativeIssued', unit='BTC', method=dict(
                id='ckh-native-v1:ckh.CumulativeIssued', sourceName='Bitcoin Core mainnet, locally validated')),
        points=points))


class BitcoinCapitalization(unittest.TestCase):
    def test_grants_no_value_to_partial_or_future_issuance(self):
        points = [
            dict(t=DAY, v='20000000', finality='final'),
            dict(t=2*DAY, v='20000001', finality='partial'),
            dict(t=3*DAY, v='20000002', finality='final'),
        ]
        self.assertEqual(issuance(sample(points), 3*DAY), {2*DAY: 20_000_000})

    def test_cap_requires_exact_price_boundary(self):
        hist = dict(currency='USD', source_url='price', retrieved_at='retrieved',
                    rows=[dict(end=DAY, close=99), dict(end=2*DAY, close=100)])
        with patch('ci.btc_cap.get', return_value=(sample([dict(t=DAY, v='10', finality='final')]), 'issued')):
            result = collect(hist, datetime.fromtimestamp(3*DAY, timezone.utc))
        self.assertTrue(result['estimated'])
        self.assertEqual(result['recent'], [dict(end=2*DAY, amount_usd=1000, issued_btc=10, close_usd=100)])

    def test_prospective_series_uses_final_matching_days_and_observed_quotes(self):
        quote = dict(observed=True, source_id='alternative-ticker', source_kind='prospective_sampled_quote',
                     price_boundary=2*DAY, native_finality='final', price_finality='final',
                     source_observed_at=2*DAY-65, value_exact='100')
        method = dict(id='ckh-daily-capitalization-priced-prefix-v1:ckh.DailyIssuedSupplyMarketValueUSD',
                      priceSources=[dict(source_id='alternative-ticker', source_url=BTC_BOUNDARY_QUOTE_TERMS,
                                         commercial_use_admitted=True)])
        point = dict(t=DAY, v='1000', finality='final', inputSourceQuality={'b':quote})
        market = dict(metric=dict(id='ckh.DailyIssuedSupplyMarketValueUSD', unit='USD', method=method),
                      interval='24h', reduction={'method':'exact'}, points=[point])
        self.assertEqual(boundary_values(json.dumps(market), {2*DAY:10}, 3*DAY)[0]['close_usd'], 100)
        self.assertFalse(boundary_values(json.dumps(market), {DAY:10}, 3*DAY))
        quote['source_observed_at'] = 2*DAY - 901
        self.assertFalse(boundary_values(json.dumps(market), {2*DAY:10}, 3*DAY))
        quote['source_observed_at'] = 2*DAY - 65
        point['v'] = '1200'
        with self.assertRaises(ValueError):
            boundary_values(json.dumps(market), {2*DAY:10}, 3*DAY)
