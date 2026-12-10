import unittest

from ci.forward import DAY, MAX_OBSERVATION_AGE, RETENTION_DAYS, merge, summarize


class ProspectiveSignals(unittest.TestCase):
    def test_ledger_keeps_first_capture_without_backfilling(self):
        capture = (RETENTION_DAYS + 5) * DAY
        recent = dict(id='CI-S06', symbol='BTC', time=capture, values={'close': 100})
        older = dict(recent, time=capture - MAX_OBSERVATION_AGE - 1)
        future = dict(recent, time=capture + 1)
        records = merge([], [recent, older, future], capture)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['captured_at'], capture)
        revised = dict(recent, values={'close': 101})
        self.assertEqual(merge(records, [revised], capture + 1), records)
        self.assertEqual(merge(records, [recent], capture + (RETENTION_DAYS + 1) * DAY), [])

    def test_exit_uses_first_close_after_capture(self):
        rows = [dict(end=day * DAY, close=price) for day, price in enumerate((70, 90, 100, 110, 121), 1)]
        detection = dict(id='CI-S06', symbol='BTC', time=DAY, captured_at=3 * DAY - 1)
        histories = {'BTC': {'rows': rows[:3]}}
        pending = summarize([detection], histories)
        self.assertEqual(pending['counts']['CI-S06'], 1)
        self.assertEqual(pending['results']['CI-S06'][2]['count'], 0)
        self.assertEqual(pending['by_asset']['BTC']['CI-S06'],
                         dict(registered=1, latest_capture=3 * DAY - 1, settled=[]))
        histories['BTC']['rows'] = rows
        second = dict(detection, symbol='ETH')
        report = summarize([detection, second], histories)
        outcome = report['results']['CI-S06'][2]
        self.assertEqual(outcome['count'], 1)
        self.assertAlmostEqual(outcome['mean'], .1)
        self.assertEqual(report['by_asset']['BTC']['CI-S06']['settled'], [outcome])
        self.assertEqual(report['by_asset']['ETH']['CI-S06']['settled'], [])

    def test_new_retrieval_does_not_duplicate_the_same_closed_observation(self):
        capture = 10 * DAY
        first = dict(id='CI-S04', symbol='APE', time=capture, observed_end=capture - 3600,
                     values={'multiple': 100})
        records = merge([], [first], capture)
        later = dict(first, time=capture + 150, values={'multiple': 90})
        self.assertEqual(merge(records, [later], capture + 150), records)
