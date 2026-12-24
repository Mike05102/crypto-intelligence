import unittest
from ci.search_pages import listing_access_distribution


class ListingAccessDistributionTests(unittest.TestCase):
    def test_distinct_providers_nonspot_exclusion_and_links(self):
        by_asset = {
            'A': [{'operator_id': 'x', 'modes': ['dealer']},
                  {'operator_id': 'x', 'modes': ['order_book']},
                  {'operator_id': 'y', 'modes': ['custody']}],
            'B': [{'operator_id': name, 'modes': ['dealer']} for name in ('x','y')],
            'C': [{'operator_id': str(i), 'modes': ['order_book']} for i in range(5)],
            'D': [{'operator_id': 'x', 'modes': ['custody']}],
        }
        for lang in ('ja','en'):
            result = listing_access_distribution(by_asset, ['a','b','c','d','a'], lang)
            self.assertEqual(result.count('<td>1</td><td>25.0%</td>'), 4)
            self.assertEqual(result.count('/#spot-access'), 1)
            self.assertIn(('/' if lang == 'ja' else '/en/') + 'assets/a/#spot-access', result)
        self.assertEqual(listing_access_distribution({}, [], 'ja'), '')


if __name__ == '__main__':
    unittest.main()
