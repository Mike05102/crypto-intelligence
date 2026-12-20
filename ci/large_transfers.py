"""Summarize licensed large on-chain transfer observations, without wallet attribution."""
import csv
from datetime import datetime, timedelta
from urllib.error import URLError

from ci.market import get, numeric
from ci.sources import WHALE_ARCHIVE

ASSET_CHAINS = {
    'BTC': 'bitcoin',
    **dict.fromkeys(('ETH', 'AXS', 'DAI', 'FET', 'GALA', 'GRT', 'IMX', 'LINK', 'MNT',
                    'PEPE', 'POL', 'SAND', 'SHIB', 'SKY', 'WBTC'), 'ethereum'),
}
KINDS = {'Exchange deposit': 'deposits', 'Exchange withdrawal': 'withdrawals',
         'Within an exchange': 'internal', 'Transfer': 'transfers',
         'Minted': 'minted', 'Burned': 'burned'}
MINIMUM_USD = 100_000_000


def summarize(body, symbols, now):
    rows = csv.DictReader(body.decode('utf-8-sig').splitlines())
    if rows.fieldnames != ['time_utc', 'chain', 'asset', 'amount', 'value_usd', 'kind',
                           'from', 'to', 'tx', 'block', 'position']:
        raise ValueError('Unrecognized whale archive')
    grouped = {}
    latest_by_asset = {}
    latest = None
    for row in rows:
        value = numeric(row['value_usd'])
        if value < MINIMUM_USD:
            raise ValueError('Observation outside the licensed free scope')
        observed = datetime.fromisoformat(row['time_utc'].replace('Z', '+00:00'))
        day = observed.date()
        if day >= now.date():
            continue
        latest = observed if latest is None else max(latest, observed)
        if day < now.date() - timedelta(days=32):
            continue
        symbol = row['asset']
        kind = KINDS.get(row['kind'])
        if symbol not in symbols or row['chain'] != ASSET_CHAINS.get(symbol) or not kind or not row['tx']:
            continue
        grouped.setdefault((day, symbol, kind), set()).add(row['tx'])
        latest_by_asset[symbol] = max(latest_by_asset.get(symbol, observed), observed)
    if latest is None or latest.date() < now.date() - timedelta(days=3):
        return None
    windows = {}
    for label, days, lag in (('7', 7, 0), ('previous_7', 7, 7), ('30', 30, 0)):
        end = latest.date() - timedelta(days=lag)
        start = end - timedelta(days=days - 1)
        aggregates = {}
        for (day, symbol, kind), transactions in grouped.items():
            if start <= day <= end:
                totals = aggregates.setdefault(symbol, {})
                totals[kind] = totals.get(kind, 0) + len(transactions)
        windows[label] = dict(from_day=start.isoformat(), through_day=end.isoformat(), assets=aggregates)
    return dict(last_observed_at=latest.isoformat(), minimum_usd=MINIMUM_USD, windows=windows,
                latest_by_asset={symbol: observed.isoformat() for symbol, observed in latest_by_asset.items()})


def collect(symbols, now):
    try:
        body, retrieved = get(WHALE_ARCHIVE, 21600)
        if snapshot := summarize(body, symbols, now):
            return dict(snapshot, source_url=WHALE_ARCHIVE, retrieved_at=retrieved)
    except (csv.Error, KeyError, TypeError, ValueError, URLError, TimeoutError):
        pass
    return None
