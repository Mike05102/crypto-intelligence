import unittest
from ci.search_pages import listing_access_distribution, listing_mode_group, listing_mode_distribution


class ListingAccessDistributionTests(unittest.TestCase):
    def test_spot_mode_groups_are_exclusive_and_include_brokered_dealer(self):
        cases = (
            ({'order_book': 2, 'dealer': 1, 'brokered_dealer': 0}, 'both'),
            ({'order_book': 1, 'brokered_dealer': 2}, 'both'),
            ({'order_book': 1, 'dealer': 0}, 'book_only'),
            ({'brokered_dealer': 1}, 'dealer_only'),
            ({'dealer': 3, 'brokered_dealer': 1}, 'dealer_only'),
            ({'order_book': 0, 'dealer': 0, 'custody': 1}, 'unconfirmed'),
            ({}, 'unconfirmed'),
        )
        groups = [listing_mode_group(counts) for counts, expected in cases]
        self.assertEqual(groups, [expected for counts, expected in cases])
        for language in ('ja', 'en'):
            html = listing_mode_distribution(groups, language)
            for key, count in (('both', 2), ('book_only', 1), ('dealer_only', 2), ('unconfirmed', 2)):
                self.assertEqual(html.count(f'data-mode-count-group="{key}" data-mode-count="{count}"'), 1)
            self.assertIn('28.6%', html)
        self.assertEqual(listing_mode_distribution([], 'ja'), '')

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
