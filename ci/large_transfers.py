"""Summarize licensed large on-chain transfer observations, without wallet attribution."""
import csv
from datetime import datetime, timedelta, timezone
from urllib.error import URLError

from ci.market import get, numeric
from ci.signals import DAY, OUTCOME_COST_SCENARIO, close_prices, observed_return, outcome_summary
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
STUDY_DAYS = 90


def price_follow_through(grouped, window, prices):
    directions = {}
    for day, symbol, kind in grouped:
        if kind in ('deposits', 'withdrawals') and window['from_day'] <= day.isoformat() <= window['through_day']:
            directions.setdefault((symbol, day), set()).add(kind)
    samples = {}
    for (symbol, day), kinds in sorted(directions.items()):
        kind = 'both' if len(kinds) == 2 else next(iter(kinds))
        rows = samples.setdefault(symbol, {}).setdefault(kind, [])
        start = int(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc).timestamp()) + DAY
        rows.append(observed_return({'symbol': symbol, 'entry': start, 'time': start - DAY}, 24, prices))
    return {symbol: {kind: dict(observed_days=len(rows), **outcome_summary([row for row in rows if row]))
                     for kind, rows in kinds.items()} for symbol, kinds in samples.items()}


def summarize(body, symbols, now, histories=None):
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
        if day < now.date() - timedelta(days=STUDY_DAYS + 2):
            continue
        symbol = row['asset']
        kind = KINDS.get(row['kind'])
        if symbol not in symbols or row['chain'] != ASSET_CHAINS.get(symbol) or not kind or not row['tx']:
            continue
        grouped.setdefault((day, symbol, kind), set()).add(row['tx'])
        if day >= now.date() - timedelta(days=32):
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
    report = dict(last_observed_at=latest.isoformat(), minimum_usd=MINIMUM_USD, windows=windows,
                  latest_by_asset={symbol: observed.isoformat() for symbol, observed in latest_by_asset.items()},
                  next_day_outcomes={})
    if histories is not None:
        prices = close_prices(histories)
        report['next_day_outcomes'] = price_follow_through(grouped, windows['30'], prices)
        end = latest.date()
        start = end - timedelta(days=STUDY_DAYS - 1)
        midpoint = start + timedelta(days=STUDY_DAYS // 2)
        periods = {}
        for label, first, last in (('all', start, end),
                                   ('earlier', start, midpoint - timedelta(days=1)),
                                   ('later', midpoint, end)):
            period = dict(from_day=first.isoformat(), through_day=last.isoformat())
            periods[label] = dict(period, outcomes=price_follow_through(grouped, period, prices))
        report['next_day_study'] = dict(lookback_days=STUDY_DAYS, periods=periods,
                                        outcome_cost_scenario=OUTCOME_COST_SCENARIO)
    return report


def collect(symbols, now, histories=None):
    try:
        body, retrieved = get(WHALE_ARCHIVE, 21600)
        if snapshot := summarize(body, symbols, now, histories):
            return dict(snapshot, source_url=WHALE_ARCHIVE, retrieved_at=retrieved)
    except (csv.Error, KeyError, TypeError, ValueError, URLError, TimeoutError):
        pass
    return None
