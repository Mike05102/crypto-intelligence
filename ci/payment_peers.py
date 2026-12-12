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
                for symbol, cap in caps.items() if symbol in CHAINS}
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
    recent = next((row for row in reversed(panel) if row['paired']), latest)
    coverage = {
        symbol: dict(address_days=sum(series.get(symbol, {}).get(day) is not None for day in days),
                     cap_days=len(cap_days.get(symbol, {})),
                     matched_days=sum(row['addresses'] is not None and row['cap_usd'] is not None
                                      for day in panel for row in day['rows'] if row['symbol'] == symbol))
        for symbol in CHAINS
    }
    qualifying = [day for day in panel if sum(bool(row['addresses'] and row['cap_usd'] and not row['estimated'])
                                            for row in day['rows']) >= 6]
    return dict(latest, latest_aligned=recent, coverage=coverage, first_day=panel[0]['day'], last_day=panel[-1]['day'],
                bin_counts={count: sum(day['paired'] == count for day in panel) for count in range(len(CHAINS) + 1)},
                qualifying_days=len(qualifying), latest_qualifying=qualifying[-1] if qualifying else None)


def valuation_inputs(snapshot, caps, allowed_symbols):
    if not snapshot or not (day := snapshot.get('latest_qualifying')):
        return []
    # Estimated issued stock can be displayed with its label, but a detector
    # must match circulating-value measurements of the same scope.
    candidates = [row for row in day['rows'] if row['addresses'] and row['cap_usd'] and not row['estimated']]
    if len(candidates) < 6:
        return []
    sources = sorted({caps[row['symbol']]['source_url'] for row in candidates} | {SPECTRUM_ADDRESSES})
    known_at = max((snapshot['retrieved_at'], *(caps[row['symbol']]['retrieved_at'] for row in candidates)), key=timestamp)
    # No time-of-publication vintage was supplied. Use the actual receipt
    # time as availability and only let the forward ledger open an outcome.
    common = dict(category='payment_pow', usage_metric='distinct_native_chain_addresses',
                  currency='USD', time=day['end'])
    aligned = [dict(common, asset_id=CHAINS[row['symbol']], symbol=row['symbol'],
                    capitalization=row['cap_usd'], usage=row['addresses']) for row in candidates]
    return [dict(row, observed_at=day['end'], retrieved_at=known_at, available_at=known_at,
                 peers=[peer for peer in aligned if peer is not row], source_urls=sources)
            for row in aligned if row['symbol'] in allowed_symbols]


def collect(now, caps):
    try:
        body, retrieved = get(SPECTRUM_ADDRESSES, 21600)
        snapshot = align(parse(body, now), caps)
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return None
    if snapshot:
        snapshot.update(retrieved_at=retrieved, source_url=SPECTRUM_ADDRESSES)
    return snapshot
