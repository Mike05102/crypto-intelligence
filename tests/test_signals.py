import unittest

from ci.signals import annotate_btc_regime, close_prices, daily_events, evaluate, observed_return, recovery_regimes, wilson


class Signals(unittest.TestCase):
    def test_volume_requires_complete_history(self):
        rows = [dict(end=(index + 1) * 86400, close=100, volume=10) for index in range(21)]
        rows[-1] = dict(rows[-1], volume=20)
        self.assertEqual([row['id'] for row in daily_events('BTC', rows)], ['CI-S01'])
        self.assertEqual(daily_events('BTC', rows[:10] + rows[11:]), [])

    def test_coverage_distinguishes_observation_no_detection_and_missing_series(self):
        from ci.signals import analyze

        days = [dict(end=index * 86400, close=100, volume=None) for index in range(1, 32)]
        market = dict(history={'BTC': dict(rows=days, source_url='https://example.invalid/close',
                                           retrieved_at='2026-12-04T00:00:00Z')},
                      built_at='2026-12-04T00:00:00Z', spreads=dict(events=[]), sources={})
        report = analyze(market)['coverage']
        self.assertEqual(report['CI-S01'], {})
        self.assertEqual(report['CI-S06']['BTC']['checks'], 1)
        self.assertFalse(report['CI-S06']['BTC']['matched'])
        self.assertIsNone(report['CI-S06']['BTC']['last_detection'])
        self.assertEqual(report['CI-S06']['BTC']['performance_24h']['count'], 0)

    def test_exact_exit_and_benchmark(self):
        rows = [dict(end=86400, close=100), dict(end=172800, close=100), dict(end=259200, close=110)]
        event = dict(id='CI-S01', symbol='BTC', time=86400)
        results = evaluate([event], {'BTC': {'rows': rows}})['CI-S01']
        self.assertEqual([row['count'] for row in results], [0, 0, 1, 0, 0, 0])
        self.assertAlmostEqual(results[2]['mean'], .1)
        self.assertEqual(results[2]['btc_mean_difference'], 0)
        self.assertIsNone(results[2]['net'])
        self.assertAlmostEqual(results[2]['net_scenario'], .095)
        self.assertIsNone(results[0]['net_scenario'])
        self.assertIsNone(wilson(0, 0))

    def test_event_outcome_matches_summary_without_filling_gaps(self):
        rows = [dict(end=i * 86400, close=100 + i) for i in (1, 2, 3, 5)]
        event = dict(id='CI-S06', symbol='ETH', time=86400)
        histories = {'ETH': {'rows': rows}}
        prices = close_prices(histories)
        result = observed_return(event, 24, prices)
        self.assertEqual((result['start'], result['end']), (172800, 259200))
        self.assertEqual(result['change'], evaluate([event], histories)['CI-S06'][2]['mean'])
        self.assertIsNone(observed_return(event, 1, prices))
        self.assertIsNone(observed_return(event, 72, prices))

    def test_alias_events_share_nonoverlapping_windows_on_the_same_instrument(self):
        day = 86400
        history = {'TON': {'rows': [dict(end=day * i, close=100 * i) for i in (2, 3, 4)]}}
        first = dict(id='CI-S01', symbol='GRAM', price_symbol='TON', time=day, entry=2 * day)
        later = dict(first, symbol='TON', time=day + 60)
        result = evaluate([later, first], history, horizons=(24,))['CI-S01'][0]
        self.assertEqual(result['count'], 1)
        self.assertAlmostEqual(result['mean'], .5)

    def test_recovery_regime_freezes_prior_btc_trend_and_preserves_losses(self):
        day = 86400
        event = dict(id='CI-S06', symbol='ETH', time=8 * day, values={})
        btc = {i * day: 100 + i for i in range(1, 11)}
        btc[9 * day] = 70
        annotate_btc_regime([event], {'BTC': btc})
        self.assertGreater(event['values']['btc_7d'], 0)
        history = {'ETH': {'rows': [dict(end=9 * day, close=100), dict(end=10 * day, close=98)]}}
        results = recovery_regimes([event], history)
        self.assertEqual(results['positive']['count'], 1)
        self.assertEqual(results['nonpositive']['count'], 0)
        self.assertLess(results['positive']['net'], results['positive']['mean'])
        self.assertEqual(recovery_regimes([event], history, before_exit=10 * day)['all']['count'], 0)

    def test_pool_detection_is_available_only_after_a_complete_published_window(self):
        from datetime import datetime, timezone

        from ci.signals import pool_volume

        def iso(epoch):
            return datetime.fromtimestamp(epoch, timezone.utc).isoformat()

        day = 86400
        rows = [dict(end=i * day, close=100, volume=10, swaps=10,
                     published_at=iso(i * day + 3600), retrieved_at=iso(i * day + 3610),
                     partitions=['https://example.invalid/date']) for i in range(1, 22)]
        rows[-1]['volume'] = 30
        panel = dict(symbol='GRAM', price_symbol='TON', source_url='https://example.invalid/rules', venue='Test', rows=rows)
        count, events = pool_volume(panel, iso(22 * day))
        self.assertEqual(count, 1)
        self.assertEqual(events[0]['time'], 21 * day + 3600)
        self.assertEqual(events[0]['entry'], 22 * day)
        self.assertEqual(events[0]['symbol'], 'GRAM')
        self.assertEqual(events[0]['price_symbol'], 'TON')
        prices = {'TON': {22 * day: 1, 23 * day: 1.1}, 'GRAM': {22 * day: 1, 23 * day: 5}}
        self.assertAlmostEqual(observed_return(events[0], 24, prices)['change'], .1)
        self.assertEqual(pool_volume(panel, iso(21 * day)), (0, []))
        self.assertEqual(pool_volume(dict(panel, rows=rows[:5] + rows[6:]), iso(22 * day)), (0, []))
