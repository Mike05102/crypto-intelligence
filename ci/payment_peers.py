"""Align actual address observations with separately licensed same-day USD valuation."""
import json
from datetime import date, datetime, time, timedelta, timezone
from urllib.error import URLError

from ci.market import get
from ci.network_signals import timestamp
from ci.sources import SPECTRUM_ADDRESSES


CHAINS = dict(BTC='bitcoin', BCH='bitcoin-cash', LTC='litecoin', DOGE='dogecoin', DASH='dash',
              DGB='digibyte', VTC='vertcoin')
LOOKBACK_DAYS = 90
CAP_PEERS = {'BTC', 'BCH', 'LTC', 'DOGE', 'DASH'}


def parse(body, now):
    data = json.loads(body)
    if not data['source'].startswith('CoinSpectrum: distinct addresses'):
        raise ValueError('Unrecognized address-count methodology')
    first = (now - timedelta(days=LOOKBACK_DAYS)).date()
    series = {}
    for row in data['chains']:
        symbol = row['symbol']
        if symbol not in CHAINS or row['slug'] != CHAINS[symbol]:
            continue
        if symbol in series:
            raise ValueError('Duplicate address series')
        days = {}
        for month, record in row['months'].items():
            for raw_day, count in record['days'].items():
                day = date.fromisoformat(raw_day)
                end = datetime.combine(day + timedelta(days=1), time.min, timezone.utc)
                if not first <= day or end > now:
                    continue
                if raw_day[:7] != month or type(count) is not int or count <= 0 or raw_day in days:
                    raise ValueError('Invalid address count')
                days[raw_day] = count
        series[symbol] = days
    return series


def align(series, caps):
    cap_days = {symbol: {row['end']: row['amount_usd'] for row in cap['recent']}
                for symbol, cap in caps.items() if symbol in CAP_PEERS}
    days = {day for counts in series.values() for day in counts}
    if not days:
        return None

    def snapshot(day):
        end = datetime.combine(date.fromisoformat(day) + timedelta(days=1), time.min, timezone.utc)
        rows = []
        for symbol in CHAINS:
            addresses = series.get(symbol, {}).get(day)
            valuation = cap_days.get(symbol, {}).get(timestamp(end.isoformat()))
            rows.append(dict(symbol=symbol, addresses=addresses, cap_usd=valuation,
                             estimated=caps.get(symbol, {}).get('estimated', False),
                             cap_source=caps.get(symbol, {}).get('attribution') if valuation is not None else None))
        paired = sum(row['addresses'] is not None and row['cap_usd'] is not None for row in rows)
        return dict(day=day, end=end.isoformat(), paired=paired, rows=rows)

    panel = [snapshot(day) for day in sorted(days)]
    latest = max(panel, key=lambda row: (row['paired'], row['day']))
    coverage = {
        symbol: dict(address_days=sum(series.get(symbol, {}).get(day) is not None for day in days),
                     cap_days=len(cap_days.get(symbol, {})),
                     matched_days=sum(row['addresses'] is not None and row['cap_usd'] is not None
                                      for day in panel for row in day['rows'] if row['symbol'] == symbol))
        for symbol in CHAINS
    }
    return dict(latest, coverage=coverage, first_day=panel[0]['day'], last_day=panel[-1]['day'],
                bin_counts={count: sum(day['paired'] == count for day in panel) for count in range(len(CHAINS) + 1)},
                qualifying_days=sum(day['paired'] >= 6 for day in panel))



def collect(now, caps):
    try:
        body, retrieved = get(SPECTRUM_ADDRESSES, 21600)
        snapshot = align(parse(body, now), caps)
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return None
    if snapshot:
        snapshot.update(retrieved_at=retrieved, source_url=SPECTRUM_ADDRESSES)
    return snapshot
