import unittest
from datetime import datetime,timezone
from ci.turnover import append,DAY
from ci.sources import SPECTRUM_LIVE
from ci.turnover_followthrough import summarize,render

def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()

class Followthrough(unittest.TestCase):
    def test_only_prospective_median_and_same_future_slot(self):
        start=1796947200+3600
        q=lambda t,price,volume,baseline:dict(source_url=SPECTRUM_LIVE,time=iso(t),
                retrieved_at=iso(t+5),amount_usd=price,volume_usd_24h=volume,venues=3,
                volume_median_days=30,volume_median_usd_30d=baseline)
        old=append([],{'AAA':q(start-DAY,10,30,10)},iso(start-DAY+5))
        rows=append(old,{'AAA':q(start,10,30,10),'BBB':q(start,10,10,10)},iso(start+5),ranking_symbols={'AAA','BBB'})
        self.assertEqual(rows[-1]['provider_median30'],{'AAA':10,'BBB':10})
        self.assertNotIn('provider_median30',rows[0])
        before=summarize(rows,iso(start+5))
        self.assertEqual((before['registered'],before['pending'],before['high']['n']),(2,2,0))
        self.assertEqual(append(rows,{'AAA':q(start+10,10,30,1)},iso(start+15),ranking_symbols={'AAA'}),rows)
        rows=append(rows,{'AAA':q(start+DAY,11,20,100),'BBB':q(start+DAY,9,8,100)},iso(start+DAY+5))
        after=summarize(rows,iso(start+DAY+5))
        self.assertEqual(after['high']['n'],1);self.assertEqual(after['high']['up'],1)
        self.assertEqual(after['other']['n'],1);self.assertEqual(after['other']['up'],0)
        self.assertAlmostEqual(after['high']['median'],.1)
        self.assertAlmostEqual(after['other']['median'],-.1)
        self.assertNotIn('<table',render({'turnover_archive':{'followthrough':after}},'ja'))
        late=[dict(rows[-1],observed=start+DAY+3600,retrieved=start+DAY+3605)]
        summary=summarize(rows[:-1]+late,iso(start+2*DAY))
        self.assertEqual(summary['missing'],2);self.assertEqual(summary['high']['n'],0)

    def test_seven_distinct_days_not_large_correlated_single_day(self):
        start=1796947200+3600;rows=[]
        for i in range(8):
            t=start+i*DAY
            rows.append(dict(observed=t,retrieved=t+5,values={'A':[10+i,30,3],'B':[10+i,10,3]},
                provider_median30={'A':10,'B':10}))
        report=summarize(rows,iso(start+7*DAY+5))
        self.assertEqual(report['high']['days'],7);self.assertEqual(report['other']['days'],7)
        self.assertIn('<table',render({'turnover_archive':{'followthrough':report}},'en'))
