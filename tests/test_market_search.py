import unittest
from ci.market_search import asset_search_names

class MarketSearchTest(unittest.TestCase):
    def test_original_aliases_and_shared_names_not_merged(self):
        registry=dict(operators=[dict(assets={'BTC':'ビットコイン','XRP':'リップル','BCC':'ビットコインキャッシュ'}),
            dict(assets={'XRP':'エックスアールピー','BCH':'ビットコインキャッシュ'})],
            supplemental_assets={'SHX':{'name':'ストロングホールド'}})
        guides={'BCC':{'name':'Bitcoin Cash (BCC venue code)'},'BCH':{'name':'Bitcoin Cash'},'SHX':{'name':'Stronghold SHx'},
                'UNLISTED':{'name':'Must not be added'}}
        result=asset_search_names(registry,guides)
        self.assertEqual(result['BTC'],['Bitcoin','ビットコイン'])
        self.assertEqual(set(result['XRP']),{'XRP','リップル','エックスアールピー'})
        self.assertIn('ビットコインキャッシュ',result['BCC'])
        self.assertIn('ビットコインキャッシュ',result['BCH'])
        self.assertIn('Stronghold SHx',result['SHX'])
        self.assertNotIn('UNLISTED',result)
