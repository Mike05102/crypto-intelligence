import unittest

from ci.signals import DAY, HOLDOUT_START
from ci.spike_research import compare, group_summary, prior_momentum, research


class SpikeResearchTests(unittest.TestCase):
    def test_price_only_uses_complete_history_strictly_before_signal(self):
        start = HOLDOUT_START
        points = {start + i * DAY: 100 for i in range(-8, 0)}
        points.update({start - DAY: 105, start: 60, start + DAY: 100, start + 2 * DAY: 110})
        event = dict(time=start, entry=start + DAY, symbol='EX', price_symbol='EX', matched=False)
        self.assertTrue(prior_momentum(event, points))
        benchmark = compare([event], {'EX': points}, 24, start=start, stop=start + 3 * DAY,
                            price_benchmark=True)['price_benchmark']
        self.assertEqual(benchmark['universe']['count'], 1)
        self.assertEqual(benchmark['signal']['count'], 0)
        self.assertEqual(benchmark['momentum']['gains_10pct'], 1)
        del points[start - 4 * DAY]
        self.assertIsNone(prior_momentum(event, points))

    def test_chronological_groups_share_one_nonoverlap_budget(self):
        start = HOLDOUT_START
        prices = {'EX': {start + i * DAY: close for i,close in enumerate([100,100,99,99,111,125])}}
        candidates = [dict(time=start + i*DAY, entry=start + (i+1)*DAY, symbol='EX', price_symbol='EX', matched=i != 0)
                      for i in (0,1,2,4)]
        result = compare(candidates, prices, 24, start=start, stop=start + 5 * DAY)
        self.assertEqual(result['comparison']['count'], 1)
        self.assertEqual(result['matched']['count'], 1)
        self.assertEqual(result['matched']['spikes'], 1)
        self.assertAlmostEqual(result['matched']['net_scenario'], 111/99 - 1.005)

    def test_component_comparison_partitions_the_same_windows(self):
        start = HOLDOUT_START
        combinations = ((True, True), (True, False), (False, True), (False, False))
        candidates = [dict(time=start, entry=start + DAY, symbol=symbol, price_symbol=symbol,
                           matched=all(flags), components=flags)
                      for symbol, flags in zip(('AA', 'BB', 'CC', 'DD'), combinations)]
        prices = {row['symbol']: {start + DAY: 100, start + 2 * DAY: end}
                  for row, end in zip(candidates, (120, 80, 104, 95))}
        report = compare(candidates, prices, 24, start=start, stop=start + 3 * DAY, compare_components=True)
        groups = report['components']
        self.assertEqual(sum(group['count'] for group in groups.values()), 4)
        self.assertEqual(groups['both']['gains_10pct'], 1)
        self.assertEqual(groups['usage_only']['losses_20pct'], 1)

    def test_joint_checks_wait_until_both_conditions_are_known(self):
        start = HOLDOUT_START
        checks = {('LEGACY', 1): {'CI-S03': (start,start + DAY + 60,True)},
                  ('EX', 1): {'CI-S06': (start,start,True)},
                  ('EX', 2): {'CI-S03': (start + DAY,start + DAY,True)}}
        prices = {'EX': {start + i * DAY: close for i,close in enumerate([100,100,112,100])}}
        study = research(checks, prices, {'LEGACY': {'symbol':'EX'}}, start + 3 * DAY)
        joint = next(row for row in study['patterns'] if row['rules'] == ('CI-S03','CI-S06'))
        self.assertEqual(joint['sessions'], 1)
        late = joint['horizons'][0]['late']
        self.assertAlmostEqual(late['matched']['mean'], 100/112 - 1)
        self.assertEqual(late['matched']['spikes'], 0)

    def test_symmetric_tails_and_total_loss_limitation(self):
        sample = [dict(change=value, max_adverse=min(value,0), btc_difference=None) for value in (.2,-.5,1.0,0.)]
        tails = group_summary(sample, (10,20,50,100))['tails']
        self.assertEqual(tails[20]['up']['hits'], 2)
        self.assertEqual(tails[50]['down']['hits'], 1)
        self.assertEqual(tails[100]['up']['hits'], 1)
        self.assertIsNone(tails[100]['down']['rate'])
        self.assertGreater(tails[50]['down']['adjusted_interval'][1], tails[50]['down']['wilson_95'][1])
