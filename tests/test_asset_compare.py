import unittest
from ci.asset_compare import CARDS, actual_network, comparison, operator_counts
from ci.sources import SOURCES


class AssetComparisonTests(unittest.TestCase):
    def fixture(self):
        addr=next(url for url, row in SOURCES.items() if row.get('title')=='eth.ActiveAddresses')
        tx=next(url for url, row in SOURCES.items() if row.get('title')=='eth.TransactionCount')
        obs=dict(scope='native_transactions',source_urls=[addr,tx],retrieved_at='2026-12-26T10:00:00+00:00',
                 latest=dict(time='2026-12-25T00:00:00+00:00',active_addresses=23.0,transactions=42.0))
        registry=dict(operators=[{'id':'a'},{'id':'b'}],venue_notices=[
            dict(symbol='ETH',operator_id=operator,retail_account_source_url='https://example.com/',
                 state=state,modes=modes) for operator,state,modes in [
                     ('a','spot_modes_listed',['dealer']),('a','spot_modes_listed',['order_book']),
                     ('b','suspended',['dealer']),('unknown','spot_modes_listed',['dealer'])]])
        records={symbol:dict(source='https://example.com/') for symbol in CARDS}
        return dict(built_at='2026-12-26T11:00:00+00:00',network_activities={'ETH':obs}),registry,records

    def test_operator_count_deduplicates_and_excludes_other_states(self):
        _,registry,_=self.fixture()
        self.assertEqual(operator_counts(registry)['ETH'],1)
        self.assertEqual(operator_counts(registry)['BTC'],0)

    def test_missing_scope_unknown_source_future_times_rejected(self):
        market,_,_=self.fixture()
        self.assertIn('data-addresses="23"',actual_network(market,'ETH','en'))
        self.assertNotIn('data-addresses=',actual_network(market,'BTC','en'))
        obs=market['network_activities']['ETH']
        obs['scope']='ethereum_token_transfers'
        self.assertNotIn('data-addresses=',actual_network(market,'ETH','ja'))
        obs['scope']='native_transactions'
        obs['retrieved_at']='2026-12-27T11:00:00+00:00'
        self.assertNotIn('data-addresses=',actual_network(market,'ETH','ja'))
        obs['retrieved_at']='2026-12-26T10:00:00+00:00'
        obs['source_urls']=['https://example.invalid/']
        self.assertNotIn('data-addresses=',actual_network(market,'ETH','ja'))

    def test_bilingual_comparison_uses_sources_and_known_counts(self):
        market,registry,records=self.fixture()
        for lang in ('ja','en'):
            result=comparison(market,registry,records,lang)
            self.assertEqual(result.count('data-compare-asset='),6)
            self.assertEqual(result.count('data-quick-asset='),6)
            self.assertLess(result.index('id="core-quick-table"'),result.index('data-compare-asset='))
            for symbol in CARDS:
                self.assertIn(f'href="#compare-{symbol.lower()}"',result)
                self.assertIn(f'id="compare-{symbol.lower()}"',result)
            self.assertEqual(result.count('data-addresses='),1)
            self.assertIn('href="#all-assets"',result)
            self.assertIn('https://ethereum.org/what-is-ether/supply/',result)
            self.assertIn(('/' if lang=='ja' else '/en/')+'assets/eth/#spot-access',result)
            self.assertEqual(result.count('src="/art/'),6)
        self.assertEqual(comparison(None,registry,records,'ja'),'')

    def test_staking_exit_compare_separates_wallet_and_exchange(self):
        from ci.asset_compare import staking_release_comparison, STAKE_SOURCES
        self.assertEqual(staking_release_comparison(['ETH','SOL'],'ja'),'')
        for lang in ('ja','en'):
            result=staking_release_comparison(['ETH','SOL','ADA'],lang)
            self.assertEqual(result.count('<tr>'),4)
            for url in STAKE_SOURCES.values(): self.assertIn(url,result)
            for term in (('待ち行列','エポック','ロックしない','全量','出金制限') if lang=='ja' else ('queue','epoch','does not lock','not all','withdrawal restrictions')):
                self.assertIn(term,result)

    def test_staking_asset_links_are_exact_and_conditional(self):
        from ci.asset_compare import staking_release_link
        symbols=('ETH','SOL','ADA','BTC')
        for lang in ('ja','en'):
            prefix='/en' if lang=='en' else ''
            for symbol in ('ETH','SOL','ADA'):
                html=staking_release_link(symbols,symbol,lang)
                self.assertIn('id="staking-release-link"',html)
                self.assertEqual(html.count('href="'+prefix+'/assets/#staking-release-comparison"'),1)
            self.assertEqual(staking_release_link(symbols,'BTC',lang),'')
            self.assertEqual(staking_release_link(('ETH','SOL'),'ETH',lang),'')
