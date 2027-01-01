from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from ci.home_simple import render_saved_table, render_saved_gainers
from ci.sources import MARKET_TICKERS

class SimpleHomeTests(unittest.TestCase):
    def setUp(self):
        t='2026-12-30T09:00:00+00:00'
        q=dict(value=150,amount_usd=1,cap_usd=1000000000,reported_circulating=1000000000,time=t,retrieved_at=t,source_url=MARKET_TICKERS,change_24h=.03)
        self.m={'built_at':t,'registry':{'venue_notices':[dict(symbol=s,state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.com') for s in ('BTC','XRP','ETH','SOL')]},'latest_tickers':{'BTC':dict(q,cap_usd=2000000000,reported_circulating=2000000000),'XRP':q,'ETH':dict(q,change_24h=.02),'SOL':dict(q,source_url='https://invalid.example')}}
    def test_one_combined_table(self):
        for lang in ('ja','en'):
            html=render_saved_table(self.m,lang,['btc','xrp','eth','sol'])
            self.assertEqual(html.count('<table '),1)
            self.assertEqual(html.count('data-saved-symbol='),3)
            self.assertIn('data-saved-symbol="BTC"',html)
            self.assertNotIn('data-saved-symbol="SOL"',html)
            self.assertLess(html.index('$2B'),html.index('¥150'))
            self.assertEqual(html.count('<th scope="col">'),4)
            self.assertIn('+3.00%',html)
            self.assertIn('Alternative.me',html)
    def test_cards_without_js_and_dated(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'art').mkdir()
            for slug in ('btc','eth','xrp'):(p/'art'/f'{slug}.webp').touch()
            html,note=render_saved_gainers(p,self.m,'ja',['btc','xrp','eth','sol'])
            self.assertEqual(html.count('<img '),3)
            self.assertEqual(html.count('data-asset='),3)
            self.assertNotIn('SOL',html)
            self.assertIn('保存観測',note)

    def test_saved_gainers_never_fabricates_winners_in_sparse_markets(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for count in (2,1,0):
                for i,symbol in enumerate(('BTC','XRP','ETH')):
                    self.m['latest_tickers'][symbol]=dict(self.m['latest_tickers'][symbol],change_24h=(3-i)/100 if i<count else 0)
                for lang in ('ja','en'):
                    html,note=render_saved_gainers(p,self.m,lang,['btc','xrp','eth','sol'])
                    self.assertEqual(html.count('data-asset='),count)
                    for i,symbol in enumerate(('BTC','XRP','ETH')):
                        self.assertEqual(f'data-asset="{symbol}"' in html,i<count)
                    self.assertNotIn('data-asset="SOL"',html)
                    self.assertEqual(bool(note),bool(count))
