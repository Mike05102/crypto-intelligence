import unittest
import json,os,subprocess,sys
from ci.listing_breadth import operator_sets, pair_coverage, coverage_examples, render
from ci.search_pages import listing_access_distribution, listing_mode_group, listing_mode_distribution, multi_asset_evidence, multi_asset_matches, multi_asset_compare, multi_asset_coverage_plan, coverage_plan_html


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

    def test_serialized_selected_evidence_stable_with_multiple_modes(self):
        operators=[dict(id='a',name='A'),dict(id='b',name='A')]
        rows=[dict(operator_id='a',symbol='BTC',modes=['dealer','order_book','brokered_dealer'],
                   source_url='https://example.com/btc',retail_account_source_url='https://example.com/terms'),
              dict(operator_id='b',symbol='ETH',modes=['order_book'],source_url='https://example.com/eth',
                   retail_account_source_url='https://example.com/terms')]
        ev=multi_asset_evidence(rows,operators,['btc','eth'])
        self.assertEqual([r['id'] for r in ev],['a','b'])
        self.assertEqual(list(ev[0]['assets']['BTC']),['brokered_dealer','dealer','order_book'])
        self.assertEqual(multi_asset_compare(rows,operators,['btc','eth'],'en'),
                         multi_asset_compare([dict(rows[0],modes=list(reversed(rows[0]['modes']))),rows[1]],operators,['btc','eth'],'en'))
        script='import json,sys;from ci.search_pages import multi_asset_compare;r,o=json.load(sys.stdin);print(multi_asset_compare(r,o,["btc","eth"],"en"))'
        outputs=[subprocess.run([sys.executable,'-c',script],input=json.dumps((rows,operators)),text=True,
                                capture_output=True,check=True,env=dict(os.environ,PYTHONHASHSEED=seed)).stdout
                 for seed in ('1','27','123')]
        self.assertTrue(all(output==outputs[0] for output in outputs))
        self.assertIn('data-selection-coverage',outputs[0])
    def test_selected_coverage_only_pairs_when_no_single_and_source_mode(self):
        evidence=[dict(id='a',name='A',assets={'BTC':{'order_book':['https://a.example']},'XRP':{'dealer':['https://a.example/dealer']}}),
                  dict(id='b',name='B',assets={'XRP':{'order_book':['https://b.example']},'ETH':{'order_book':['https://b.example/eth']}}),
                  dict(id='c',name='C',assets={'ETH':{'dealer':['https://c.example']}})]
        p=multi_asset_coverage_plan(evidence,['BTC','XRP','ETH'],'book')
        self.assertEqual(p['counts'],{'BTC':1,'XRP':1,'ETH':1})
        self.assertEqual((p['complete'],p['pair_count']), (0,1))
        self.assertEqual([r['id'] for r in p['examples'][0]],['a','b'])
        for lang in ('ja','en'):
            x=coverage_plan_html(p,lang)
            self.assertIn('data-complete="0" data-pairs="1"',x)
            self.assertNotIn('https://a.example/dealer',x)
            self.assertIn('https://b.example/eth',x)
        self.assertEqual(multi_asset_coverage_plan(evidence,['BTC','DOGE'],'all')['missing'],['DOGE'])
        self.assertIsNone(multi_asset_coverage_plan(evidence,['BTC','BTC'],'book'))
        self.assertEqual(multi_asset_coverage_plan(evidence,['BTC','XRP'],'all')['complete'],1)
    def test_two_operator_coverage_deduplicates_and_keeps_mode_evidence(self):
        operators=[{'id':'x','name':'X'},{'id':'y','name':'Y'},{'id':'z','name':'Z'}]
        def notice(oid,symbol,mode,account=True):
            return dict(operator_id=oid,symbol=symbol,modes=[mode],source_url='https://example.com/'+oid+'/'+symbol+'/'+mode,
                        retail_account_source_url='https://example.com/'+oid+'/account' if account else '')
        rows=[notice('x','BTC','order_book'),notice('x','BTC','order_book'),notice('x','ETH','order_book'),notice('x','XRP','dealer'),
              notice('y','BTC','order_book'),notice('y','SOL','order_book'),notice('y','ETH','dealer'),notice('z','LTC','order_book'),
              notice('z','XRP','custody'),notice('z','DOGE','order_book',False)]
        evidence=multi_asset_evidence(rows,operators,[s.lower() for s in ('BTC','ETH','XRP','SOL','LTC','DOGE')])
        book=pair_coverage(evidence,'x','y','book');all_=pair_coverage(evidence,'x','y','all')
        self.assertEqual((book['first_count'],book['second_count'],book['shared'],book['combined'],book['extra'],book['eligible']),(2,2,1,3,1,4))
        self.assertEqual(book['additional'],['SOL']);self.assertEqual(book['common'],['BTC'])
        self.assertEqual((all_['first_count'],all_['second_count'],all_['shared'],all_['combined'],all_['extra'],all_['eligible']),(3,3,2,4,1,5))
        self.assertEqual(all_['additional'],['SOL']);self.assertEqual(all_['common'],['BTC','ETH'])
        self.assertIsNone(pair_coverage(evidence,'x','x','all'));self.assertIsNone(pair_coverage(evidence,'x','unknown','book'))
        self.assertIsNone(pair_coverage(evidence,'x','y','custody'))
        examples=coverage_examples(evidence);self.assertEqual(examples['book']['combined'],3);self.assertEqual(examples['book']['pair_ties'],3)
        self.assertEqual(examples['all']['combined'],4);self.assertNotIn('DOGE',operator_sets(evidence,'book')['z']['assets'])
        for lang in ('ja','en'):
            html=render(evidence,lang,'2026-12-27');self.assertIn('id="listing-breadth"',html);self.assertIn('2026-12-27',html)
            self.assertIn('data-coverage-mode="book" data-coverage-universe="4" data-single="2" data-pair="3" data-ties="3"',html)
            self.assertIn('data-breadth-extra="1"',html);self.assertIn('data-breadth-symbol="SOL"',html)
            self.assertIn('/assets/sol/#spot-access',html);self.assertNotIn('data-breadth-symbol="DOGE"',html)
        self.assertEqual(render(evidence[:1],'ja'),'')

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
