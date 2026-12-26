import copy,unittest
import test_return_windows
from ci.asset_risk import compute,description,report
from ci.volatility_report import report as all_assets

class AssetRisk(unittest.TestCase):
    def test_specific_observation_links_and_absence(self):
        market,symbols=test_return_windows.ReturnWindowsTests().fixture()
        study=compute(market);symbol=symbols[0]
        for lang,base in (('ja','/'),('en','/en/')):
            page=report(study,symbol,lang)
            self.assertIn(f'data-risk-symbol="{symbol}"',page)
            self.assertIn('data-risk-cohort="12"',page)
            self.assertIn('CryptoKeyhole · CC BY 4.0',page)
            self.assertIn(base+'price-move-research/#volatility',page)
            self.assertIn(base+'price-move-research/#drawdown-study',page)
            self.assertIn('2026-12-24',description(study,symbol,lang))
            self.assertIn(base+'assets/'+symbol.lower()+'/#historical-price-risk',all_assets(market,lang,[symbol.lower()]))
            self.assertNotIn(base+'assets/'+symbols[1].lower()+'/#historical-price-risk',all_assets(market,lang,[symbol.lower()]))
            self.assertEqual(report(study,'MISSING',lang),'')
            self.assertEqual(description(study,'MISSING',lang),'')
        broken=copy.deepcopy(market)
        broken['history'][symbol]['display_only']=True
        self.assertEqual(report(compute(broken),symbol,'en'),'')
