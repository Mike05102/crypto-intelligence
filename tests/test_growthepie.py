import json
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from ci.growthepie import collect
from ci.network_signals import detect_network, timestamp
from ci.sources import GROWTHEPIE


class Growthepie(unittest.TestCase):
    def test_completed_day_uses_actual_acquisition_as_earliest_entry(self):
        day = date(2026, 12, 5)
        obtained = '2026-12-05T06:00:00+00:00'
        published = '2026-12-05T06:05:00+00:00'
        body = json.dumps([
            dict(metric_key=metric, origin_key='optimism', date=str(day - timedelta(days=offset)),
                 value=300 if offset <= 1 else 100)
            for offset in range(32) for metric in ('daa', 'txcount')
        ])
        with patch('ci.market.get', return_value=(body, obtained)):
            networks, inputs = collect(datetime.fromisoformat(published), {'OP'})
        self.assertEqual(networks['OP']['dates'], 31)
        self.assertEqual(networks['OP']['latest']['time'], '2026-12-05T00:00:00+00:00')
        self.assertEqual(len(inputs), 1)
        _, events = detect_network({'CI-S03': inputs}, {GROWTHEPIE}, published)
        event, = events
        self.assertEqual(event['time'], timestamp(obtained))
        self.assertEqual(event['observed_end'], timestamp('2026-12-05T00:00:00+00:00'))
        self.assertEqual(event['entry'], timestamp('2026-12-06T00:00:00+00:00'))
