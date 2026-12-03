import unittest

from ci.network_signals import detect_network


class NetworkSignals(unittest.TestCase):
    def test_unapproved_and_future_records_do_not_create_events(self):
        source = 'https://example.invalid/data'
        row = dict(symbol='BTC', cohort_id='stable', classification_changed=False,
                   previous_balance=100, current_balance=103,
                   start='2026-11-24T00:00:00Z', observed_at='2026-12-01T00:00:00Z',
                   retrieved_at='2026-12-01T00:00:02Z', source_urls=[source])
        cutoff = '2026-12-02T00:00:00Z'
        self.assertEqual(detect_network({'CI-S02': [row]}, set(), cutoff), (set(), []))
        self.assertEqual(detect_network({'CI-S02': [{**row, 'retrieved_at': '2026-12-03T00:00:00Z'}]},
                                        {source}, cutoff), (set(), []))
        evaluated, events = detect_network({'CI-S02': [row]}, {source}, cutoff)
        self.assertEqual(evaluated, {'CI-S02'})
        self.assertAlmostEqual(events[0]['values']['increase'], .03)

    def test_listing_does_not_use_later_price(self):
        source = 'https://example.invalid/data'
        row = dict(symbol='ABC', market_kind='spot', source_urls=[source],
                   first_spot_at='2026-12-01T00:00:00Z', published_at='2026-11-30T00:00:00Z',
                   observed_at='2026-12-01T00:00:00Z', retrieved_at='2026-12-01T00:00:01Z',
                   before=dict(price=1, currency='JPY', venue='x', time='2026-11-30T23:59:00Z'),
                   after=dict(price=2, currency='JPY', venue='x', time='2026-12-01T00:01:00Z'))
        _, events = detect_network({'CI-S08': [row]}, {source}, '2026-12-02T00:00:00Z')
        self.assertNotIn('observed_change', events[0]['values'])


    def test_listing_day_requires_closes_on_both_sides(self):
        from ci.listings import collect
        from ci.network_signals import listing, timestamp
        records = collect({'TRX'}, {})
        self.assertEqual(len(records), 2)
        record = next(row for row in records if row['operator'] == 'Coincheck')
        self.assertEqual(records[1]['mode'], 'dealer')
        observed = timestamp(record['observed_at'])
        self.assertNotIn('observed_change', listing(record, observed))
        record['daily_prices'] = dict(before=record['day_start'] - 60, after=observed,
                                      before_close=1, after_close=1.25)
        self.assertEqual(listing(record, observed)['observed_change'], .25)
        record['daily_prices']['after'] = record['day_end'] - 1
        with self.assertRaises(ValueError):
            listing(record, observed)

    def test_documented_unlock_uses_only_the_published_allocation(self):
        from ci.sources import SOURCES
        from ci.token_releases import collect

        cutoff = '2026-12-03T04:00:00Z'
        row, = collect({'ARB'}, '2026-12-03T03:15:00Z')
        evaluated, events = detect_network({'CI-S05': [row]}, SOURCES, cutoff)
        self.assertEqual(evaluated, {'CI-S05'})
        self.assertEqual(events[0]['values']['scheduled'], 1_111_750_000)
        self.assertEqual(events[0]['values']['release_days'], ['2024-03-16'])
        self.assertEqual(events[0]['values']['supply_day'], '2024-03-07')
        early = dict(row, observed_at='2024-03-12T16:16:04Z')
        self.assertEqual(detect_network({'CI-S05': [early]}, SOURCES, cutoff), ({'CI-S05'}, []))

    def test_cohort_uses_published_time_for_return_entry(self):
        from ci.network_signals import timestamp

        source = 'https://example.invalid/verified'
        row = dict(symbol='TON', cohort_id='fixed', classification_changed=False,
                   previous_balance=100, current_balance=103,
                   start='2026-11-24T00:00:00Z', observed_at='2026-12-01T00:00:00Z',
                   available_at='2026-12-01T01:00:00Z', retrieved_at='2026-12-01T01:00:02Z',
                   source_urls=[source])
        _, events = detect_network({'CI-S02': [row]}, {source}, '2026-12-02T00:00:00Z')
        self.assertEqual(events[0]['time'], timestamp(row['available_at']))
        self.assertEqual(events[0]['entry'], timestamp('2026-12-02T00:00:00Z'))
        self.assertEqual(detect_network({'CI-S02': [row]}, {source}, row['observed_at']), (set(), []))
