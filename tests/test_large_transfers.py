import unittest
from datetime import datetime, timezone

from ci.large_transfers import summarize


class LargeTransfers(unittest.TestCase):
    def test_distinguishes_exchange_flows_and_deduplicates_transactions(self):
        data = '''time_utc,chain,asset,amount,value_usd,kind,from,to,tx,block,position
2026-12-04T01:00:00Z,bitcoin,BTC,1,100000000,Exchange deposit,,x,partial,1,
2026-12-03T01:00:00Z,bitcoin,BTC,1,100000000,Exchange deposit,,x,a,1,
2026-12-03T01:00:00Z,bitcoin,BTC,2,200000000,Exchange deposit,,x,a,1,
2026-12-02T01:00:00Z,bitcoin,BTC,1,100000000,Within an exchange,x,x,b,1,
2026-12-02T01:00:00Z,ethereum,BTC,1,100000000,Exchange withdrawal,x,,other,1,
2026-11-25T01:00:00Z,ethereum,ETH,1,100000000,Exchange withdrawal,x,,c,1,
'''.encode()
        now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
        report = summarize(data, {'BTC', 'ETH'}, now)
        self.assertEqual(report['windows']['7']['assets'], {'BTC': {'deposits': 1, 'internal': 1}})
        self.assertEqual(report['windows']['previous_7']['assets'], {'ETH': {'withdrawals': 1}})
        self.assertEqual(report['windows']['30']['assets']['ETH'], {'withdrawals': 1})
        self.assertEqual(report['last_observed_at'], '2026-12-03T01:00:00+00:00')
        with self.assertRaises(ValueError):
            summarize(data.replace(b'200000000', b'99999999'), {'BTC'}, now)

    def test_next_day_outcomes_keep_missing_days_and_both_directions(self):
        data = '''time_utc,chain,asset,amount,value_usd,kind,from,to,tx,block,position
2026-12-02T01:00:00Z,ethereum,ETH,1,100000000,Exchange deposit,,x,a,1,
2026-12-02T02:00:00Z,ethereum,ETH,1,100000000,Exchange withdrawal,x,,b,2,
2026-12-03T01:00:00Z,ethereum,ETH,1,100000000,Exchange withdrawal,x,,c,3,
'''.encode()
        start = int(datetime(2026, 12, 3, tzinfo=timezone.utc).timestamp())
        histories = {asset: {'rows': [{'end': start, 'close': 100}, {'end': start + 86400, 'close': close}]}
                     for asset, close in (('ETH', 110), ('BTC', 105))}
        outcomes = summarize(data, {'ETH'}, datetime(2026, 12, 5, tzinfo=timezone.utc), histories)['next_day_outcomes']['ETH']
        self.assertEqual(outcomes['both']['count'], 1)
        self.assertAlmostEqual(outcomes['both']['btc_mean_difference'], .05)
        self.assertEqual(outcomes['withdrawals']['observed_days'], 1)
        self.assertEqual(outcomes['withdrawals']['count'], 0)

    def test_older_sample_expands_study_without_changing_existing_windows(self):
        data = b'''time_utc,chain,asset,amount,value_usd,kind,from,to,tx,block,position
2026-12-03T01:00:00Z,ethereum,ETH,1,100000000,Exchange deposit,,x,new,1,
2026-10-15T01:00:00Z,ethereum,ETH,1,100000000,Exchange deposit,,x,old,2,
'''
        start = int(datetime(2026, 10, 16, tzinfo=timezone.utc).timestamp())
        histories = {asset: {'rows': [{'end': start, 'close': 100}, {'end': start + 86400, 'close': close}]}
                     for asset, close in (('ETH', 110), ('BTC', 105))}
        report = summarize(data, {'ETH'}, datetime(2026, 12, 4, tzinfo=timezone.utc), histories)
        self.assertEqual(report['next_day_outcomes']['ETH']['deposits']['count'], 0)
        self.assertEqual(report['windows']['30']['assets']['ETH']['deposits'], 1)
        periods = report['next_day_study']['periods']
        self.assertEqual(periods['all']['outcomes']['ETH']['deposits']['observed_days'], 2)
        early = periods['earlier']['outcomes']['ETH']['deposits']
        self.assertEqual(early['count'], 1)
        self.assertAlmostEqual(early['btc_mean_difference'], .05)
        self.assertAlmostEqual(early['net_scenario'], .095)
        self.assertEqual(periods['later']['outcomes']['ETH']['deposits']['count'], 0)
