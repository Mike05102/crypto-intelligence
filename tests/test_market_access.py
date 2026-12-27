import unittest
from datetime import datetime
from ci.market_access import market_access_evidence, available_modes
from ci.site import price_fallback

class MarketAccessTest(unittest.TestCase):
    def test_unique_reported_access_and_cutoff(self):
        now=datetime.fromisoformat('2026-12-27T16:35:00+09:00')
        row=dict(operator_id='a',symbol='COT',state='spot_modes_listed',modes=['order_book'],
                 paused_modes=['dealer'],retail_account_source_url='source',planned_mode_ends={'order_book':'2027-01-22T13:00:00+09:00'})
        registry=dict(operators=[dict(id='a',assets={'COT':'COT'}),dict(id='b',assets={})],venue_notices=[row,row,dict(row,operator_id='b')])
        self.assertEqual(market_access_evidence(registry,'COT',now),(1,True,True))
        cutoff=datetime.fromisoformat('2027-01-22T13:00:00+09:00')
        self.assertEqual(available_modes(row,cutoff),set())
        self.assertEqual(market_access_evidence(registry,'COT',cutoff),(0,True,True))
        self.assertEqual(market_access_evidence(registry,'BTC',now),(0,False,False))
