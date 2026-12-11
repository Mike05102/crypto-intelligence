import json
import unittest
from datetime import datetime
from unittest.mock import patch

from ci.home import DAY, panels
from ci.sol_turnover import append, collect


class HomePanels(unittest.TestCase):
    def test_market_ranking_uses_a_broad_single_day_when_latest_coverage_is_thin(self):
        end = int(datetime.fromisoformat('2026-12-11T00:00:00+00:00').timestamp())
        assets = [f'A{i:02}' for i in range(15)]
        market = dict(built_at='2026-12-11T01:00:00+00:00', history={}, reference_jpy={},
                      registry={'venue_notices': [dict(symbol=s, modes=['dealer'], retail_account_source_url='official')
                                                  for s in assets]},
                      market_caps={s: {'recent':[dict(end=end-DAY, amount_usd=amount)]}
                                   for amount, s in enumerate(assets, 1)})
        for s in assets[:10]:
            market['market_caps'][s]['recent'].append(dict(end=end, amount_usd=100))
        home = panels(market, [], {})
        self.assertEqual(home['ranking_end'], end-DAY)
        self.assertEqual([row['symbol'] for row in home['rows']], list(reversed(assets[-10:])))

    def test_sol_quote_rejects_wrapped_and_keeps_first_six_hour_observation(self):
        now = datetime.fromisoformat('2026-12-11T01:00:00+00:00')
        end = int(now.timestamp()) - 30
        asset = dict(id=11733, website_slug='solana', symbol='SOL', last_updated=end,
                     quotes={'USD': {'volume_24h':12}})
        body = json.dumps(dict(data={'11733':asset}, metadata={'error':None}))
        with patch('ci.sol_turnover.get', return_value=(body, now.isoformat())):
            item = collect(now)
        self.assertEqual(item['usd'], 12)
        self.assertEqual(append([item], dict(item, usd=24), now.isoformat()), [item])
        with patch('ci.sol_turnover.get', return_value=(body.replace('solana', 'wrapped-sol'), now.isoformat())):
            self.assertIsNone(collect(now))

    def test_sol_home_uses_newer_live_observation_without_adding_a_saved_bar(self):
        end = int(datetime.fromisoformat('2026-12-11T00:00:00+00:00').timestamp())
        archived = dict(observed=end+10, retrieved=end+20, usd=10)
        current = dict(observed=end+30, retrieved=end+40, usd=12)
        market = dict(built_at='2026-12-11T01:00:00+00:00', history={}, reference_jpy={}, sol_turnover=current,
                      registry={'venue_notices':[dict(symbol='SOL', modes=['dealer'], retail_account_source_url='official')]},
                      market_caps={'SOL':{'recent':[dict(end=end, amount_usd=100)]}})
        row, = panels(market, [], {'2026-12-10':{'JPY':'150','USD':'1'}}, [archived])['rows']
        self.assertEqual(row['volume_latest']['end'], current['observed'])
        self.assertEqual(row['volume_latest']['value'], 1800)
        self.assertEqual(row['volume'], [])

    def test_ranking_requires_documented_spot_and_rolling_values_use_prior_fx(self):
        end = int(datetime.fromisoformat('2026-12-10T00:00:00+00:00').timestamp())
        market = dict(built_at='2026-12-10T03:00:00+00:00',
            registry={'venue_notices':[
                {'symbol':'BTC','retail_account_source_url':'https://example.invalid/eligibility','modes':['dealer']},
                {'symbol':'ETH','retail_account_source_url':'https://example.invalid/eligibility','modes':['dealer'],
                 'scheduled_end':'2026-12-09T09:00:00+00:00','ending_modes':['dealer']},
            ]},
            market_caps={'BTC':{'recent':[{'end':end,'amount_usd':1}]},
                         'ETH':{'recent':[{'end':end,'amount_usd':2}]}},
            history={'BTC':{'currency':'USD','rows':[{'start':end-DAY,'end':end,'volume':None}]}},
            reference_jpy={'BTC':{'rows':[{'end':end,'close':125}],'source_urls':['https://example.invalid/price']}})
        rows = [dict(observed=end-DAY+3600,retrieved=end-DAY+3700,values={'BTC':[1,4,3]}),
                dict(observed=end+3600,retrieved=end+3700,values={'BTC':[1,5,3]})]
        home = panels(market, rows, {'2026-12-08':{'JPY':'120','USD':'1'},
                                    '2026-12-09':{'JPY':'135','USD':'1'}})
        self.assertEqual(home['eligible'], 1)
        self.assertEqual(home['end'] - home['start'], 90 * DAY)
        row, = home['rows']
        self.assertEqual(row['price'], [{'end':end-DAY,'value':125}])
        self.assertEqual(row['volume_kind'], 'rolling')
        self.assertEqual(row['volume'], [{'end':end-DAY+3600,'value':480,'fx_day':'2026-12-08'}])
        missing = panels(market, rows, {})['rows'][0]
        self.assertEqual(missing['rolling_count'], 1)
        self.assertEqual(missing['volume'], [])
