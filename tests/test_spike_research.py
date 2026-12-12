import unittest

from ci.signals import DAY, HOLDOUT_START
from ci.spike_research import compare, research


class SpikeResearchTests(unittest.TestCase):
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
