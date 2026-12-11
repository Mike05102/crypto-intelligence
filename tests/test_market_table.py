import json
import unittest
from datetime import datetime

from ci.market_table import tickers


class MarketTableTests(unittest.TestCase):
    def test_identity_observation_return_and_cap_use_the_same_ticker(self):
        observed = '2026-12-11T05:00:00+00:00'
        received = '2026-12-11T05:02:00+00:00'
        btc = dict(id=1, symbol='BTC', website_slug='bitcoin', circulating_supply=20,
                   last_updated=int(datetime.fromisoformat(observed).timestamp()),
                   quotes={'USD': dict(price=100, market_cap=2000, percentage_change_24h=-4, percent_change_24h=-4)})
        fixture = dict(metadata={'error':None}, data={'1':btc})
        received_data = lambda: tickers(json.dumps(fixture), received, {'2026-12-10':{'USD':'1','JPY':'150'}})
        row = received_data()['BTC']
        self.assertEqual((row['value'], row['change_24h'], row['cap_usd'], row['time']),
                         (15000, -.04, 2000, observed))
        btc['quotes']['USD'].update(market_cap=2100, percent_change_24h=-6)
        row = received_data()['BTC']
        self.assertNotIn('cap_usd', row)
        self.assertNotIn('change_24h', row)
        fixture['data']['2'] = dict(btc, id=2, website_slug='wrapped-bitcoin')
        self.assertEqual(received_data(), {})
