import unittest

from ci.reference_archive import append, coverage, last_saved
from ci.sources import SPECTRUM_LIVE


class ReferenceArchive(unittest.TestCase):
    def test_distinct_observed_slots_keep_the_first_fresh_reference(self):
        quote = dict(amount_usd=1, venues=3, time='2026-12-04T00:08:00Z',
                     retrieved_at='2026-12-04T00:09:00Z', source_url=SPECTRUM_LIVE)
        rows = append([], {'ABC': quote}, '2026-12-04T00:10:00Z')
        self.assertEqual(coverage(rows)['by_asset'], {'ABC': 1})
        updated = {**quote, 'time': '2026-12-04T00:11:00Z', 'amount_usd': 2}
        self.assertEqual(append(rows, {'ABC': updated}, '2026-12-04T00:13:00Z'), rows)
        self.assertEqual(append(rows, {'ABC': updated}, '2026-12-04T06:10:00Z'), rows)

    def test_missing_data_does_not_make_a_snapshot(self):
        self.assertEqual(append([], {}, '2026-12-04T00:10:00Z'), [])

    def test_last_saved_is_a_valid_prior_reference_only_for_missing_quotes(self):
        rows = [dict(time='2026-12-01T00:00:00Z', retrieved_at='2026-12-01T00:01:00Z', prices={'OLD':[1,2]}),
                dict(time='2026-12-08T00:00:00Z', retrieved_at='2026-12-08T00:01:00Z', prices={'USD':[2,3], 'LIVE':[3,2]}),
                dict(time='2026-12-11T00:00:00Z', retrieved_at='2026-12-11T00:01:00Z', prices={'USD':[5,3]})]
        result = last_saved(rows, {'LIVE':{}}, {'OLD','USD','LIVE'}, '2026-12-10T00:00:00Z')
        self.assertEqual(set(result), {'USD'})
        self.assertEqual(result['USD']['amount_usd'], 2)
