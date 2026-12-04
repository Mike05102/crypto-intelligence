"""Identified, multi-venue CoinSpectrum USD medians for verified asset identities."""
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
    'ZIL': 'zilliqa',

}


def collect(symbols, now):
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
    eligible = set(IDENTITIES) & symbols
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
