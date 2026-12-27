import copy
import unittest
from ci.asset_price_reference import observation, render
from ci.sources import ECB_FX, SPECTRUM_LIVE

def fixture():
    return {'built_at':'2026-12-27T09:37:39+00:00',
            'indicative_usd':{'BTC':{'source_url':SPECTRUM_LIVE,'amount_usd':50000,'time':'2026-12-27T09:37:00+00:00','retrieved_at':'2026-12-27T09:37:10+00:00'}},
            'indicative_jpy':{'BTC':{'source_url':ECB_FX,'amount_jpy':8000000,'fx_day':'2026-12-24','usd_per_eur':'1.1','jpy_per_eur':'176','rate_retrieved_at':'2026-12-27T09:37:20+00:00'}}}

class AssetPriceReferenceTest(unittest.TestCase):
    def test_bilingual_quantities_and_clocks(self):
        for lang in ('ja','en'):
            html=render(fixture(),'BTC',lang)
            self.assertIn('¥8,000,000',html)
            for q,value in (('0.001','8,000'),('0.01','80,000'),('0.1','800,000')):
                self.assertIn(f'{q} BTC</th><td>¥{value}',html)
            self.assertIn('ECB 2026-12-24',html)
            self.assertEqual(html.count('<time datetime='),3)
            self.assertIn('#signals/BTC/chart',html)
            for yen,qty in ((1000,'0.000125'),(10000,'0.00125'),(100000,'0.0125')):
                self.assertIn(f'data-yen-example="{yen}">{qty} BTC',html)
            self.assertIn('data-rate="8000000"',html)
            self.assertIn('src="/asset-price-converter.mjs"',html)
    def test_reject_mismatch_and_missing(self):
        for key,value in [('amount_jpy',0),('amount_jpy',8000010),('fx_day','2026-12-01'),('fx_day','2026-12-28'),('rate_retrieved_at','2026-12-28T00:00:00+00:00'),('source_url','https://other.example/')]:
            market=fixture();market['indicative_jpy']['BTC'][key]=value
            self.assertIsNone(observation(market,'BTC'))
            self.assertEqual(render(market,'BTC','ja'),'')
        self.assertIsNone(observation({},'BTC'))
        self.assertIsNone(observation(fixture(),'XRP'))
