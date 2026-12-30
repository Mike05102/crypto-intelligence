import copy
import unittest
from decimal import Decimal
from ci.jpy_price_check import yen_comparison, render, JVCEA, GMO_MARKET, GMO_CLOSE
from ci.sources import ECB_FX, MARKET_TICKERS, SPECTRUM_LIVE


class JpyPriceCheckTests(unittest.TestCase):
    def setUp(self):
        self.m = {
            'built_at':'2026-12-30T01:06:00+00:00',
            'latest_tickers':{'BTC':{'amount_usd':100.0,'time':'2026-12-30T01:00:00+00:00',
                                     'retrieved_at':'2026-12-30T01:01:00+00:00','source_url':MARKET_TICKERS}},
            'indicative_usd':{'BTC':{'amount_usd':101.0,'time':'2026-12-30T01:04:00+00:00',
                                    'retrieved_at':'2026-12-30T01:05:00+00:00','source_url':SPECTRUM_LIVE}},
            'indicative_jpy':{'BTC':{'amount_jpy':15150.0,'usd_per_eur':'1.0','jpy_per_eur':'150.0',
                                     'fx_day':'2026-12-29','rate_retrieved_at':'2026-12-30T01:05:00+00:00','source_url':ECB_FX}}}
    
    def test_exact_conversion(self):
        row=yen_comparison(self.m)[0]
        self.assertEqual(row['symbol'],'BTC')
        self.assertEqual(row['a_yen'],Decimal('15000'))
        self.assertEqual(row['b_yen'],Decimal('15150'))
        self.assertEqual(row['difference'],Decimal('150'))
        self.assertEqual(row['relative'],Decimal('0.01'))
        self.assertEqual(row['gap'],240)
    
    def test_bad_or_uncertain_observations_are_excluded(self):
        for path,value in [
            (('indicative_jpy','BTC','amount_jpy'),16200),
            (('indicative_jpy','BTC','rate_retrieved_at'),'2026-12-31T00:00:00+00:00'),
            (('latest_tickers','BTC','source_url'),'https://untrusted.example/prices'),
            (('latest_tickers','BTC','time'),'2026-12-30T00:55:00+00:00'),
            (('latest_tickers','BTC','retrieved_at'),'2026-12-29T00:00:00+00:00'),
        ]:
            broken=copy.deepcopy(self.m)
            target=broken
            for key in path[:-1]:target=target[key]
            target[path[-1]]=value
            if path[-1]=='time' and value.endswith('00:55:00+00:00'):
                # Difference must exceed 10 minutes.
                target[path[-1]]='2026-12-30T00:53:00+00:00'
            self.assertEqual(yen_comparison(broken), [])
        crossing=copy.deepcopy(self.m)
        crossing['built_at']='2026-12-30T00:06:00+00:00'
        crossing['latest_tickers']['BTC'].update(time='2026-12-29T23:59:00+00:00',retrieved_at='2026-12-30T00:00:00+00:00')
        crossing['indicative_usd']['BTC'].update(time='2026-12-30T00:04:00+00:00',retrieved_at='2026-12-30T00:05:00+00:00')
        crossing['indicative_jpy']['BTC']['rate_retrieved_at']='2026-12-30T00:05:00+00:00'
        self.assertEqual(yen_comparison(crossing), [])
        
    def test_bilingual_sources_and_explicit_non_domestic_label(self):
        for lang in ('ja','en'):
            html=render(self.m,lang)
            for key in (JVCEA,GMO_MARKET,GMO_CLOSE,'¥15,000','¥15,150','+¥150','+1.000%',
                        'data-jpy-feed-count="1"','2026-12-29','#round-trip-cost'):
                self.assertIn(key,html)
            self.assertIn('国内円建ての約定価格ではありません' if lang=='ja' else 'not Japanese executable prices',html)
            self.assertNotIn('<script',html)
            empty=render(None,lang)
            self.assertIn(JVCEA,empty)
            self.assertNotIn('¥',empty)
