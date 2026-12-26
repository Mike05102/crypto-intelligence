"""Identified, multi-venue CoinSpectrum USD medians for verified asset identities."""
import json
from math import isfinite
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError, URLError

from ci.market import get, numeric
from ci.sources import SPECTRUM_ASSETS, SPECTRUM_LIVE

VOLUME_RECORDING_START = date(2026, 10, 26)
APPROVED_SLUG_ALIASES = {'CYBER': {'cyberconnect'}}

IDENTITIES = {
    'A': 'vaulta', 'ASTR': 'astar', 'BERA': 'berachain', 'BOBA': 'boba', 'BORA': 'bora',
    'BSV': 'bsv', 'CRTS': 'crts', 'ELF': 'aelf', 'FLR': 'flare', 'GIGGLE': 'giggle-fund', 'GRAM': 'gram',
    'GMT': 'stepn', 'IOST': 'iostoken', 'IOTX': 'iotex', 'LSK': 'lisk', 'OAS': 'oas', 'SHX': 'stronghold-token',
    'OMG': 'omg', 'QTUM': 'qtum', 'TRB': 'tellor', 'WILD': 'wild', 'XDC': 'xdc', 'XYM': 'xym',
    'ADA': 'cardano', 'ALGO': 'algorand', 'APE': 'apecoin', 'APT': 'aptos', 'ARB': 'arbitrum',
    'ATOM': 'cosmos', 'AVAX': 'avalanche', 'AXS': 'axie-infinity', 'BAT': 'basic-attention-token',
    'BCH': 'bitcoin-cash', 'BNB': 'bnb', 'CHZ': 'chiliz', 'CYBER': 'cyber', 'DOGE': 'dogecoin',
    'DOT': 'polkadot', 'ENJ': 'enjincoin', 'ETC': 'ethereum-classic', 'ETH': 'ethereum',
    'FET': 'fetch-ai', 'FIL': 'filecoin', 'GALA': 'gala', 'GRT': 'the-graph', 'HBAR': 'hedera',
    'IMX': 'immutable-x', 'JASMY': 'jasmycoin', 'KAIA': 'kaia', 'LINK': 'chainlink',
    'LPT': 'livepeer', 'LTC': 'litecoin', 'MANA': 'decentraland', 'MNT': 'mantle', 'NEAR': 'near',
    'NEO': 'neo', 'NIGHT': 'midnight-3', 'OKB': 'okb', 'ONT': 'ontology', 'OP': 'optimism',
    'PEPE': 'pepe', 'POL': 'polygon-ecosystem-token', 'RENDER': 'render-token', 'SAND': 'the-sandbox',
    'SEI': 'sei', 'SKY': 'sky', 'SUI': 'sui', 'THETA': 'theta', 'TRUMP': 'official-trump',
    'TRX': 'tron', 'WBTC': 'wrapped-bitcoin', 'XLM': 'stellar', 'XRP': 'xrp', 'XTZ': 'tezos',
    'ZIL': 'zilliqa', 'BTC': 'bitcoin', 'CC': 'canton', 'DAI': 'dai', 'DEP': 'deapcoin',
    'MASK': 'mask-network', 'MEME': 'memecoin-2', 'NEIRO': 'neiro-3', 'SHIB': 'shiba-inu',
    'SOL': 'solana', 'SVL': 'svl', 'TAO': 'bittensor', 'UPC': 'upc', 'XEM': 'nem',
}



def observation_time(document, now, max_age):
    observed = datetime.fromisoformat(document['generated_at'].replace('Z', '+00:00'))
    if observed.tzinfo is None:
        raise ValueError('Missing publication timezone')
    observed = observed.astimezone(timezone.utc)
    age = (now - observed).total_seconds()
    status = 'fresh' if -15 <= age <= max_age else 'stale' if age > max_age else 'invalid_time'
    return observed.isoformat(), status


def venue_count(venues, declared):
    if (not isinstance(venues, list) or any(not isinstance(venue, str) or not venue for venue in venues)
            or type(declared) is not int or len(venues) != declared or len(set(venues)) != declared):
        raise ValueError('Invalid venue attribution')
    return declared


def candidate_quote(price, venues, count, when, retrieved, source):
    try:
        verified = venue_count(venues, count)
        amount = numeric(price, price=True)
    except (ValueError, KeyError, TypeError):
        return None, 'invalid_observation', None
    if verified < 2:
        return None, 'insufficient_markets', verified
    return dict(amount_usd=amount, time=when, retrieved_at=retrieved,
                venues=verified, source_url=source), 'observed', verified


def fetch_feed(url, ttl, now, max_age, field, shape, *, license_required=False, clock=None):
    try:
        body, retrieved = get(url, ttl)
        document = json.loads(body)
        if not isinstance(document[field], shape):
            raise ValueError('Unexpected feed shape')
        # The provider can publish while the catalog or this request is in
        # flight. Evaluate freshness at response completion, not collection
        # start, while retaining the independently recorded retrieval clock.
        completed = (clock or (lambda: datetime.now(timezone.utc)))()
        obtained = datetime.fromisoformat(retrieved.replace('Z', '+00:00'))
        if completed.tzinfo is None or obtained.tzinfo is None or completed < now or obtained > completed:
            raise ValueError('Invalid retrieval clock')
        when, status = observation_time(document, completed, max_age)
        observed = datetime.fromisoformat(when)
        # The HTTP receipt has whole-second precision; permit subsecond
        # truncation only, never a genuinely future publisher timestamp.
        if observed > obtained + timedelta(seconds=1):
            status = 'invalid_time'
        if license_required and 'CC BY 4.0' not in document.get('attribution', ''):
            status = 'license_unverified'
        return document[field], dict(state=status, observed_at=when, retrieved_at=retrieved, source_url=url)
    except HTTPError as error:
        state = 'rate_limited' if error.code == 429 else 'transport_error'
    except (URLError, TimeoutError):
        state = 'transport_error'
    except (AttributeError, ValueError, KeyError, TypeError):
        state = 'invalid_response'
    return None, dict(state=state, source_url=url)


def live_observation(row, feed):
    if row is None:
        return None, 'not_published', None
    if not isinstance(row, dict):
        return None, 'invalid_observation', None
    if row.get('method') != 'median':
        state = 'insufficient_markets' if row.get('method') == 'single' else 'nonqualifying_method'
        return None, state, row.get('venue_count')
    return candidate_quote(row.get('price_usd'), row.get('sources_consulted'), row.get('venue_count'),
                           feed['observed_at'], feed['retrieved_at'], SPECTRUM_LIVE)


def snapshot_observation(entry, feed):
    source = entry.get('price_source')
    if not isinstance(source, dict):
        return None, 'invalid_observation', None
    if entry.get('stale_since'):
        return None, 'publisher_stale', None
    if source.get('method') != 'exchange' or source.get('aggregation') != 'median':
        state = 'insufficient_markets' if source.get('aggregation') == 'single' else 'nonqualifying_method'
        return None, state, source.get('count')
    return candidate_quote(entry.get('price_usd'), source.get('confirmed_by'), source.get('count'),
                           feed['observed_at'], feed['retrieved_at'], SPECTRUM_ASSETS)


def matches_catalog_anchor(row, canonical, matches, catalog, symbol):
    # CoinSpectrum's change_rule explicitly identifies the slug owning a live
    # ticker row. For collisions require that exact reviewed identity, a
    # unique matching non-stale six-hour anchor, and qualifying independent
    # catalog median. Historical native BTC rows without slug retain their
    # prior, documented unique-anchor rule; a conflicting slug never passes.
    if not isinstance(row,dict) or canonical.get('stale_since'):
        return False
    anchor=row.get('snapshot_usd')
    if (type(anchor) not in (int,float) or not isfinite(anchor) or anchor<=0
            or anchor!=canonical.get('price_usd')
            or sum(entry.get('price_usd')==anchor for entry in matches)!=1):
        return False
    if 'slug' not in row and symbol=='BTC':
        return True
    return row.get('slug')==canonical.get('slug') and snapshot_observation(canonical,catalog)[0] is not None


def price_context(row, quote, canonical_slug):
    """Same-provider prior median; never used for the primary price ranking."""
    if row.get('slug') != canonical_slug:
        return None
    try:
        before=datetime.fromisoformat(row['price_24h_ago_at'].replace('Z','+00:00'))
        observed=datetime.fromisoformat(quote['time'])
        prior=numeric(row['price_usd_24h_ago'],price=True)
        declared=row['change_pct_24h']
        if (type(declared) not in (float,int) or not isfinite(declared)
                or not timedelta(hours=23)<=observed-before<=timedelta(hours=24)):
            return None
        actual=quote['amount_usd']/prior-1
        if not isfinite(actual) or abs(100*actual-declared)>.005001:
            return None
        return dict(prior_usd=prior,prior_at=before.isoformat(),reported_change_pct=declared,
                    change=actual,slug=canonical_slug)
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
        return None


def turnover_observation(row, quote, canonical_slug=None):
    volume = row.get('volume_usd_24h')
    if quote['venues'] < 3:
        return None, 'insufficient_markets'
    if volume is None:
        return None, 'not_published'
    try:
        result = dict(quote, volume_usd_24h=numeric(volume, price=True))
    except (TypeError, ValueError):
        return None, 'invalid_observation'
    # Earlier baseline days include seeded data from a third party.
    if (quote['time'][:10] >= (VOLUME_RECORDING_START + timedelta(days=30)).isoformat()
            and row.get('volume_days') == 30 and row.get('volume_usd_30d') is not None):
        try:
            median = numeric(row['volume_usd_30d'], price=True)
        except (TypeError, ValueError):
            pass
        else:
            result.update(volume_median_usd_30d=median, volume_median_days=30)
    if canonical_slug and (context:=price_context(row,quote,canonical_slug)):
        result['price_context']=context
    return result, 'observed'


def select_observations(assets, live, symbols, feeds):
    catalog, prices = feeds['catalog'], feeds['live']
    catalog_status, live_status = catalog['state'], prices['state']
    known = {symbol: [] for symbol in symbols}
    for entry in assets or ():
        if isinstance(entry, dict) and isinstance(entry.get('symbol'), str) and entry['symbol'] in known:
            known[entry['symbol']].append(entry)
    quotes, volume, audit = {}, {}, {}
    for symbol, matches in sorted(known.items()):
        allowed = {IDENTITIES[symbol], *APPROVED_SLUG_ALIASES.get(symbol, ())} if symbol in IDENTITIES else set()
        canonical = [entry for entry in matches if entry.get('slug') in allowed]
        live_check, snapshot_check = live_status, catalog_status
        price = traded = None
        live_markets = snapshot_markets = None
        if catalog_status != 'fresh':
            live_check = 'catalog_unavailable'
        elif not allowed or (matches and len(canonical) != 1):
            live_check = snapshot_check = 'identity_unverified'
        elif not matches:
            live_check = snapshot_check = 'not_listed'
        else:
            if live_status == 'fresh':
                live_row = live.get(symbol)
                # A publisher-declared conflicting slug is never the asset,
                # even when only one catalog candidate happens to be present.
                declared = live_row.get('slug') if isinstance(live_row,dict) else None
                if declared is not None and declared != canonical[0].get('slug'):
                    live_check = 'ticker_collision'
                elif len(matches)==1 or matches_catalog_anchor(live_row,canonical[0],matches,catalog,symbol):
                    price, live_check, live_markets=live_observation(live_row,prices)
                else:
                    live_check='ticker_collision'
            fallback, snapshot_check, snapshot_markets = snapshot_observation(canonical[0], catalog)
        volume_status = live_check
        selected_price = 'unavailable'
        if price:
            quotes[symbol] = price
            selected_price = 'live'
            traded, volume_status = turnover_observation(live[symbol], price, canonical[0]['slug'])
        elif snapshot_check == 'observed':
            quotes[symbol] = fallback
            selected_price = 'snapshot'
        if traded:
            volume[symbol] = traded
        audit[symbol] = dict(price=selected_price, live=live_check, snapshot=snapshot_check, turnover=volume_status)
        if isinstance(live_markets, int):
            audit[symbol]['live_markets'] = live_markets
        if isinstance(snapshot_markets, int):
            audit[symbol]['snapshot_markets'] = snapshot_markets
    return quotes, volume, audit


def collect(symbols, now):
    assets, catalog = fetch_feed(SPECTRUM_ASSETS, 3600, now, 86400, 'assets', list)
    live, live_feed = fetch_feed(SPECTRUM_LIVE, 300, now, 900, 'assets', dict, license_required=True)
    feeds = dict(catalog=catalog, live=live_feed)
    quotes, volume, coverage = select_observations(assets, live, symbols, feeds)
    return quotes, volume, dict(feeds=feeds, by_asset=coverage)
