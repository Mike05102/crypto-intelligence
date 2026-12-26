import unittest
from datetime import datetime,timedelta,timezone
from ci.activity_price import sample,report
from ci.spectrum import IDENTITIES,price_context
from ci.sources import SPECTRUM_LIVE


class ActivityPriceTests(unittest.TestCase):
    def setUp(self):
        self.at=datetime(2026,12,26,17,6,tzinfo=timezone.utc)
        self.now=self.at+timedelta(minutes=1)
        self.previous=self.at-timedelta(hours=23,minutes=59)
        self.syms=list(IDENTITIES)[:14]

    def row(self,symbol,change,ratio):
        return dict(source_url=SPECTRUM_LIVE,time=self.at.isoformat(),retrieved_at=self.now.isoformat(),venues=3,
                    amount_usd=100*(1+change),volume_usd_24h=1000*ratio,volume_median_usd_30d=1000,volume_median_days=30,
                    price_context=dict(prior_usd=100,prior_at=self.previous.isoformat(),reported_change_pct=100*change,change=change,slug=IDENTITIES[symbol]))

    def test_same_edition_identity_and_down_up_counts(self):
        rows={s:self.row(s,.02 if i<6 else -.01,2 if i%2 else .5) for i,s in enumerate(self.syms)}
        market=dict(built_at=self.now.isoformat(),registry=dict(operators=[],venue_notices=[dict(symbol=s,retail_account_source_url='https://example.com/',state='spot_modes_listed',modes=['dealer']) for s in self.syms]),rolling_turnover=rows)
        rows[self.syms[12]]['price_context']['slug']='wrong'
        rows[self.syms[13]]['time']=(self.at-timedelta(minutes=1)).isoformat()
        v=sample(market)
        self.assertEqual(v['counts'],dict(up=6,down=6,flat=0))
        self.assertEqual(v['high'],dict(up=3,down=3,flat=0))
        self.assertEqual(v['eligible'],14)
        for lang in ('ja','en'):
            html=report(market,lang)
            self.assertIn('data-activity-count="12"',html)
            self.assertIn('CoinSpectrum · CC BY 4.0',html)
            self.assertEqual(html.count('data-activity-symbol='),12)
        rows[self.syms[0]]['price_context']['reported_change_pct']=50
        rows[self.syms[1]]['volume_median_days']=29
        rows[self.syms[2]]['venues']=2
        self.assertIsNone(sample(market))

    def test_prior_provider_observation_reconciles_price_and_slug(self):
        quote=dict(time=self.at.isoformat(),amount_usd=102)
        row=dict(slug='bitcoin',price_24h_ago_at=self.previous.isoformat(),price_usd_24h_ago=100,change_pct_24h=2)
        self.assertAlmostEqual(price_context(row,quote,'bitcoin')['change'],.02)
        self.assertIsNone(price_context(row,quote,'wrapped-bitcoin'))
        row['price_24h_ago_at']=(self.at-timedelta(hours=22)).isoformat()
        self.assertIsNone(price_context(row,quote,'bitcoin'))
        row['price_24h_ago_at']=self.previous.isoformat();row['change_pct_24h']=2.02
        self.assertIsNone(price_context(row,quote,'bitcoin'))
