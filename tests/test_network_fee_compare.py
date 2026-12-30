import copy,unittest
from decimal import Decimal
from ci.network_fee_compare import matched_rows,render,asset_summary
from ci.sources import ECB_FX,SPECTRUM_LIVE

class NetworkFeeComparison(unittest.TestCase):
    def setUp(self):
        day='2026-12-30T00:00:00+00:00';got='2026-12-30T12:05:00+00:00';obs='2026-12-30T12:04:00+00:00';built='2026-12-30T12:06:00+00:00'
        self.m={'built_at':built,'network_activities':{},'indicative_usd':{},'indicative_jpy':{}}
        for s,fee,tx,usd in [('ETH',15,1000,100),('BCH',.60,500,20),('DOGE',200,1000,.1),('LTC',1,500,10)]:
            src='https://cryptokeyhole.com/api/v1/series?metric='+s.lower()+'.'
            self.m['network_activities'][s]={'scope':'native_transactions','daily_fees':{'amount':fee,'currency':s,'end':day,'retrieved_at':got,'source_url':src+'FeesTotal&interval=24h&limit=20000'},'latest':{'time':day,'transactions':tx},'source_urls':[src+'TransactionCount&interval=24h&limit=20000'],'retrieved_at':got}
            self.m['indicative_usd'][s]={'amount_usd':usd,'time':obs,'retrieved_at':got,'source_url':SPECTRUM_LIVE}
            self.m['indicative_jpy'][s]={'amount_jpy':usd*150,'usd_per_eur':'1','jpy_per_eur':'150','fx_day':'2026-12-29','rate_retrieved_at':got,'source_url':ECB_FX}
    def test_real_maths_for_four_native_chains(self):
        rows=matched_rows(self.m)
        self.assertEqual([r['symbol'] for r in rows],['ETH','BCH','DOGE','LTC'])
        self.assertEqual(rows[0]['mean'],Decimal('.015'))
        self.assertEqual(rows[1]['yen'],Decimal('3.6'))
        self.assertEqual(rows[2]['yen'],Decimal('3'))
        for lang in ('ja','en'):
            h=render(self.m,lang)
            self.assertIn('data-network-fee-symbol="LTC"',h)
            self.assertIn('¥225.00',h)
            self.assertIn('2026-12-30',h)
            self.assertIn('CryptoKeyhole CC BY 4.0',h)
            self.assertIn('source-details',h)
    def test_incompatible_day_currency_source_and_missing_data_are_excluded(self):
        for key,value in [('currency','ETH'),('end','2026-12-29T00:00:00+00:00'),('amount',0),('source_url','https://bad.test/wrong')]:
            m=copy.deepcopy(self.m);m['network_activities']['BCH']['daily_fees'][key]=value
            self.assertNotIn('BCH',[r['symbol'] for r in matched_rows(m)])
        m=copy.deepcopy(self.m);m['network_activities']['BCH']['scope']='token_transfers'
        self.assertNotIn('BCH',[r['symbol'] for r in matched_rows(m)])
        m=copy.deepcopy(self.m);m['indicative_jpy']['BCH']['fx_day']='2026-12-28'
        self.assertTrue(all(r['yen'] is None for r in matched_rows(m)))
        self.assertEqual(matched_rows(None),[])

    def test_asset_discovery_exact_native_mean_and_no_false_fee(self):
        rows=matched_rows(self.m)
        for language,base in [('ja','/'),('en','/en/')]:
            target=base+'guides/japan-crypto-spot-check/#network-fee-observations'
            for row in rows:
                html=asset_summary(row,language)
                self.assertIn(target,html)
                self.assertIn('id="asset-network-fee-comparison"',html)
                if row['symbol']!='ETH':
                    self.assertIn(f'{row["mean"]:.8f} {row["symbol"]}',html)
                    self.assertIn('2026-12-30',html)
                    self.assertIn('CryptoKeyhole CC BY 4.0',html)
                    self.assertIn('個別送付料金ではありません' if language=='ja' else 'not an individual transfer fee',html)
                else:
                    self.assertNotIn('0.015',html)
            self.assertEqual(asset_summary(None,language),'')
