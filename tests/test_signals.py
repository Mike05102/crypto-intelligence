import unittest

from ci.signals import close_prices, daily_events, evaluate, observed_return, wilson


class Signals(unittest.TestCase):
    def test_volume_requires_complete_history(self):
        rows = [dict(end=(index + 1) * 86400, close=100, volume=10) for index in range(21)]
        rows[-1] = dict(rows[-1], volume=20)
        self.assertEqual([row['id'] for row in daily_events('BTC', rows)], ['CI-S01'])
        self.assertEqual(daily_events('BTC', rows[:10] + rows[11:]), [])

    def test_exact_exit_and_benchmark(self):
        rows = [dict(end=86400, close=100), dict(end=172800, close=100), dict(end=259200, close=110)]
        event = dict(id='CI-S01', symbol='BTC', time=86400)
        results = evaluate([event], {'BTC': {'rows': rows}})['CI-S01']
        self.assertEqual([row['count'] for row in results], [0, 0, 1, 0, 0, 0])
        self.assertAlmostEqual(results[2]['mean'], .1)
        self.assertEqual(results[2]['btc_mean_difference'], 0)
        self.assertIsNone(results[2]['net'])
        self.assertIsNone(wilson(0, 0))

    def test_event_outcome_matches_summary_without_filling_gaps(self):
        rows = [dict(end=i * 86400, close=100 + i) for i in (1, 2, 3, 5)]
        event = dict(id='CI-S06', symbol='ETH', time=86400)
        histories = {'ETH': {'rows': rows}}
        prices = close_prices(histories)
        result = observed_return(event, 24, prices)
        self.assertEqual((result['start'], result['end']), (172800, 259200))
        self.assertEqual(result['change'], evaluate([event], histories)['CI-S06'][2]['mean'])
        self.assertIsNone(observed_return(event, 1, prices))
        self.assertIsNone(observed_return(event, 72, prices))
