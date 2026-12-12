import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from ci.network_signals import detect_network


class NetworkSignals(unittest.TestCase):
    def test_payment_peer_data_only_matches_the_same_day_boundary(self):
        from ci.payment_peers import align

        days = {'BTC': {'2026-11-29': 120, '2026-11-30': 125}, 'BCH': {'2026-11-30': 20}}
        caps = {'BTC': {'recent': [{'end': 1795996800, 'amount_usd': 10000}], 'estimated': True},
                'BCH': {'recent': [{'end': 1796083200, 'amount_usd': 550}]}}
        comparison = align(days, caps)
        self.assertEqual(comparison['day'], '2026-11-30')
        self.assertEqual(comparison['paired'], 1)
        self.assertIsNone(comparison['rows'][0]['cap_usd'])
        self.assertEqual(comparison['rows'][1]['cap_usd'], 550)

    def test_payment_detector_waits_for_comparable_peers_and_measured_availability(self):
        from ci.payment_peers import CHAINS, align, valuation_inputs

        symbols = tuple(name for name in CHAINS if name != 'BTC')
        days = {name: {'2026-11-30': 20} for name in symbols}
        timestamp = 1796083200
        sources = {name: dict(recent=[dict(end=timestamp, amount_usd=500)], source_url='https://example.invalid/data',
                              retrieved_at='2026-12-01T04:00:00+00:00') for name in symbols}
        comparison = align(days, sources)
        comparison['retrieved_at'] = '2026-12-01T03:00:00+00:00'
        row, = valuation_inputs(comparison, sources, {'BCH'})
        self.assertEqual(len(row['peers']), 5)
        self.assertEqual(row['available_at'], '2026-12-01T04:00:00+00:00')
        sources['DASH']['estimated'] = True
        estimated = align(days, sources)
        estimated['retrieved_at'] = comparison['retrieved_at']
        self.assertEqual(valuation_inputs(estimated, sources, {'BCH'}), [])

    def test_holder_window_requires_all_days_and_uses_latest_publication(self):
        from ci.ton_balances import measure

        start = datetime(2026, 11, 24, tzinfo=timezone.utc)
        rows = []
        for offset in range(8):
            end = start + timedelta(days=offset)
            delay = 8 if offset == 2 else 1
            rows.append(dict(end=int(end.timestamp()), balance_nano=100 + offset,
                             published_at=(end + timedelta(days=delay)).isoformat(),
                             retrieved_at=(end + timedelta(days=delay, minutes=1)).isoformat()))
        with patch('ci.ton_balances.read', return_value={'rows': rows}):
            sample, = measure()['samples']
        self.assertEqual(sample['available_at'], rows[2]['published_at'])
        self.assertEqual(sample['retrieved_at'], rows[2]['retrieved_at'])
        with patch('ci.ton_balances.read', return_value={'rows': rows[:2] + rows[3:]}):
            self.assertEqual(measure()['samples'], [])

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
        by_venue = {row['operator']: row for row in records}
        self.assertEqual(set(by_venue), {'Coincheck', 'bitFlyer', 'SBI VC Trade'})
        record = by_venue['Coincheck']
        self.assertEqual(by_venue['bitFlyer']['mode'], 'dealer')
        self.assertEqual(by_venue['SBI VC Trade']['listing_day'], '2025-02-26')
        observed = timestamp(record['observed_at'])
        self.assertNotIn('observed_change', listing(record, observed))
        record['daily_prices'] = dict(before=record['day_start'] - 60, after=observed,
                                      before_close=1, after_close=1.25)
        self.assertEqual(listing(record, observed)['observed_change'], .25)
        record['daily_prices']['after'] = record['day_end'] - 1
        with self.assertRaises(ValueError):
            listing(record, observed)

    def test_btc_custody_cohort_requires_consecutive_final_days(self):
        import json
        from ci import holder_balances
        from ci.network_signals import DAY

        points = [dict(t=holder_balances.FIRST_DAY + i * DAY, v=100000 + i * 500,
                       finality='final') for i in range(8)]
        data = dict(interval='24h', reduction={'method':'exact'},
                    metric=dict(id=holder_balances.METRIC, unit='BTC', method={
                        'id':f'ckh-btc-entity-flows-v2:{holder_balances.METRIC}',
                        'timestampConvention':'utc_period_start_exclusive_end'}),
                    components=[dict(id=f'{holder_balances.METRIC}.7', name='Bitfinex', points=points)])
        retrieved = '2026-12-12T00:00:00Z'
        sample, = holder_balances.parse(json.dumps(data), retrieved)
        self.assertEqual(sample['scope'], holder_balances.COHORT)
        self.assertEqual(sample['previous_balance'], 100000)
        points[3]['finality'] = 'partial'
        self.assertEqual(holder_balances.parse(json.dumps(data), retrieved), [])

    def test_documented_unlock_uses_only_the_published_allocation(self):
        from ci.network_signals import measurements, timestamp
        from ci.sources import SOURCES
        from ci.token_releases import collect

        cutoff = '2026-12-03T04:00:00Z'
        row, = collect({'ARB'}, '2026-12-03T03:15:00Z')
        evaluated, events = detect_network({'CI-S05': [row]}, SOURCES, cutoff)
        self.assertEqual(evaluated, {'CI-S05'})
        self.assertEqual(events[0]['values']['scheduled'], 1_111_750_000)
        self.assertEqual(events[0]['values']['release_days'], ['2024-03-16'])
        observed = measurements('CI-S05', row, timestamp(row['observed_at']), events[0]['values'])
        self.assertEqual(observed['schedule'][0]['day'], '2024-03-16')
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
