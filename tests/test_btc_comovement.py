import copy,json,unittest
from datetime import datetime,timezone
from pathlib import Path
from ci.btc_coinlore_daily import record
from ci.btc_comovement import compute,render
from ci.sources import SOURCES
from ci.drawdown_report import DAY

class BtcComovementTest(unittest.TestCase):
    def fixture(self):
        now=datetime(2026,12,27,12,tzinfo=timezone.utc)
        cache=json.loads(Path(__file__).with_name('coinlore-btc-receipt-fixture.json').read_text())
        btc=record(cache,now)
        end=int(now.timestamp())//DAY*DAY-2*DAY
        required=range(end-60*DAY,end+1,DAY)
        base={r['end']:r['close'] for r in btc['rows']}
        history={}
        for s,kind in [('ETH','same'),('XRP','inverse'),('WBTC','same'),('ADA','flat')]:
            src=next(url for url,row in SOURCES.items() if row.get('title')==s.lower()+'.PriceUSD')
            prices=[(base[t]*.01 if kind=='same' else 1000/base[t] if kind=='inverse' else 1) for t in required]
            history[s]=dict(currency='USD',source_url=src,publisher='CryptoKeyhole',license='CC BY 4.0',
                            attribution=SOURCES[src]['attribution'],retrieved_at=now.isoformat(),
                            rows=[{'end':t,'close':p} for t,p in zip(required,prices)])
        return dict(built_at=now.isoformat(),btc_coinlore_daily=btc,history=history,registry=dict(operators=[],
                    venue_notices=[dict(symbol=s,state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.invalid/') for s in history]))
    def test_separate_feeds_aligned_exact_signs_and_wrapper_exclusion(self):
        m=self.fixture();before=copy.deepcopy(m);result=compute(m)
        self.assertEqual(result['cohort'],3)
        self.assertEqual(result['wrapped_excluded'],1)
        rows={r['symbol']:r for r in result['rows']}
        self.assertEqual(set(rows),{'ETH','XRP'})
        self.assertAlmostEqual(rows['ETH']['corr30'],1)
        self.assertAlmostEqual(rows['ETH']['corr60'],1)
        self.assertAlmostEqual(rows['XRP']['corr30'],-1)
        self.assertEqual(rows['ETH']['co_up'],result['up'])
        self.assertEqual(rows['ETH']['co_down'],result['down'])
        self.assertEqual(rows['XRP']['co_up'],0)
        self.assertEqual(rows['XRP']['co_down'],0)
        for language in ('ja','en'):
            html=render(m,language)
            self.assertIn('data-btc-correlation-count="2"',html)
            self.assertIn(f'data-co-up="{result["up"]}/{2*result["up"]}"',html)
            self.assertIn(f'data-co-down="{result["down"]}/{2*result["down"]}"',html)
            self.assertNotIn('data-btc-correlation-symbol="WBTC"',html)
            self.assertIn('CryptoKeyhole · CC BY 4.0',html)
            self.assertIn('Data provided by CoinLore',html)
        self.assertEqual(m,before)
    def test_missing_btc_or_alt_dates_and_alternate_source(self):
        m=self.fixture();m['btc_coinlore_daily']['rows'].pop(-10)
        self.assertIsNone(compute(m))
        m=self.fixture();m['history']['ETH']['rows'].pop(0);m['history']['XRP']['display_only']=True
        self.assertIsNone(compute(m))
        m=self.fixture();m['btc_coinlore_daily']['source_url']='https://example.invalid/'
        self.assertIsNone(compute(m))
        m=self.fixture();m['built_at']='2026-12-30T12:00:00+00:00'
        self.assertIsNone(compute(m))
