import unittest
import copy,json
from pathlib import Path
from datetime import datetime,timezone
from ci.return_windows import compute,report,WINDOWS,independent_btc_comparison,asset_selection
from ci.market_periods import period_payload, period_summary
from ci.close_extremes import classify, compute as extremes, render as extreme_render
from ci.btc_coinlore_daily import record
from ci.sources import KEYHOLE_PRICE_SYMBOLS,SOURCES
from ci.search_pages import research_navigation,price_report_description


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

    def test_closing_extreme_groups_strict_prior_and_same_cohort(self):
        self.assertEqual(classify([100]*7+[101],7)[0],'high')
        self.assertEqual(classify([100]*7+[99],7)[0],'low')
        self.assertEqual(classify([100]*8,7),('tie',0.))
        self.assertEqual(classify([100,80]+[90]*6,7),('inside',0.))
        self.assertIsNone(classify([100]*7+[float('nan')],7))
        m,syms=self.fixture();d=extremes(m)
        self.assertEqual(d['count'],12)
        self.assertEqual(d['eligible'],12)
        self.assertEqual(len(d['windows'][7]['high']),12)
        self.assertEqual(len(d['windows'][30]['high']),1)
        self.assertEqual(len(d['windows'][30]['inside']),11)
        for lang in ('ja','en'):
            home=extreme_render(m,lang,compact=True); report=extreme_render(m,lang)
            self.assertIn('data-extreme-count="12" data-extreme-eligible="12"',home)
            self.assertIn('data-extreme-days="7" data-high="12" data-low="0"',home)
            self.assertIn('data-extreme-days="30" data-high="1" data-low="0"',report)
            self.assertEqual(report.count('data-extreme-symbol='),13)
            self.assertIn('/price-move-research/#close-extremes',home)
        m['history'][syms[0]]['display_only']=True
        self.assertEqual(extremes(m)['count'],11)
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
            self.assertIn('id="return-asset-compare"',html)
            self.assertEqual(html.count('data-return-selected='),3)
            self.assertEqual(html.count('data-return-pick='),3)
            self.assertIn('/return-compare.mjs',html)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)

    def test_home_period_ranking_reuses_only_same_cohort(self):
        market,syms=self.fixture(); original=copy.deepcopy(market)
        data=compute(market); p=period_payload(market)
        self.assertEqual(p['eligible'],data['eligible'])
        self.assertEqual(len(p['rows']),len(data['rows']))
        self.assertEqual({r['symbol']:(r['days7'],r['days30']) for r in p['rows']},
                         {r['symbol']:tuple(r['returns'][:2]) for r in data['rows']})
        self.assertEqual(p['currency'],'USD')
        self.assertEqual(p['license'],'CC BY 4.0')
        for lang in ('ja','en'):
            html=period_summary(market,lang)
            self.assertIn('id="market-period-returns"',html)
            self.assertIn('12/12',html)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)
            self.assertIn('/price-move-research/#return-windows',html)
        self.assertEqual(market,original)
        self.assertIsNone(period_payload(dict(market,history={})))

    def test_selection_prefers_available_majors_and_never_fills_missing(self):
        rows=[dict(symbol=s,returns=[0.1,0,-.2]) for s in ('ETH','XRP','SOL','ADA')]
        page=asset_selection(rows,'en')
        for s in ('ETH','XRP','SOL'):
            self.assertIn(f'data-return-selected="{s}"',page)
        self.assertNotIn('data-return-selected="ADA"',page)
        self.assertNotIn('value="BTC"',page)
        self.assertEqual(asset_selection(rows[:2],'ja'),'')

    def test_btc_separate_reference_only_when_dates_match(self):
        m,s=self.fixture()
        # Observed receipt was retrieved after fixture noon. Match the later
        # build clock while retaining all exact 61 primary closing boundaries.
        m['built_at']='2026-12-26T23:59:00+00:00'
        cache=json.loads(Path(__file__).with_name('coinlore-btc-receipt-fixture.json').read_text())
        btc=record(cache,datetime.fromisoformat(m['built_at']))
        m['btc_coinlore_daily']=btc
        original=copy.deepcopy(m);data=compute(m)
        for lang in ('ja','en'):
            html=independent_btc_comparison(m,data,lang)
            self.assertIn('id="btc-altcoin-return-compare"',html)
            self.assertIn('Data provided by CoinLore',html)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)
            self.assertIn('data-non-btc-count="12"',html)
            self.assertIn('+6.86%',html)
            self.assertIn('-23.24%',html)
        self.assertEqual(m,original)
        self.assertEqual(independent_btc_comparison(m,dict(data,end=data['end']-86400),'ja'),'')
        m['btc_coinlore_daily']['rows'].pop(-10)
        self.assertEqual(independent_btc_comparison(m,data,'en'),'')

    def test_research_navigation_and_metadata_follow_evidence(self):
        m,s=self.fixture()
        for lang in ('ja','en'):
            desc=price_report_description(m,lang)
            self.assertLess(len(desc),160)
            self.assertIn('12',desc)
            links=[('#return-windows','returns'),('#drawdown-study','drawdown'),('#return-windows','returns')]
            nav=research_navigation(m,lang,links)
            self.assertIn('id="research-report-jumps"',nav)
            self.assertIn('12/12',nav)
            self.assertIn('+12.50%',nav)
            self.assertEqual(nav.count('href="#drawdown-study"'),1)
            self.assertNotIn('href="#shared-down-days"',nav)
            self.assertEqual(nav.count('href="#return-windows"'),2) # finding and jump
            self.assertNotIn('12',price_report_description(dict(m,history={}),lang))

    def test_missing_duplicate_and_saved_data_excluded(self):
        m,s=self.fixture()
        m['history'][s[0]]['rows'].pop(10)
        m['history'][s[1]]['rows'].append(m['history'][s[1]]['rows'][-1])
        m['history'][s[2]]['display_only']=True
        self.assertIsNone(compute(m))
        self.assertEqual(report(m,'ja'),'')
