import copy
import unittest
from ci.solana_fee import network_fee, render, SOL_FEE
from ci.asset_visual_use import render as visual_use
from ci.sources import ECB_FX, SPECTRUM_LIVE

class SolanaFeeTests(unittest.TestCase):
    def test_exact_integer_fee_and_rounding(self):
        self.assertEqual(network_fee(1), (5000,0,5000))
        self.assertEqual(network_fee(1,100_000,10_000), (5000,1000,6000))
        self.assertEqual(network_fee(2,400_001,1), (10000,1,10001))
        self.assertEqual(network_fee(1,1_400_000,3), (5000,5,5005))
        self.assertEqual(network_fee(2,absolute_priority=20001), (10000,20001,30001))
        for args in [(0,),(-1,), (True,), (1,1_400_001,1), (1,-1,0), (1,10,-1),
                     (1,10,1.5), (1,10,float('inf'))]:
            with self.assertRaises(ValueError):
                network_fee(*args)
        with self.assertRaises(ValueError):
            network_fee(1,10,1,absolute_priority=4)
        with self.assertRaises(ValueError):
            network_fee(1,absolute_priority=-1)

    def setUp(self):
        clock = '2026-12-30T06:00:00+00:00'
        self.market = {'built_at':clock,
                       'indicative_usd':{'SOL':{'source_url':SPECTRUM_LIVE,'time':clock,
                                                'retrieved_at':clock,'amount_usd':60.0}},
                       'indicative_jpy':{'SOL':{'source_url':ECB_FX,'rate_retrieved_at':clock,'fx_day':'2026-12-29',
                                                'amount_jpy':9000.0,'usd_per_eur':'1.0','jpy_per_eur':'150.0'}}}
    def test_bilingual_static_answer_no_quote_claim(self):
        for language in ('ja','en'):
            content = visual_use('SOL', language, self.market)
            for token in ('id="sol-network-fees"', '0.000005 SOL', '0.000006 SOL', '0.000015 SOL',
                          '¥0.0450','¥0.0540','¥0.1350', '2026-12-29', SOL_FEE, 'v0', 'v1',
                          'CoinSpectrum · CC BY 4.0', '/art/sol.webp', 'details'):
                self.assertIn(token,content)
            self.assertNotIn('<script',content)
            self.assertIn('実測手数料・見積もりではありません' if language=='ja' else 'Not an observed fee or quote',content)
            self.assertIn('取引所の出庫料金' if language=='ja' else 'exchange withdrawal charges',content)

    def test_missing_or_mismatched_reference_does_not_fabricate_yen(self):
        for language in ('ja','en'):
            content = render(language,None)
            self.assertIn('0.000005 SOL',content)
            self.assertNotIn('¥',content)
            bad=copy.deepcopy(self.market)
            bad['indicative_jpy']['SOL']['amount_jpy']=10000.0
            self.assertNotIn('¥',render(language,bad))
            future=copy.deepcopy(self.market)
            future['indicative_usd']['SOL']['time']='2026-12-31T06:00:00+00:00'
            self.assertNotIn('¥',render(language,future))
