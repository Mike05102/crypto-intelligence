import unittest
from datetime import datetime, timezone

from ci.sources import SPECTRUM_ASSETS, SPECTRUM_LIVE
from ci.spectrum import parse


class CoinSpectrum(unittest.TestCase):
    def test_collision_uses_named_slug_median_instead_of_shared_live_ticker(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        at = now.isoformat()
        providers = ['Alpha', 'Beta', 'Gamma']
        asset_source = {'method': 'exchange', 'aggregation': 'median', 'confirmed_by': providers, 'count': 3}
        documents = {'generated_at': at, 'assets': [
            dict(symbol='BTC', slug='bitcoin', price_usd=100, price_source=asset_source),
            dict(symbol='BTC', slug='wrapped-other', price_usd=50, price_source=asset_source),
            dict(symbol='ETH', slug='ethereum', price_usd=25, price_source={'method': 'snapshot'}),
        ]}
        market = {'method': 'median', 'price_usd': 50, 'sources_consulted': providers, 'venue_count': 3,
                  'volume_usd_24h': 8}
        live = {'generated_at': at, 'assets': {'BTC': market, 'ETH': market}}
        prices, volumes, coverage = parse(documents, live, {'BTC', 'ETH', 'JOC'}, now, at, at)
        self.assertEqual(prices['BTC']['amount_usd'], 100)
        self.assertEqual(prices['BTC']['source_url'], SPECTRUM_ASSETS)
        self.assertNotIn('BTC', volumes)
        self.assertEqual(volumes['ETH']['source_url'], SPECTRUM_LIVE)
        self.assertEqual(coverage, {'BTC': 'snapshot', 'ETH': 'live', 'JOC': 'identity_unverified'})

    def test_upstream_and_single_market_values_are_excluded(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        at = now.isoformat()
        assets = {'generated_at': at, 'assets': [dict(symbol='ETH', slug='ethereum', price_usd=50,
                                                       price_source={'method': 'snapshot'})]}
        live = {'generated_at': at, 'assets': {'ETH': {'method': 'single', 'price_usd': 50}}}
        self.assertEqual(parse(assets, live, {'ETH'}, now, at, at), ({}, {}, {'ETH': 'no_median'}))


    def test_turnover_baseline_excludes_seeded_or_incomplete_windows(self):
        providers = ['Alpha', 'Beta', 'Gamma']
        for day, volume_days, expected in [(24, 30, None), (25, 29, None), (25, 30, 40)]:
            with self.subTest(day=day, volume_days=volume_days):
                now = datetime(2026, 11, day, tzinfo=timezone.utc)
                at = now.isoformat()
                assets = dict(generated_at=at, assets=[dict(symbol='ETH', slug='ethereum')])
                row = dict(method='median', price_usd=10, sources_consulted=providers, venue_count=3,
                           volume_usd_24h=50, volume_days=volume_days, volume_usd_30d=40)
                live = dict(generated_at=at, assets={'ETH': row})
                _, turnover, _ = parse(assets, live, {'ETH'}, now, at, at)
                self.assertEqual(turnover['ETH'].get('volume_median_usd_30d'), expected)
