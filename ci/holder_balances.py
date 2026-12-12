"""Observe balances of the same BTC reserve addresses published in 2022."""
import json
from datetime import datetime, timezone
from urllib.error import URLError

from ci.keyhole import stamp
from ci.market import get, numeric
from ci.network_signals import DAY, timestamp
from ci.sources import BTC_PUBLISHED_BALANCES

METRIC = 'ckh.ProofOfReservesBTC'
COHORT = 'bitfinex_2022_disclosed_reserves'
FIRST_DAY = timestamp('2022-12-01T00:00:00+00:00')


def parse(body, retrieved):
    data = json.loads(body)
    metric = data['metric']
    method = metric['method']
    if (data['interval'] != '24h' or metric['id'] != METRIC or metric['unit'] != 'BTC' or
            method['id'] != f'ckh-btc-entity-flows-v2:{METRIC}' or
            method['timestampConvention'] != 'utc_period_start_exclusive_end' or
            data['reduction']['method'] != 'exact'):
        raise ValueError('Unexpected BTC reserve series')
    component, = [row for row in data['components'] if row['id'] == f'{METRIC}.7' and row['name'] == 'Bitfinex']
    balances = {}
    cutoff = timestamp(retrieved)
    for row in component['points']:
        day = row['t']
        if type(day) is not int or day % DAY:
            raise ValueError('Invalid BTC reserve date')
        end = day + DAY
        if day < FIRST_DAY or end > cutoff or row['finality'] != 'final' or row['v'] is None:
            continue
        if end in balances:
            raise ValueError('Duplicate BTC reserve observation')
        balances[end] = numeric(row['v'])
    return [dict(symbol='BTC', scope=COHORT, cohort_id=COHORT, classification_changed=False,
                 start=stamp(end - 7 * DAY), observed_at=stamp(end), retrieved_at=retrieved,
                 previous_balance=balances[end - 7 * DAY], current_balance=balance,
                 source_urls=[BTC_PUBLISHED_BALANCES]) for end,balance in sorted(balances.items())
            if all(day in balances for day in range(end - 7 * DAY, end, DAY)) and balances[end - 7 * DAY] > 0]


def collect(now):
    try:
        body, retrieved = get(BTC_PUBLISHED_BALANCES, 21600)
        samples = parse(body, retrieved)
    except (OSError, URLError, TimeoutError, ValueError, TypeError, KeyError):
        return dict(status='fetch_failed', samples=[])
    if not samples:
        return dict(status='insufficient_history', samples=[])
    fresh = timestamp(samples[-1]['observed_at']) >= now.timestamp() - 7 * DAY
    return dict(status='observed' if fresh else 'historical', samples=samples, scope=COHORT,
                retrieved_at=retrieved, source_url=BTC_PUBLISHED_BALANCES)
