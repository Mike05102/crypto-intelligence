import unittest
from ci.asset_pages import asset_signal_coverage_links

class AssetSignalCoverageLinksTests(unittest.TestCase):
    def test_sparse_assets_have_honest_crosslinks(self):
        market = {'quote_audit':{'by_asset':{'ELF':{}}},
                  'signals':{'coverage_path':'signal-coverage.json',
                             'rules':{'CI-S01':[], 'CI-S02':[]},
                             'coverage':{'CI-S01':{'ELF':{'checks':0}},
                                         'CI-S02':{'OTHER':{'checks':9}}}}}
        path={'ja':'/price-move-research/', 'en':'/en/price-move-research/'}
        ja=asset_signal_coverage_links(market,'ELF','ja',path)
        en=asset_signal_coverage_links(market,'ELF','en',path)
        self.assertIn('0種類',ja)
        self.assertIn('0 of 2',en)
        self.assertIn('href="/price-move-research/#current-rule-coverage"',ja)
        self.assertIn('href="/en/price-move-research/#current-rule-coverage"',en)
        self.assertIn('href="/signal-evidence.csv"',ja)
        self.assertIn('href="/signal-evidence.csv"',en)
        self.assertEqual(asset_signal_coverage_links(market,'OTHER','ja',path),'')
        self.assertEqual(asset_signal_coverage_links(None,'ELF','ja',path),'')
        market['signals']['coverage']['CI-S01']['ELF']['checks']=2
        self.assertIn('1 of 2',asset_signal_coverage_links(market,'ELF','en',path))


if __name__=='__main__':
    unittest.main()
