import unittest
from ci.search_pages import current_rule_coverage

class CurrentRuleCoverageTests(unittest.TestCase):
    def test_recent_historical_missing_and_examples(self):
        market={'built_at':'2026-12-24T00:00:00+00:00','quote_audit':{'by_asset':dict.fromkeys(['A','B','C'])},
                'signals':{'current_window_days':7,
                           'rules':{'CI-S03':['利用急増','Network usage surge']},
                           'coverage':{'CI-S03':{'A':{'checks':4,'latest':1798070400-86400},
                                               'B':{'checks':1,'latest':1798070400-8*86400},
                                               'C':{'checks':0,'latest':1798070400-86400},
                                               'OUT':{'checks':1,'latest':1798070400-86400}}}}}
        for lang in ('ja','en'):
            html=current_rule_coverage(market,lang)
            self.assertRegex(html,r'<td>1</td><td>1</td><td>1</td>')
            self.assertIn('#signals/A/fundamentals/CI-S03',html)
            self.assertNotIn('#signals/B/',html)
            self.assertNotIn('#signals/OUT/',html)
            self.assertIn('/signal-coverage.json',html)
        self.assertIn('/en/#signals/A/',current_rule_coverage(market,'en'))
        self.assertEqual(current_rule_coverage({'signals':{}},'ja'), '')

if __name__=='__main__':
    unittest.main()
