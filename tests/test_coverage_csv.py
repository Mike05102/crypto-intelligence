import csv
import io
import tempfile
import unittest
from pathlib import Path
from ci.signal_coverage import coverage_csv_rows, write_coverage_csv, COVERAGE_FIELDS

class CoverageCSVTests(unittest.TestCase):
    def test_status_missing_counts_dates_and_spreadsheet_safety(self):
        item = dict(current_judged=False, checks=0, input=False, series=0,
                    latest_input=None, latest_check=None, historical={}, prospective={})
        report = dict(built_at='2026-12-24T03:00:00+00:00', current_window_days=7, assets={
            'BTC': {'CI-S01': dict(item, input=True, series=4),
                    'CI-S02': dict(item, input=True, checks=2, latest_check=1798070400,
                                   historical={'24':0}, prospective={'168':1}),
                    'CI-S03': dict(item, input=True, checks=4, current_judged=True)},
            '=literal': {'CI-S07': dict(item)},
        })
        rows = [dict(zip(COVERAGE_FIELDS, row)) for row in coverage_csv_rows(report)]
        by_rule = {row['rule']:row for row in rows}
        self.assertEqual(len(rows), 4)
        self.assertEqual(by_rule['CI-S01']['evidence_status'], 'reference_only')
        self.assertEqual(by_rule['CI-S02']['evidence_status'], 'historical_assessment')
        self.assertEqual(by_rule['CI-S03']['evidence_status'], 'recent_assessment')
        self.assertEqual(by_rule['CI-S07']['evidence_status'], 'no_input')
        self.assertEqual(by_rule['CI-S02']['historical_n_24h'], 0)
        self.assertEqual(by_rule['CI-S02']['historical_n_168h'], '')
        self.assertEqual(by_rule['CI-S02']['prospective_n_168h'], 1)
        self.assertEqual(by_rule['CI-S02']['latest_check_utc'], '2026-12-24T00:00:00+00:00')
        self.assertEqual(by_rule['CI-S07']['symbol'], "'=literal")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'signal-evidence.csv'
            write_coverage_csv(path, report)
            parsed = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
            self.assertEqual(len(parsed), 4)
            self.assertEqual(parsed[0]['symbol'], "'=literal")
            self.assertEqual(parsed[-1]['rule'], 'CI-S03')


if __name__ == '__main__':
    unittest.main()
