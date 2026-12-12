"""Publish each chain's own activity, with acquisition-timed S03 checks."""
import json
from datetime import date, datetime, timedelta, timezone
from urllib.error import URLError

from ci.network_signals import DAY, timestamp, usage_ratios
from ci.sources import GROWTHEPIE

CHAINS = {
    'ethereum': ('ETH', 'Ethereum', '2015-07-30'),
    'arbitrum': ('ARB', 'Arbitrum One', '2023-03-24'),
    'optimism': ('OP', 'OP Mainnet', '2022-06-01'),
    'mantle': ('MNT', 'Mantle', '2023-07-18'),
    'polygon_pos': ('POL', 'Polygon PoS', '2024-09-05'),
}
FIELDS = {'daa': 'active_addresses', 'txcount': 'transactions'}


def parse(body, symbols, retrieved_at):
    document = json.loads(body)
    if not isinstance(document, list):
        raise ValueError('Expected growthepie daily rows')
    latest = datetime.fromisoformat(retrieved_at).astimezone(timezone.utc).date()
    cutoffs = {key: date.fromisoformat(chain[2]) for key, chain in CHAINS.items() if chain[0] in symbols}
    days = {key: {} for key in cutoffs}
    for row in document:
        key, metric = row['origin_key'], row['metric_key']
        if key not in days or metric not in FIELDS:
            continue
        day = date.fromisoformat(row['date'])
        if not cutoffs[key] <= day < latest:
            continue
        value = row['value']
        if type(value) not in (int, float) or not 0 <= value <= 10 ** 10 or int(value) != value:
            raise ValueError('Invalid daily chain count')
        field = FIELDS[metric]
        period = days[key].setdefault(day, {})
        if field in period:
            raise ValueError('Duplicate daily chain count')
        period[field] = int(value)
    return days


def collect(now, symbols):
    from ci.market import get

    try:
        body, retrieved_at = get(GROWTHEPIE, 3600)
        days = parse(body, symbols, retrieved_at)
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, OverflowError):
        return {}, []

    observed_chains = {}
    inputs = []
    for key, periods in days.items():
        symbol, chain, _ = CHAINS[key]
        rows = []
        for day, values in sorted(periods.items()):
            if len(values) == len(FIELDS):
                end = datetime.combine(day + timedelta(days=1), datetime.min.time(), timezone.utc)
                rows.append(dict(time=end.isoformat(), **values))
        if not rows:
            continue
        latest = rows[-1]
        end = timestamp(latest['time'])
        observed = dict(symbol=symbol, chain=chain, scope='chain_sender_transactions', latest=latest,
                        dates=len(rows), source_urls=[GROWTHEPIE], retrieved_at=retrieved_at,
                        stale=now.timestamp() - end > 3 * DAY,
                        daily=rows[-90:])
        observed_chains[symbol] = observed
        if observed['stale'] or len(rows) < 31:
            continue
        detection = dict(latest, symbol=symbol, observed_at=latest['time'], available_at=retrieved_at,
                         retrieved_at=retrieved_at, source_urls=[GROWTHEPIE], scope=observed['scope'],
                         baseline=rows[-31:-1])
        try:
            observed['latest_ratios'] = usage_ratios(detection, end)
        except ValueError:
            continue
        # The export lacks archived publication times. A past trigger can only
        # be used for returns after the job captured it, never on its UTC date.
        inputs.append(detection)
    return observed_chains, inputs
