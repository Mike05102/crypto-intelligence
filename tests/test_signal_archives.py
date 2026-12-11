import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ci import forward, listings, timed_inputs


class SignalArchives(unittest.TestCase):
    def test_prospective_history_keeps_records_after_rolling_expiry(self):
        capture = 1796947200
        event = dict(symbol='ETH', id='CI-S03', time=capture, values={'transactions':2})
        record, = forward.merge([], [event], capture)
        with TemporaryDirectory() as directory:
            path = Path(directory)
            forward.preserve(path, [record])
            active = forward.merge([record], [], capture + 100 * forward.DAY)
            self.assertEqual(active, [])
            forward.preserve(path, active)
            self.assertEqual(forward.read(path / '2026.json'), [record])

    def test_network_rechecks_keep_original_availability_and_values(self):
        row = dict(symbol='APE', category='ethereum_gaming', observed_at='2026-12-10T00:00:00Z',
                   available_at='2026-12-10T00:17:00Z', retrieved_at='2026-12-10T00:17:00Z', usage=101)
        later = dict(row, available_at='2026-12-10T06:17:00Z', usage=102)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(timed_inputs.merge({'CI-S04':[row]}, persist=True, root=root)['CI-S04'], [row])
            self.assertEqual(timed_inputs.merge({'CI-S04':[later]}, persist=True, root=root)['CI-S04'], [row])
            self.assertEqual(timed_inputs.merge({}, root=root)['CI-S04'], [row])

    def test_only_completed_dated_spot_notices_become_inputs(self):
        title = '2026年12月9日 ビットコイン（BTC）の現物取扱いを開始しました'
        item = dict(url='https://corp.zaif.jp/info/spot-announcement',
                    published_at='2026-12-10T08:00:00+00:00', retrieved_at='2026-12-10T08:20:00+00:00')
        notice = listings.announcement(title, item, 'ZAIF')
        self.assertIsNone(listings.announcement(title.replace('現物', '先物'), item, 'ZAIF'))
        self.assertIsNone(listings.announcement(title.replace('しました', '予定'), item, 'ZAIF'))
        self.assertIsNone(listings.announcement(title.replace('9日', '12日'), item, 'ZAIF'))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'official-listings.json'
            first = listings.save(path, [notice])
            self.assertEqual(listings.save(path, [dict(notice, retrieved_at='2030-12-01')]), first)
        row, = listings.collect({'BTC'}, {}, first)
        self.assertEqual(row['published_at'], item['published_at'])
        self.assertEqual(row['notice_url'], item['url'])
        self.assertEqual(row['observed_at'], item['published_at'])
