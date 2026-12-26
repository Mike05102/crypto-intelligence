import unittest
from datetime import datetime,timezone
from ci.return_windows import compute,report,WINDOWS
from ci.sources import KEYHOLE_PRICE_SYMBOLS,SOURCES


class ReturnWindowsTests(unittest.TestCase):
    def fixture(self):
        now=datetime(2026,12,26,16,tzinfo=timezone.utc);end=int(now.timestamp())//86400*86400-2*86400
        syms=KEYHOLE_PRICE_SYMBOLS[:12];history={}
        for i,s in enumerate(syms):
            url=next(url for url,x in SOURCES.items() if x.get('title')==s.lower()+'.PriceUSD')
            # First 30 closes are 150, intermediate 23 are 100, prior
            # 7-day close is 80, final close 90: short gain, longer loss.
            values=[150.]*31+[100.]*22+[80.]*7+[90.]
            if i==11: values=[100.]*60+[101.]
            history[s]=dict(currency='USD',source_url=url,publisher='CryptoKeyhole',license='CC BY 4.0',attribution=SOURCES[url]['attribution'],retrieved_at=now.isoformat(),rows=[dict(end=end-(60-j)*86400,close=v) for j,v in enumerate(values)])
        market=dict(built_at=now.isoformat(),history=history,registry=dict(operators=[],venue_notices=[dict(symbol=s,retail_account_source_url='https://example.com/',state='spot_modes_listed',modes=['dealer']) for s in syms]))
        return market,syms

    def test_window_alignment_and_sign_groups(self):
        market,syms=self.fixture();r=compute(market)
        self.assertEqual(WINDOWS,(7,30,60))
        self.assertEqual(len(r['rows']),12)
        self.assertEqual(len(r['short_up_long_down']),11)
        self.assertEqual(len(r['all_up']),1)
        self.assertAlmostEqual(r['medians'][0],.125)
        self.assertAlmostEqual(r['medians'][1],-.4)
        self.assertAlmostEqual(r['medians'][2],-.4)
        for language in ('ja','en'):
            html=report(market,language)
            self.assertIn('data-return-window-count="12"',html)
            self.assertIn('data-short-up-long-down="11"',html)
            self.assertEqual(html.count('data-return-window-symbol='),12)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)

    def test_missing_duplicate_and_saved_data_excluded(self):
        m,s=self.fixture()
        m['history'][s[0]]['rows'].pop(10)
        m['history'][s[1]]['rows'].append(m['history'][s[1]]['rows'][-1])
        m['history'][s[2]]['display_only']=True
        self.assertIsNone(compute(m))
        self.assertEqual(report(m,'ja'),'')
