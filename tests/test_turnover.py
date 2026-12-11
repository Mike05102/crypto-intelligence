import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from ci.sources import SPECTRUM_LIVE
from ci.turnover import append, baseline_progress, merge, observations, save_daily, saved_rows


class Turnover(unittest.TestCase):
    def test_does_not_capture_stale_or_replace_same_slot(self):
        current = datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc)
        quote = dict(source_url=SPECTRUM_LIVE, time=current.isoformat(), retrieved_at=current.isoformat(),
                     amount_usd=100, volume_usd_24h=10, venues=3)
        rows = append([], {'AAA': quote}, current.isoformat())
        self.assertEqual(len(rows), 1)
        self.assertEqual(append(rows, {'AAA': {**quote, 'volume_usd_24h': 20}}, current.isoformat()), rows)
        self.assertEqual(append([], {'AAA': quote}, current.replace(hour=7).isoformat()), [])

    def test_twenty_prior_utc_days_required_for_reference_detection(self):
        daily = [dict(observed=86400 * index + 3600, retrieved=86400 * index + 3630,
                      values={'AAA': [100, 10 if index < 21 else 30, 3]}) for index in range(1, 22)]
        record, = observations(daily)
        self.assertEqual(record[3]['volume_ratio'], 3)
        self.assertEqual(list(observations(daily[1:])), [])
        self.assertEqual(list(observations(daily[:13] + daily[14:])), [])
        self.assertEqual(baseline_progress(daily[:20]), {'AAA': 20})
        self.assertEqual(baseline_progress(daily[:13] + daily[14:]), {'AAA': 7})
        self.assertEqual(baseline_progress(daily[:-1] + [
            {**daily[-1], 'observed': daily[-1]['observed'] + 3600},
        ]), {'AAA': 1})

    def test_inbox_fills_only_missing_slots_and_first_daily_sample_survives(self):
        day = 1796947200
        first = dict(observed=day + 3600, retrieved=day + 3610, values={'BTC': [1, 10, 3]})
        replacement = {**first, 'observed': day + 3900, 'retrieved': day + 3910, 'values': {'BTC': [1, 50, 3]}}
        next_day = {**first, 'observed': first['observed'] + 86400, 'retrieved': first['retrieved'] + 86400}
        late = {**next_day, 'retrieved': next_day['observed'] + 901}
        now = datetime.fromtimestamp(day + 2 * 86400, timezone.utc).isoformat()
        self.assertEqual(merge([first], [replacement, late], now), [first])
        self.assertEqual(merge([first], [replacement, next_day], now), [first, next_day])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            save_daily([first], root)
            save_daily([replacement, next_day], root)
            self.assertEqual(saved_rows(root), [first, next_day])

    def test_two_six_hour_windows_use_same_slot_and_only_first_eligible_each_day(self):
        rows = []
        for day in range(1, 22):
            for hour in (1, 7):
                observed = day * 86400 + hour * 3600
                symbols = {'AAA': [100,10,3]} if hour == 7 or day > 1 else {}
                if hour == 1:
                    symbols['BBB'] = [200,20,4]
                else:
                    symbols['BBB'] = [300,30,4]
                rows.append(dict(observed=observed, retrieved=observed + 30, values=symbols))
        results = {symbol: values for symbol, _, _, values in observations(rows)}
        self.assertEqual({symbol: value['slot_utc'] for symbol,value in results.items()}, {'AAA':6, 'BBB':0})
        self.assertEqual(len(list(observations(rows))), 2)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            save_daily(rows, root)
            self.assertEqual(sorted(saved_rows(root), key=lambda row: row['observed']), rows)
