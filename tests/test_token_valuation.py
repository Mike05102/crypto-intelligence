import unittest

from ci.keyhole import stamp
from ci.network_signals import valuation
from ci.token_valuation import COHORT, collect


class TokenValuation(unittest.TestCase):
    def test_compares_exact_common_day_with_five_peers_and_tracks_availability(self):
        end = 1796342400
        known = stamp(end + 600)
        source = 'https://example.invalid/data'
        networks = {symbol: dict(scope='ethereum_token_transfers', source_urls=[source], retrieved_at=known,
                                 recent_addresses=[dict(end=end, count=100)]) for symbol in COHORT}
        caps = {symbol: dict(retrieved_at=known, source_url=source, attribution=source,
                            recent=[dict(end=end, amount_usd=1000 if index else 300)])
                for index, symbol in enumerate(COHORT)}
        panel, rows = collect(networks, caps)
        self.assertEqual(panel['time'], stamp(end))
        self.assertEqual(len(rows), 6)
        self.assertEqual(panel['history'][COHORT[0]], [dict(end=end, value=.3)])
        self.assertEqual(rows[0]['available_at'], known)
        self.assertEqual(len(rows[0]['peers']), 5)
        self.assertEqual(valuation(rows[0], end)['multiple'], 3)
        self.assertIsNone(valuation(rows[1], end))
        caps[COHORT[0]]['recent'][0]['end'] += 86400
        self.assertEqual(collect(networks, caps), (None, []))
