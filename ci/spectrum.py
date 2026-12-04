"""Identified, multi-venue CoinSpectrum USD medians for verified asset identities."""
import json
from collections import Counter
from datetime import date, datetime, timedelta
from urllib.error import URLError

from ci.market import get, numeric
from ci.sources import SPECTRUM_ASSETS, SPECTRUM_LIVE

VOLUME_RECORDING_START = date(2026, 10, 26)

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



def freshness(document, now):
    observed = datetime.fromisoformat(document['generated_at'].replace('Z', '+00:00'))
    if not -15 <= (now - observed).total_seconds() <= 86400:
        raise ValueError('Missing recent reference')
    return observed.isoformat()


def venue_count(venues, declared):
    if (not isinstance(venues, list) or any(not isinstance(venue, str) or not venue for venue in venues)
            or type(declared) is not int or len(venues) != declared or len(set(venues)) != declared
            or declared < 2):
        raise ValueError('Two independent venue labels are required')
    return declared


def quote(amount, when, retrieved, venues, source):
    return dict(amount_usd=numeric(amount, price=True), time=when, retrieved_at=retrieved,
                venues=venues, source_url=source)


def parse(assets, live, symbols, now, asset_retrieved, live_retrieved):
    asset_time = freshness(assets, now)
    live_time = freshness(live, now) if live else None
    entries = assets['assets']
    counts = Counter(row['symbol'] for row in entries)
    canonical = [row for row in entries if row['symbol'] in symbols
                 and row.get('slug') == IDENTITIES.get(row['symbol'])]
    canonical_counts = Counter(row['symbol'] for row in canonical)
    candidates = {row['symbol']: row for row in canonical if canonical_counts[row['symbol']] == 1}
    quotes, turnover = {}, {}
    for symbol, entry in candidates.items():
        if live and counts[symbol] == 1:
            try:
                row = live['assets'][symbol]
                if row['method'] == 'median':
                    venues = venue_count(row['sources_consulted'], row['venue_count'])
                    quotes[symbol] = quote(row['price_usd'], live_time, live_retrieved, venues, SPECTRUM_LIVE)
                    # Provider sums the in-band spot markets. Accept this only
                    # alongside a verified multi-venue median, never its snapshot fallback.
                    if venues >= 3 and row.get('volume_usd_24h') is not None:
                        volume = numeric(row['volume_usd_24h'], price=True)
                        turnover[symbol] = dict(quotes[symbol], volume_usd_24h=volume)
                        # The provider seeded early days with a third-party series.
                        # Keep only a complete window entirely after recording began.
                        if (live_time[:10] >= (VOLUME_RECORDING_START + timedelta(days=30)).isoformat()
                                and row.get('volume_days') == 30 and row.get('volume_usd_30d') is not None):
                            try:
                                median = numeric(row['volume_usd_30d'], price=True)
                            except (TypeError, ValueError):
                                pass
                            else:
                                turnover[symbol].update(volume_median_usd_30d=median, volume_median_days=30)
            except (ValueError, KeyError, TypeError):
                pass
        if symbol in quotes:
            continue
        try:
            source = entry['price_source']
            if source['method'] == 'exchange' and source['aggregation'] == 'median' and not entry.get('stale_since'):
                venues = venue_count(source['confirmed_by'], source['count'])
                quotes[symbol] = quote(entry['price_usd'], asset_time, asset_retrieved, venues, SPECTRUM_ASSETS)
        except (ValueError, KeyError, TypeError):
            continue
    audit = {symbol: ('live' if quotes[symbol]['source_url'] == SPECTRUM_LIVE else 'snapshot')
             if symbol in quotes else ('no_median' if symbol in candidates else 'identity_unverified') for symbol in sorted(symbols)}
    return quotes, turnover, audit


def collect(symbols, now):
    try:
        body, retrieved = get(SPECTRUM_ASSETS, 3600)
        assets = json.loads(body)
    except (ValueError, URLError, TimeoutError):
        return {}, {}, dict.fromkeys(sorted(symbols), 'feed_unavailable')
    try:
        body, fetched = get(SPECTRUM_LIVE, 300)
        live = json.loads(body)
        if 'CC BY 4.0' not in live['attribution']:
            live = None
        elif live:
            freshness(live, now)
    except (ValueError, TypeError, KeyError, URLError, TimeoutError):
        live, fetched = None, None
    try:
        return parse(assets, live, symbols, now, retrieved, fetched)
    except (ValueError, KeyError, TypeError):
        return {}, {}, dict.fromkeys(sorted(symbols), 'feed_unavailable')
