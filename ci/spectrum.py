"""Identified, multi-venue CoinSpectrum USD medians for assets without daily history."""
import json
from collections import Counter
from datetime import datetime
from urllib.error import URLError

from ci.market import get, numeric
from ci.sources import SPECTRUM_ASSETS, SPECTRUM_LIVE

IDENTITIES = {
    'A': 'vaulta', 'ASTR': 'astar', 'BERA': 'berachain', 'BOBA': 'boba', 'BORA': 'bora',
    'BSV': 'bsv', 'CRTS': 'crts', 'ELF': 'aelf', 'FLR': 'flare', 'GIGGLE': 'giggle-fund', 'GRAM': 'gram',
    'GMT': 'stepn', 'IOST': 'iostoken', 'IOTX': 'iotex', 'LSK': 'lisk', 'OAS': 'oas', 'SHX': 'stronghold-token',
    'OMG': 'omg', 'QTUM': 'qtum', 'TRB': 'tellor', 'WILD': 'wild', 'XDC': 'xdc', 'XYM': 'xym',
}


def collect(symbols, history, now):
    try:
        raw_assets, _ = get(SPECTRUM_ASSETS, 21600)
        raw_live, fetched = get(SPECTRUM_LIVE, 600)
        assets = json.loads(raw_assets)['assets']
        live = json.loads(raw_live)
        generated = datetime.fromisoformat(live['generated_at'].replace('Z', '+00:00'))
        if not -15 <= (now - generated).total_seconds() <= 86400:
            return {}
        if 'CC BY 4.0' not in live['attribution']:
            return {}
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return {}
    eligible = (set(IDENTITIES) & symbols) - history.keys()
    counts = Counter(row['symbol'] for row in assets)
    quotes = {}
    for row in assets:
        symbol = row.get('symbol')
        if symbol not in eligible or counts[symbol] != 1 or row.get('slug') != IDENTITIES[symbol]:
            continue
        try:
            quote = live['assets'][symbol]
            contributors = quote['sources_consulted']
            if (quote['method'] != 'median' or not isinstance(contributors, list)
                    or len(set(contributors)) != quote['venue_count'] or quote['venue_count'] < 3):
                continue
            quotes[symbol] = dict(amount_usd=numeric(quote['price_usd'], price=True),
                                  time=generated.isoformat(), retrieved_at=fetched,
                                  venues=quote['venue_count'], source_url=SPECTRUM_LIVE)
        except (ValueError, KeyError, TypeError):
            continue
    return quotes
