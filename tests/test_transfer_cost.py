import unittest
import subprocess
from ci.transfer_cost import terms_rows, calculator_data,render,asset_summary,ASSETS
class TransferCost(unittest.TestCase):
    def test_tables_and_calculator_share_terms(self):
        rows=terms_rows('ja',('BTC','ETH','XRP'))
        self.assertIn('0.0004 BTC / 最小 0.001 BTC',rows[1])
        self.assertIn('無料 / 最小 0.000000000000000001 ETH',rows[2])
        data=calculator_data({},'ja')
        self.assertEqual(data['BTC']['terms'][1],{'name':'bitFlyer','fee':'0.0004','minimum':'0.001'})
        self.assertEqual(data['LTC']['terms'][1]['fee'],'0.001')
        self.assertEqual(len(data),8)
        self.assertEqual(data['SOL']['terms'][1]['minimum'],'0.002')
        self.assertEqual(data['DOT']['terms'][1]['fee'],'0.1')
        self.assertEqual(data['LINK']['terms'][2]['minimum'],'0.000000000000000001')
        self.assertIn('id="transfer-cost-calculator"',render({},'ja'))
        self.assertIsNone(data['BTC']['rate'])

    def test_single_asset_search_answer_links_and_matches_terms(self):
        for lang,prefix in (('ja','/'),('en','/en/')):
            for symbol in ASSETS:
                html=asset_summary(symbol,lang)
                self.assertIn('id="asset-transfer-fee-comparison"',html)
                self.assertIn(prefix+'guides/japan-crypto-spot-check/#transfer-cost-calculator',html)
                self.assertIn(prefix+'guides/japan-crypto-spot-check/#crypto-transfer-fees',html)
                self.assertIn('2026-12-31',html)
                for name,value in terms_rows(lang,(symbol,)):
                    self.assertIn(name+' '+value,html)
            self.assertEqual(asset_summary('DOGE',lang),'')
            self.assertEqual(asset_summary('UNKNOWN',lang),'')

    def test_browser_calculation_logic(self):
        subprocess.run(["node","tests/transfer-cost.mjs"],check=True)
