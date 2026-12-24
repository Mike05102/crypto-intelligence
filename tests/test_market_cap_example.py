import copy
import unittest

from ci.site import market_cap_example, market_basics
from ci.sources import MARKET_TICKERS


class MarketCapExampleTests(unittest.TestCase):
    def setUp(self):
        common = dict(time='2026-12-24T13:00:00+00:00',
                      retrieved_at='2026-12-24T13:05:00+00:00', source_url=MARKET_TICKERS)
        self.market = dict(built_at='2026-12-24T13:06:00+00:00', latest_tickers={
            'XRP': dict(common, amount_usd=.8, reported_circulating=64e9, cap_usd=51.2e9),
            'SOL': dict(common, amount_usd=60, reported_circulating=600e6, cap_usd=36e9)
        })

    def test_compares_lower_unit_price_and_larger_market_cap_with_same_clock(self):
        for language, base, supply, cap in (('ja', '/', '640.00', '512.00'),
                                            ('en', '/en/', '64.00', '51.20')):
            result = market_cap_example(self.market, language)
            self.assertIn(result, market_basics(language, (), self.market))
            self.assertIn(f'href="{base}assets/xrp/"', result)
            self.assertIn(f'href="{base}assets/sol/"', result)
            self.assertIn(f'<td>0.8</td><td>{supply}</td><td>{cap}</td>', result)
            self.assertIn('1.33%', result)
            self.assertIn('1.42', result)
            self.assertIn(MARKET_TICKERS, result)
            self.assertIn('/market.json', result)
            self.assertIn('2%' , result)
        self.assertEqual(market_cap_example(None, 'ja'), '')

    def test_inconsistent_missing_stale_or_mixed_observations_are_suppressed(self):
        for field, value in (('source_url','https://example.invalid'), ('amount_usd',0),
                             ('amount_usd',float('nan')), ('amount_usd',True),
                             ('reported_circulating',-1), ('cap_usd',99e9),
                             ('time','2026-12-24T13:01:00+00:00'),
                             ('time','2026-12-24T14:00:00+00:00'),
                             ('retrieved_at','2026-12-24T13:08:00+00:00')):
            m = copy.deepcopy(self.market)
            m['latest_tickers']['XRP'][field] = value
            self.assertEqual(market_cap_example(m, 'en'), '', field)
        m = copy.deepcopy(self.market)
        del m['latest_tickers']['SOL']
        self.assertEqual(market_cap_example(m, 'ja'), '')
        m = copy.deepcopy(self.market)
        m['built_at'] = '2026-12-24T14:01:00+00:00'
        self.assertEqual(market_cap_example(m, 'ja'), '')

    def test_reversal_is_not_hardcoded(self):
        m = copy.deepcopy(self.market)
        m['latest_tickers']['XRP'].update(amount_usd=100, cap_usd=6.4e12)
        result = market_cap_example(m, 'en')
        self.assertIn('SOL has about 60% of the unit price of XRP', result)


if __name__ == '__main__':
    unittest.main()
