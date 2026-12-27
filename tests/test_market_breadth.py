import unittest
from datetime import datetime, timedelta, timezone
from ci.market_breadth import breadth, render_breadth
from ci.sources import MARKET_TICKERS


class MarketBreadthTests(unittest.TestCase):
    now=datetime(2026,12,26,12,tzinfo=timezone.utc)
    def row(self, change, minutes=3, source=MARKET_TICKERS):
        return dict(change_24h=change,source_url=source,
                    time=(self.now-timedelta(minutes=minutes)).isoformat(),
                    retrieved_at=(self.now-timedelta(minutes=1)).isoformat())

    def test_sample_bounds_and_exact_flat_rule(self):
        values={'BTC':.03,'A':.01,'B':-.01,'C':-.03,'D':.0001,'E':-.0001,'F':0,'G':-.02,'H':.02,'I':-.04}
        rows={symbol:self.row(change) for symbol,change in values.items()}
        rows.update(OLD=self.row(.5,65),SKEW=self.row(.5,14),FUTURE=self.row(.5,-1),
                    WRONG=self.row(.5,source='https://example.invalid/'),OUT=self.row(.5))
        eligible=set(rows)-{'OUT'}
        result=breadth(rows,eligible,self.now)
        for key,value in dict(eligible=14,count=10,up=3,down=4,flat=3,median=-.00005,btc=.03).items():
            self.assertEqual(result[key],value)
        self.assertAlmostEqual(result['btc_delta'],3.005)
        self.assertEqual(result['losers'],[('I',-.04),('C',-.03),('G',-.02)])
        self.assertEqual(result['winners'],[('BTC',.03),('H',.02),('A',.01)])
        none=breadth({s:self.row(.0001) for s in values},set(values),self.now)
        self.assertEqual(none['losers'],[])
        self.assertEqual(none['winners'],[])
        self.assertIsNone(breadth({'BTC':rows['BTC']},eligible,self.now))
        self.assertIsNone(breadth(rows,eligible,self.now+timedelta(hours=1)))
        without_btc={symbol:row for symbol,row in rows.items() if symbol!='BTC'}
        without_btc['J']=self.row(.01)
        no_btc=breadth(without_btc,eligible|{'J'},self.now)
        self.assertIsNone(no_btc['btc_delta'])

    def test_bilingual_static_markup_shows_denominator_time_and_source(self):
        rows={symbol:self.row(change) for symbol,change in
              zip(('BTC','A','B','C','D','E','F','G','H','I'),(.02,.03,.00,-.01,-.02,.03,-.01,.001,.01,-.04))}
        notices=[dict(symbol=s,retail_account_source_url='https://example.com/',state='spot_modes_listed',modes=['dealer'])
                 for s in list(rows)+['EXTRA','EXTRA']]
        market=dict(built_at=self.now.isoformat(),latest_tickers=rows,registry=dict(venue_notices=notices))
        for lang in ('ja','en'):
            rendered=render_breadth(market,lang)
            self.assertIn('data-eligible="11" data-measured="10"',rendered)
            self.assertIn('https://alternative.me/crypto/api/',rendered)
            self.assertIn('2026-12-26 20:57:00 JST',rendered)
            self.assertIn('data-breadth-group="flat" data-count="1"',rendered)
            self.assertIn('data-loser-count="3"',rendered)
            self.assertIn('data-winner-count="3"',rendered)
            self.assertEqual(rendered.count('data-breadth-winner='),3)
            self.assertIn('A +3.00%',rendered)
            self.assertEqual(rendered.count('data-breadth-loser='),3)
            self.assertIn(('' if lang=='ja' else '/en')+'/assets/i/',rendered)
            self.assertIn('I -4.00%',rendered)
        market['latest_tickers']={'BTC':rows['BTC']}
        self.assertNotIn('breadth-comparison',render_breadth(market,'ja'))


if __name__ == '__main__':
    unittest.main()
