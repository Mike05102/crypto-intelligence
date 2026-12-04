import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from ci.keyhole import DAY, SPEC, collect, parse
from ci.sources import KEYHOLE


class DailyIndexTests(unittest.TestCase):
    def test_chain_activity_uses_two_series_from_the_same_chain(self):
        now = datetime(2026, 12, 3, tzinfo=timezone.utc)
        metric_by_url = {url: metric for metric, url in KEYHOLE.items()}

        def get(url, ttl):
            metric = metric_by_url[url]
            if metric not in {'bch.ActiveAddresses', 'bch.TransactionCount', 'bch.FeesTotal', 'ltc.ActiveAddresses'}:
                raise ValueError('Series unavailable')
            unit, source = SPEC[metric]
            start = int(now.timestamp()) - 31 * DAY
            sample = dict(interval='24h', metric=dict(id=metric, unit=unit, method=dict(
                sourceName=source, timestampConvention='utc_period_start_exclusive_end')),
                reduction=dict(method='exact'), points=[
                    dict(t=start + index * DAY, v=200 if index == 30 else 100, finality='final')
                    for index in range(31)
                ])
            return json.dumps(sample), now.isoformat()

        with patch('ci.keyhole.get', side_effect=get):
            _, inputs, networks, *_ = collect(now, {'BCH', 'LTC'})
        observed, = inputs
        self.assertEqual(observed['symbol'], 'BCH')
        self.assertEqual(set(networks), {'BCH'})
        self.assertEqual(networks['BCH']['latest_ratios'], {'transactions': 2.0, 'active_addresses': 2.0})
        self.assertEqual(networks['BCH']['daily_fees']['end'], now.isoformat())
        self.assertEqual(networks['BCH']['daily_fees']['amount'], 200)
        self.assertEqual(networks['BCH']['daily_fees']['currency'], 'BCH')

    def test_accepts_only_exact_completed_days(self):
        sample = dict(interval='24h', metric=dict(id='eth.PriceUSD', unit='USD/ETH', method=dict(
            sourceName='CryptoKeyhole price index', timestampConvention='utc_period_start_exclusive_end')),
            reduction=dict(method='exact'), points=[
                dict(t=DAY, v='42.5', finality='final'),
                dict(t=DAY*2, v='43', finality='partial'),
                dict(t=DAY*3, v='43.1', finality='final'),
            ])
        self.assertEqual(parse(json.dumps(sample), 'eth.PriceUSD', DAY*3), {DAY*2: 42.5})
        sample['reduction']['method'] = 'downsampled'
        with self.assertRaises(ValueError):
            parse(json.dumps(sample), 'eth.PriceUSD', DAY*3)

    def test_accepts_only_canonical_final_bitcoin_activity(self):
        metric = 'addresses.ActiveCount'
        sample = dict(interval='24h', metric=dict(id=metric, unit='addresses', method=dict(
            id='ckh-native-v1:' + metric, sourceName='Bitcoin Core mainnet, locally validated')),
            reduction=dict(method='exact'), points=[
                dict(t=DAY, v='32', finality='final'), dict(t=2*DAY, v='16', finality='partial')
            ])
        self.assertEqual(parse(json.dumps(sample), metric, 3*DAY), {2*DAY: 32})
        sample['metric']['method']['id'] = 'unexpected-method'
        with self.assertRaises(ValueError):
            parse(json.dumps(sample), metric, 3*DAY)


    def test_excludes_pre_migration_index_history(self):
        start = int(datetime(2025, 7, 11, tzinfo=timezone.utc).timestamp())
        sample = dict(interval='24h', metric=dict(id='sky.PriceUSD', unit='USD/SKY', method=dict(
            sourceName='CryptoKeyhole price index', timestampConvention='utc_period_start_exclusive_end')),
            reduction=dict(method='exact'), points=[
                dict(t=start-DAY, v='0.01', finality='final'),
                dict(t=start, v='0.02', finality='final'),
            ])
        self.assertEqual(parse(json.dumps(sample), 'sky.PriceUSD', start+DAY), {start+DAY: 0.02})

    def test_supply_retains_scope_and_rejects_unexpected_upstream(self):
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        metrics = {url: metric for metric, url in KEYHOLE.items()}

        def get(url, ttl):
            metric = metrics[url]
            if metric not in {'link.CirculatingSupply', 'bch.CirculatingSupply'}:
                raise ValueError('Series unavailable')
            unit, source = SPEC[metric]
            if unit == 'BCH':
                source = 'Unknown upstream'
            end = int(now.timestamp())
            document = dict(interval='24h', metric=dict(id=metric, unit=unit, method=dict(
                sourceName=source, timestampConvention='utc_period_start_exclusive_end')),
                reduction=dict(method='exact'), points=[
                    dict(t=end - DAY * 3, v=0, finality='final'),
                    dict(t=end - DAY * 2, v=25, finality='final'),
                    dict(t=end - DAY, v=27, finality='final'),
                ])
            return json.dumps(document), now.isoformat()

        with patch('ci.keyhole.get', side_effect=get):
            *_, supplies = collect(now, {'LINK', 'BCH', 'ADA'})
        self.assertEqual(set(supplies), {'LINK'})
        self.assertEqual(supplies['LINK']['scope'], 'token_ex_burn')
        self.assertEqual(supplies['LINK']['amount'], 27)
        self.assertEqual([row['close'] for row in supplies['LINK']['recent']], [25, 27])
