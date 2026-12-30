from unittest import TestCase
from ci.explainer_guides import turnover_rank, turnover_rank_rows
from ci.sources import SPECTRUM_LIVE
from ci.turnover_position import ranked_asset_link

class TurnoverRanking(TestCase):
    def setUp(self):
        self.market={'built_at':'2026-12-30T17:30:00+00:00','registry':{'venue_notices':[
            {'symbol':s,'state':'spot_modes_listed','modes':['dealer'],'retail_account_source_url':'https://example.com'} for s in ('AAA','BBB','CCC','DDD','EEE','FFF') ]},'rolling_turnover':{}}
        self.slugs={'aaa','bbb','ccc','ddd','eee','fff','zzz'}
        for sym,ratio,change in [('AAA',4,-.1),('BBB',3,.2),('CCC',2,0),('DDD',1,.1),('EEE',.8,-.01),('FFF',1,.01),('ZZZ',100,.2)]:
            self.market['rolling_turnover'][sym]={'time':'2026-12-30T17:20:00+00:00','retrieved_at':'2026-12-30T17:21:00+00:00','source_url':SPECTRUM_LIVE,'volume_usd_24h':1000000*ratio,'volume_median_usd_30d':1000000,'volume_median_days':30,'amount_usd':10*(1+change),'price_context':{'prior_usd':10,'prior_at':'2026-12-29T17:20:00+00:00','change':change}}
    def test_rank_is_not_absolute_volume_or_price_direction(self):
        when,rows=turnover_rank_rows(self.market,self.slugs)
        self.assertEqual([r[0] for r in rows],['AAA','BBB','CCC','DDD','FFF','EEE'])
        self.assertEqual(len(rows),6)
        for lang in ('ja','en'):
            html=turnover_rank(self.market,lang,self.slugs)
            self.assertIn('data-turnover-count="6"',html)
            self.assertEqual(html.count('data-turnover-symbol='),5)
            self.assertIn('4.00×',html);self.assertIn('-10.00%',html);self.assertIn('+20.00%',html)
            self.assertNotIn('data-turnover-symbol="ZZZ"',html);self.assertNotIn('data-turnover-symbol="EEE"',html)
            self.assertEqual(html.count('data-turnover-all-symbol='),1)
            self.assertIn('data-turnover-all-symbol="EEE"',html)
            self.assertIn('id="turnover-remaining"',html)
            self.assertIn('data-rank="6" data-count="6"',ranked_asset_link((when,rows),'EEE',lang))
            self.assertIn('data-rank="4" data-count="6"',ranked_asset_link((when,rows),'DDD',lang))
            self.assertEqual(ranked_asset_link((when,rows),'ZZZ',lang),'')
            self.assertIn('guides/crypto-volume-spike/#turnover-ratio-ranking',ranked_asset_link((when,rows),'AAA',lang))
    def test_never_mix_times_or_use_stale_and_missing(self):
        rows=self.market['rolling_turnover']
        rows['AAA']['time']='2026-12-30T15:20:00+00:00'
        rows['BBB']['volume_median_days']=29
        rows['CCC']['volume_median_usd_30d']=None
        rows['DDD']['source_url']='https://wrong.example'
        rows['EEE']['price_context']['prior_at']='2026-12-25T17:20:00+00:00'
        rows['FFF']['time']='2026-12-30T17:15:00+00:00'
        _,ranked=turnover_rank_rows(self.market,self.slugs)
        self.assertEqual([(x[0],x[3]) for x in ranked],[('EEE',None)])
        self.assertIn('—',turnover_rank(self.market,'ja',self.slugs))
        self.assertNotIn('turnover-remaining',turnover_rank(self.market,'ja',self.slugs))
        self.market['built_at']='2026-12-31T17:30:00+00:00'
        self.assertEqual(turnover_rank(self.market,'ja',self.slugs),'')
