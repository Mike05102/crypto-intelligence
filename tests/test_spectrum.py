import unittest
from datetime import datetime, timedelta, timezone
import json
from unittest.mock import patch

from ci.sources import SPECTRUM_ASSETS, SPECTRUM_LIVE
from ci.spectrum import observation_time, select_observations, fetch_feed


def select(assets, live, symbols, now):
    at = now.isoformat()
    fresh = dict(state='fresh', observed_at=at, retrieved_at=at)
    return select_observations(assets['assets'], live['assets'], symbols, dict(catalog=fresh, live=fresh))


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
        prices, volumes, coverage = select(documents, live, {'BTC', 'ETH', 'JOC'}, now)
        self.assertEqual(prices['BTC']['amount_usd'], 100)
        self.assertEqual(prices['BTC']['source_url'], SPECTRUM_ASSETS)
        self.assertNotIn('BTC', volumes)
        self.assertEqual(volumes['ETH']['source_url'], SPECTRUM_LIVE)
        self.assertEqual(coverage['BTC']['price'], 'snapshot')
        self.assertEqual(coverage['BTC']['turnover'], 'ticker_collision')
        self.assertEqual(coverage['ETH']['price'], 'live')
        self.assertEqual(coverage['JOC']['live'], 'identity_unverified')

    def test_upstream_and_single_market_values_are_excluded(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        at = now.isoformat()
        assets = {'generated_at': at, 'assets': [dict(symbol='ETH', slug='ethereum', price_usd=50,
                                                       price_source={'method': 'snapshot'})]}
        live = {'generated_at': at, 'assets': {'ETH': {'method': 'single', 'price_usd': 50}}}
        prices, volumes, audit = select(assets, live, {'ETH'}, now)
        self.assertEqual((prices, volumes), ({}, {}))
        self.assertEqual(audit['ETH']['live'], 'insufficient_markets')
        self.assertEqual(audit['ETH']['snapshot'], 'nonqualifying_method')

    def test_bitcoin_live_requires_a_unique_native_anchor(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        venues = ['Alpha', 'Beta', 'Gamma']
        live = {'assets': {'BTC': dict(method='median', snapshot_usd=100, price_usd=95,
                                       sources_consulted=venues, venue_count=3, volume_usd_24h=12)}}
        for wrapped, accepted in [(50, True), (100, False)]:
            with self.subTest(wrapped=wrapped):
                assets = {'assets': [dict(symbol='BTC', slug='bitcoin', price_usd=100),
                                     dict(symbol='BTC', slug='mezo-wrapped-btc', price_usd=wrapped)]}
                prices, turnover, audit = select(assets, live, {'BTC'}, now)
                self.assertEqual('BTC' in turnover, accepted)
                if accepted:
                    self.assertEqual(prices['BTC']['amount_usd'], 95)
                else:
                    self.assertEqual(audit['BTC']['live'], 'ticker_collision')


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
                _, turnover, _ = select(assets, live, {'ETH'}, now)
                self.assertEqual(turnover['ETH'].get('volume_median_usd_30d'), expected)

    def test_verified_cyber_alias_and_third_market_requirement(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        assets = {'assets': [dict(symbol='CYBER', slug='cyberconnect')]}
        live = {'assets': {'CYBER': dict(method='median', price_usd=1, sources_consulted=['Alpha', 'Beta'],
                                         venue_count=2, volume_usd_24h=5)}}
        prices, volume, audit = select(assets, live, {'CYBER'}, now)
        self.assertEqual(prices['CYBER']['venues'], 2)
        self.assertEqual(volume, {})
        self.assertEqual(audit['CYBER']['turnover'], 'insufficient_markets')

    def test_feed_failure_and_stale_snapshot_stay_distinct(self):
        now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
        stale = observation_time({'generated_at': '2026-12-03T00:00:00Z'}, now, 86400)
        self.assertEqual(stale[1], 'stale')
        quotes, volumes, audit = select_observations(
            [dict(symbol='BTC', slug='bitcoin')], None, {'BTC'},
            {'catalog': {'state': 'stale'}, 'live': {'state': 'transport_error'}})
        self.assertEqual((quotes, volumes), ({}, {}))
        self.assertEqual(audit['BTC']['live'], 'catalog_unavailable')
        self.assertEqual(audit['BTC']['snapshot'], 'stale')

    def test_live_generated_during_fetch_is_fresh_after_response(self):
        start=datetime(2026,12,26,16,43,0,tzinfo=timezone.utc)
        end=start+timedelta(seconds=33)
        retrieved=(start+timedelta(seconds=32)).isoformat()
        document=dict(generated_at=(start+timedelta(seconds=23,microseconds=312000)).isoformat(),assets={'ETH':{'price_usd':100}},attribution='CC BY 4.0')
        with patch('ci.spectrum.get',return_value=(json.dumps(document),retrieved)):
            payload,feed=fetch_feed(SPECTRUM_LIVE,300,start,900,'assets',dict,license_required=True,clock=lambda:end)
        self.assertEqual(feed['state'],'fresh')
        self.assertEqual(feed['observed_at'],document['generated_at'])
        self.assertEqual(feed['retrieved_at'],retrieved)
        self.assertEqual(payload,document['assets'])

    def test_receipt_time_stale_and_license_checks_preserved(self):
        start=datetime(2026,12,26,16,43,0,tzinfo=timezone.utc)
        end=start+timedelta(seconds=33)
        for observed,received,attribution,expected in [
            (32.5,32,'CC BY 4.0','fresh'),
            (34,32,'CC BY 4.0','invalid_time'),
            (-1000,32,'CC BY 4.0','stale'),
            (23,34,'CC BY 4.0','invalid_response'),
            (23,32,'','license_unverified'),
        ]:
            with self.subTest(expected=expected,observed=observed):
                document=dict(generated_at=(start+timedelta(seconds=observed)).isoformat(),assets={},attribution=attribution)
                with patch('ci.spectrum.get',return_value=(json.dumps(document),(start+timedelta(seconds=received)).isoformat())):
                    _,feed=fetch_feed(SPECTRUM_LIVE,300,start,900,'assets',dict,license_required=True,clock=lambda:end)
                self.assertEqual(feed['state'],expected)

    def test_declared_ticker_owner_can_disambiguate_native_sol_only_with_unique_qualified_anchor(self):
        now=datetime(2026,12,27,3,tzinfo=timezone.utc)
        providers=['Alpha','Beta','Gamma']
        source=dict(method='exchange',aggregation='median',confirmed_by=providers,count=3)
        row=dict(symbol='SOL',slug='solana',price_usd=60,price_source=source)
        wrapped=dict(symbol='SOL',slug='wrapped-sol-sui',price_usd=59.9,price_source=source)
        live=dict(slug='solana',method='median',price_usd=61,snapshot_usd=60,sources_consulted=providers,venue_count=3,volume_usd_24h=100)
        for modified_row,modified_wrapped,modified_live,expected in [
            (row,wrapped,live,True),
            (row,dict(wrapped,price_usd=60),live,False),
            (row,wrapped,dict(live,slug='wrapped-sol-sui'),False),
            (row,wrapped,dict(live,snapshot_usd=59.9),False),
            (dict(row,price_source={'method':'snapshot'}),wrapped,live,False),
            (dict(row,stale_since='2026-12-26T00:00:00Z'),wrapped,live,False),
        ]:
            with self.subTest(expected=expected,modified_live=modified_live):
                p,v,a=select({'assets':[modified_row,modified_wrapped]},{'assets':{'SOL':modified_live}},{'SOL'},now)
                self.assertEqual('SOL' in v,expected)
                self.assertEqual(a['SOL']['price']=='live',expected)
        no_slug={k:v for k,v in live.items() if k!='slug'}
        self.assertEqual(select({'assets':[row,wrapped]},{'assets':{'SOL':no_slug}},{'SOL'},now)[1],{})

    def test_wrong_declared_slug_is_never_accepted_even_for_single_catalog_match(self):
        now=datetime(2026,12,27,3,tzinfo=timezone.utc)
        providers=['Alpha','Beta','Gamma']
        row=dict(symbol='MEME',slug='memecoin-2',price_usd=.001,price_source={'method':'exchange','aggregation':'median','confirmed_by':providers,'count':3})
        live=dict(slug='meme',method='median',price_usd=.001,snapshot_usd=.001,sources_consulted=providers,venue_count=3,volume_usd_24h=100)
        prices,volumes,a=select({'assets':[row]},{'assets':{'MEME':live}},{'MEME'},now)
        self.assertEqual(volumes,{})
        self.assertEqual(prices['MEME']['source_url'],SPECTRUM_ASSETS)
        self.assertEqual(a['MEME']['live'],'ticker_collision')
