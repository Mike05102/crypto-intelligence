import unittest
from ci.search_pages import listing_access_distribution, listing_mode_group, listing_mode_distribution, multi_asset_evidence, multi_asset_matches, multi_asset_compare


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

    def test_multi_asset_comparison_uses_same_operator_and_mode(self):
        operators = [{'id': 'x', 'name': 'X & Co'}, {'id': 'y', 'name': 'Y'}, {'id': 'z', 'name': 'Z'}]
        def notice(operator, symbol, mode, account=True):
            return {'operator_id': operator, 'symbol': symbol, 'modes': [mode],
                    'source_url': f'https://example.com/{operator}/{symbol}/{mode}',
                    'retail_account_source_url': f'https://example.com/{operator}/account' if account else ''}
        rows = [notice('x','BTC','order_book'), notice('x','ETH','order_book'), notice('x','XRP','dealer'),
                notice('y','BTC','order_book'), notice('y','ETH','order_book'),
                notice('y','XRP','order_book',False), notice('z','XRP','order_book'),
                notice('z','BTC','order_book'), notice('z','ETH','order_book'),
                notice('z','DOGE','custody'), notice('other','BTC','order_book')]
        slugs = ['btc','eth','xrp','doge']
        evidence = multi_asset_evidence(rows, operators, slugs)
        self.assertEqual([row['name'] for row in multi_asset_matches(evidence,['BTC','ETH','XRP'],'book')],['Z'])
        self.assertEqual([row['name'] for row in multi_asset_matches(evidence,['BTC','ETH','XRP'],'all')],['X & Co','Z'])
        self.assertEqual([row['name'] for row in multi_asset_matches(evidence,['BTC','ETH'],'book')],['X & Co','Y','Z'])
        self.assertEqual(multi_asset_matches(evidence,['BTC','DOGE'],'all'),[])
        self.assertEqual(multi_asset_matches(evidence,['BTC','BTC'],'book'),[])
        for language in ('ja','en'):
            html = multi_asset_compare(rows,operators,slugs,language)
            self.assertIn('id="listing-compare"',html)
            self.assertIn('https://example.com/z/XRP/order_book',html)
            static = html.split('id="listing-compare-results"')[1]
            self.assertIn('<strong>Z</strong>',static)
            self.assertNotIn('<strong>X &amp; Co</strong>',static)
            self.assertNotIn('https://example.com/y/XRP',html)
            self.assertEqual(html.count(' selected>'),3)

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
