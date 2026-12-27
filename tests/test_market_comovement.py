import math
import unittest
from datetime import datetime,timezone
from ci.market_comovement import compute, relation, comovement_report
from ci.sources import KEYHOLE_PRICE_SYMBOLS,SOURCES


class ComovementTests(unittest.TestCase):
    def test_perfect_negative_positive_and_zero_denominator(self):
        x=[float(i) for i in range(-15,15)]
        self.assertAlmostEqual(relation(x,x)['corr'],1)
        self.assertAlmostEqual(relation(x,[-i for i in x])['corr'],-1)
        self.assertEqual(relation(x,x)['co_down'],15)
        self.assertIsNone(relation(x,[0.0]*30))

    def fixture(self):
        now=datetime(2026,12,26,16,tzinfo=timezone.utc)
        end=int(now.timestamp())//86400*86400-2*86400
        syms=KEYHOLE_PRICE_SYMBOLS[:12]
        histories={}
        for i,s in enumerate(syms):
            source=next(url for url,row in SOURCES.items() if row.get('title')==s.lower()+'.PriceUSD')
            price=[100.0]
            for day in range(60):
                change=.01 if day%2 else -.02
                price.append(price[-1]*math.exp(change if i<11 else -change))
            histories[s]=dict(currency='USD',source_url=source,publisher='CryptoKeyhole',license='CC BY 4.0',attribution=SOURCES[source]['attribution'],retrieved_at=now.isoformat(),rows=[dict(end=end-(60-j)*86400,close=v) for j,v in enumerate(price)])
        market=dict(built_at=now.isoformat(),history=histories,registry=dict(operators=[],venue_notices=[dict(symbol=s,retail_account_source_url='https://example.com/',state='spot_modes_listed',modes=['dealer']) for s in syms]))
        return market,syms

    def test_same_cohort_and_exclude_subject_and_fallback(self):
        m,s=self.fixture();report=compute(m)
        self.assertEqual(report['cohort'],12)
        self.assertEqual(len(report['rows']),12)
        days=report['breadth']
        self.assertEqual(len(days),30)
        self.assertEqual(sum(d['down']>=.8*12 for d in days),15)
        self.assertEqual(sum(d['up']>=.8*12 for d in days),15)
        self.assertTrue(all(d['up']+d['flat']+d['down']==12 for d in days))
        outlier=next(r for r in report['rows'] if r['symbol']==s[-1])
        self.assertAlmostEqual(outlier['corr'],-1)
        self.assertEqual(outlier['co_down'],0)
        for lang in ('ja','en'):
            html=comovement_report(m,lang)
            self.assertIn('id="market-comovement"',html)
            self.assertIn('data-comovement-count="12"',html)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)
            self.assertEqual(html.count('data-comovement-symbol='),12)
            self.assertIn('id="shared-down-days"',html)
            self.assertIn('data-broad-down="15"',html)
            self.assertIn('data-broad-up="15"',html)
            self.assertEqual(html.count('data-breadth-day='),30)
        m['history'][s[0]]['rows'].pop(0)
        m['history'][s[1]]['display_only']=True
        self.assertIsNone(compute(m))
