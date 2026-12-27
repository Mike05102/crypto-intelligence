import unittest
from datetime import datetime, timezone
from ci.drawdown_report import DAY, path_metrics, select_window, drawdown_report, path_episode, episode_fields
from ci.sources import KEYHOLE_PRICE_SYMBOLS, SOURCES


class DrawdownReportTests(unittest.TestCase):
    now=datetime(2026,12,26,13,tzinfo=timezone.utc)
    end=int(now.timestamp())//DAY*DAY-2*DAY

    def record(self,symbol,prices=None):
        url=next(url for url,row in SOURCES.items() if row.get('title')==symbol.lower()+'.PriceUSD')
        values=prices or ([100]*29+[80,80])
        return dict(currency='USD',source_url=url,publisher='CryptoKeyhole',license='CC BY 4.0',
                    attribution=SOURCES[url]['attribution'],retrieved_at=self.now.isoformat(),
                    rows=[dict(end=self.end-(30-i)*DAY,close=p) for i,p in enumerate(values)])

    def test_drawdown_requires_peak_before_trough_and_recovery_uses_final_close(self):
        x=path_metrics([100]*28+[80,90,80])
        self.assertAlmostEqual(x['max_drawdown'],.2)
        self.assertAlmostEqual(x['recovery'],.25)
        self.assertAlmostEqual(x['change'],-.2)
        x=path_metrics([80]*29+[90,100])
        self.assertEqual(x['max_drawdown'],0)
        self.assertEqual(x['recovery'],0)
        x=path_metrics([100]*28+[70,80,100])
        self.assertAlmostEqual(x['max_drawdown'],.3)
        self.assertEqual(x['recovery'],0)
        self.assertIsNone(path_metrics([100]*30+[0]))

    def test_dated_episode_preserves_order_and_distinct_final_recovery(self):
        start=self.end-30*DAY
        x=path_episode([100]*28+[60,80,110],start)
        self.assertEqual(x['peak'],(start,100))
        self.assertEqual(x['trough'],(start+28*DAY,60))
        self.assertEqual(x['high'],(self.end,110))
        self.assertEqual(x['last'],(self.end,110))
        self.assertAlmostEqual(x['max_drawdown'],.4)
        self.assertEqual(x['recovery'],0.)
        y=path_episode([80]*30+[100],start)
        self.assertIsNone(y['peak']);self.assertIsNone(y['trough'])
        self.assertIn('None',episode_fields(y,'en')['peak'])
    def test_fixed_window_excludes_missing_fallback_and_wrong_source(self):
        syms=list(KEYHOLE_PRICE_SYMBOLS[:15])
        data={s:self.record(s) for s in syms}
        data[syms[10]]['rows'].pop(5)
        data[syms[11]]['rows'][-1]['end']-=DAY
        data[syms[12]]['display_only']=True
        data[syms[13]]['source_url']='https://example.invalid/'
        data[syms[14]]['retrieved_at']='2026-12-27T00:00:00+00:00'
        notices=[dict(symbol=s,retail_account_source_url='https://example.com/', state='spot_modes_listed',modes=['dealer'])
                 for s in syms+syms[:1]]
        market=dict(built_at=self.now.isoformat(),history=data,registry=dict(venue_notices=notices,operators=[]))
        report=select_window(market)
        self.assertEqual(report['end'],self.end)
        self.assertEqual(report['start'],self.end-30*DAY)
        self.assertEqual(report['eligible'],15)
        self.assertEqual(len(report['rows']),10)
        self.assertEqual({x['symbol'] for x in report['rows']},set(syms[:10]))
        for lang in ('ja','en'):
            output=drawdown_report(market,lang)
            self.assertIn('data-eligible="15" data-measured="10"',output)
            self.assertEqual(output.count('data-drawdown-symbol='),10)
            self.assertIn('+25.00%',output)
            self.assertIn('id="drawdown-case-asset"',output)
            self.assertEqual(output.count('data-case-field='),6)
            self.assertEqual(output.count('<option value='),10)
            self.assertIn('/drawdown-case.mjs',output)
            self.assertIn('CryptoKeyhole · CC BY 4.0',output)
        market['history']={}
        self.assertEqual(drawdown_report(market,'ja'),'')
