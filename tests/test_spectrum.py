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
