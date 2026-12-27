import unittest
from ci.price_source_comparison import compare,render
from ci.sources import MARKET_TICKERS,SPECTRUM_LIVE

def fixture():
    a=dict(amount_usd=100,source_url=MARKET_TICKERS,time='2026-12-27T10:02:00+00:00',retrieved_at='2026-12-27T10:06:00+00:00')
    b=dict(amount_usd=101,source_url=SPECTRUM_LIVE,time='2026-12-27T10:05:00+00:00',retrieved_at='2026-12-27T10:06:01+00:00')
    return dict(built_at='2026-12-27T10:07:00+00:00',latest_tickers={'BTC':a},indicative_usd={'BTC':b})

class SourceComparisonTests(unittest.TestCase):
    def test_observed_gap_and_reference_difference(self):
        data=compare(fixture())
        self.assertEqual(len(data),1)
        self.assertAlmostEqual(data[0]['change'],.01)
        self.assertEqual(data[0]['gap'],180)
        for lang in ('ja','en'):
            html=render(fixture(),lang)
            self.assertIn('data-feed-count="1"',html)
            self.assertIn('+1.000%',html)
            self.assertIn('https://bitflyer.com/ja-jp/faq/4-9',html)
            self.assertEqual(html.count('<time datetime='),2)
    def test_ineligible_sources_clocks_and_prices(self):
        for field,value in [('source_url','https://coin-spectrum.com/api/v1/assets.json'),('amount_usd',float('nan')),('amount_usd',0),
                            ('time','2026-12-27T09:50:00+00:00'),('time','2026-12-27T10:08:00+00:00'),
                            ('retrieved_at','2026-12-27T10:04:00+00:00')]:
            m=fixture();m['indicative_usd']['BTC'][field]=value
            self.assertEqual(compare(m),[])
            self.assertEqual(render(m,'ja'),'')
        m=fixture();m['built_at']='2026-12-27T11:07:00+00:00'
        self.assertEqual(compare(m),[])
        self.assertEqual(compare({}),[])
