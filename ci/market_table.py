"""Licensed ticker snapshots with per-asset clocks and verified USD returns."""
import json
from collections import Counter
from datetime import datetime, timezone
from math import isclose, isfinite
from urllib.error import URLError

from ci.market import get, numeric
from ci.reference import quote_conversion
from ci.sources import MARKET_TICKERS
from ci.spectrum import IDENTITIES


SLUGS = dict(IDENTITIES, BNB='binancecoin', XRP='ripple', AVAX='avalanche-2',
             XDC='xdce-crowd-sale', BSV='bitcoin-cash-sv', THETA='theta-token')


def tickers(body, retrieved, rates):
    payload = json.loads(body)
    if payload['metadata']['error'] is not None or not isinstance(payload['data'], dict):
        raise ValueError('Unexpected market ticker response')
    rows = list(payload['data'].values())
    counts = Counter(row['symbol'] for row in rows if isinstance(row, dict) and isinstance(row.get('symbol'), str))
    cutoff = datetime.fromisoformat(retrieved)
    result = {}
    for key, row in payload['data'].items():
        if not isinstance(row, dict):
            continue
        symbol = row.get('symbol')
        if (not isinstance(symbol, str) or symbol not in SLUGS or counts[symbol] != 1 or row.get('website_slug') != SLUGS[symbol]
                or type(row.get('id')) is not int or str(row['id']) != key or type(row.get('last_updated')) is not int):
            continue
        try:
            observed = datetime.fromtimestamp(row['last_updated'], timezone.utc)
            if not 0 <= (cutoff - observed).total_seconds() <= 86400:
                continue
            usd = row['quotes']['USD']
            amount = numeric(usd['price'], price=True)
        except (ValueError, KeyError, TypeError, OSError, OverflowError):
            continue
        record = dict(time=observed.isoformat(), retrieved_at=retrieved, source_url=MARKET_TICKERS, amount_usd=amount)
        if isinstance(row.get('name'), str):
            record['name'] = row['name']
        if yen := quote_conversion(record, rates, None):
            record['value'] = yen['amount_jpy']
        change = usd.get('percentage_change_24h')
        if type(change) in (int, float) and isfinite(change) and change >= -100 and change == usd.get('percent_change_24h'):
            record['change_24h'] = change / 100
        try:
            capitalization = numeric(usd['market_cap'], price=True)
            circulating = numeric(row['circulating_supply'], price=True)
            if isclose(capitalization, circulating * amount, rel_tol=.02):
                record['cap_usd'] = capitalization
                record['reported_circulating'] = circulating
        except (ValueError, KeyError, TypeError):
            pass
        result[symbol] = record
    return result


def collect(previous, rates, cutoff):
    observations = dict(previous)
    try:
        body, retrieved = get(MARKET_TICKERS, 300)
        for symbol, record in tickers(body, retrieved, rates).items():
            if record['time'] >= observations.get(symbol, {}).get('time', ''):
                observations[symbol] = record
    except (URLError, TimeoutError, TypeError, ValueError, KeyError):
        pass
    return {symbol:record for symbol, record in observations.items() if record['time'] >= cutoff}
