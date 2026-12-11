import json
import unittest
from datetime import datetime, timedelta, timezone
from urllib.error import URLError

from ci.quantum import watch


class QuantumWatch(unittest.TestCase):
    def test_daily_baseline_update_and_failed_retry(self):
        now = datetime(2026, 12, 11, 14, tzinfo=timezone.utc)
        sources = {symbol: {'status': 'observed', 'items': []} for symbol in ('BTC', 'ETH', 'SOL', 'XRP', 'SUI')}

        def fetch(url, ttl):
            repo = 'bitcoin/bips' if 'bitcoin/bips' in url else 'ethereum/EIPs'
            return json.dumps([{'html_url': f'https://github.com/{repo}/commit/abc',
                                'commit': {'committer': {'date': '2026-12-10T00:00:00Z'}}}]), now.isoformat()

        initial = watch({}, sources, now, fetch)
        self.assertEqual(initial['assets']['SOL']['state'], 'baseline')
        failing = dict(sources, SOL={'status': 'unavailable'})
        next_day = now + timedelta(hours=2)

        def offline(*_):
            raise URLError('offline')

        failed = watch(initial, failing, next_day, offline)
        self.assertEqual(failed['assets']['SOL']['last_success'], now.isoformat())
        self.assertEqual(failed['assets']['BTC']['state'], 'unavailable')
        recovered = watch(failed, sources, next_day + timedelta(minutes=20), fetch)
        self.assertEqual(recovered['assets']['BTC']['state'], 'unchanged')
        self.assertEqual(recovered['assets']['SOL']['state'], 'unchanged')
        self.assertEqual(recovered['assets']['XRP']['checked'], next_day.isoformat())
