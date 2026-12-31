import unittest
from decimal import Decimal
from ci.asset_visual_use import (compare_paths, render, XRP_PAYMENT, XRP_PATHS, gas_split,
                                  observed_eth_fee, ETH_FEE_SOURCE, ETH_TX_SOURCE, ETH_EIP, ENJ_COIN, ENJ_FUEL, ENJ_UPGRADE)

class VisualUseTests(unittest.TestCase):
    def test_hypothetical_routes_both_outcomes(self):
        self.assertEqual(compare_paths('100','17','2','8.6'), (Decimal(1700),Decimal(200),Decimal(1720)))
        self.assertEqual(compare_paths('100','17','2','8.4'), (Decimal(1700),Decimal(200),Decimal(1680)))
        for invalid in ('0','NaN','Infinity','-1'):
            with self.assertRaises(ValueError):
                compare_paths(invalid,'17','2','8.6')

    def test_public_readable_explicit_example_and_sources(self):
        for lang in ('ja','en'):
            html=render('XRP',lang)
            for content in ('id="xrp-bridge"', '/art/xrp.webp', '100 USD', '200 XRP', '1,700 MXN', '1,720 MXN', XRP_PAYMENT, XRP_PATHS):
                self.assertIn(content,html)
            self.assertIn('仮の交換率' if lang=='ja' else 'invented',html)
            self.assertNotIn('<script',html)
            self.assertIn('<details',html)
        self.assertEqual(render('BTC','ja'),'')

    def test_eth_gas_split_and_same_day_mean(self):
        self.assertEqual(gas_split('21000','20','2'),(Decimal('0.000462'),Decimal('0.000420'),Decimal('0.000042')))
        for args in [('0','20','2'),('21000','-1','2'),('1.5','20','2'),('NaN','20','2')]:
            with self.assertRaises(ValueError):gas_split(*args)
        day='2026-12-30T00:00:00+00:00'
        retrieved='2026-12-30T01:00:00+00:00'
        feed={'scope':'native_transactions','source_urls':[ETH_TX_SOURCE],'retrieved_at':retrieved,
              'latest':{'time':day,'transactions':1000},'daily_fees':{'amount':2,'currency':'ETH','end':day,
              'retrieved_at':retrieved,'source_url':ETH_FEE_SOURCE}}
        market={'built_at':retrieved,'network_activities':{'ETH':feed}}
        self.assertEqual(observed_eth_fee(market),('2026-12-30',Decimal(2),1000,Decimal('0.002')))
        for language in ('ja','en'):
            html=render('ETH',language,market)
            for value in ('id="eth-gas"','/art/eth.webp','0.000462','0.000420','0.000042','0.00200000',ETH_EIP):
                self.assertIn(value,html)
            self.assertNotIn('<script',html)
        feed['daily_fees']['end']='2026-12-29T00:00:00+00:00'
        self.assertIsNone(observed_eth_fee(market))
        self.assertNotIn('0.00200000',render('ETH','ja',market))

    def test_enjin_utility_and_explicit_price_limits(self):
        for language in ('ja','en'):
            page=render('ENJ',language)
            for value in ('enj-fuel-tanks','/art/enj.webp','100 NFT','5 ENJ','500 ENJ',ENJ_COIN,ENJ_FUEL,ENJ_UPGRADE,'2026-12-31'):
                self.assertIn(value,page)
            self.assertNotIn('enj-market-observation',page)
            self.assertNotIn('<script',page)
            self.assertIn('価格への影響とは別' if language=='ja' else 'any price impact',page)

    def test_enjin_market_snapshot_and_stale_rejection(self):
        from ci.sources import SPECTRUM_LIVE
        when='2026-12-31T04:38:00+00:00'
        m={'built_at':'2026-12-31T04:40:00+00:00','registry':{'venue_notices':[{'symbol':'ENJ','state':'spot_modes_listed','retail_account_source_url':'https://example.test/terms','modes':['order_book']}]},'rolling_turnover':{'ENJ':{'source_url':SPECTRUM_LIVE,'time':when,'retrieved_at':when,'volume_usd_24h':2000,'volume_median_usd_30d':100,'volume_median_days':30,'amount_usd':2,'price_context':{'prior_at':'2026-12-30T04:38:00+00:00','prior_usd':1,'change':1}}}}
        for l in ('ja','en'):
            h=render('ENJ',l,m)
            self.assertIn('20.00×',h)
            self.assertIn('+100.00%',h)
            self.assertIn('$2,000',h)
        m['built_at']='2026-12-31T06:00:00+00:00'
        self.assertNotIn('enj-market-observation',render('ENJ','ja',m))
