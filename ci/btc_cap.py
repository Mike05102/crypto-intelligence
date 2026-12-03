"""Estimate Bitcoin capitalization with two licensed observations on the same UTC boundary."""
import json
from datetime import datetime, timezone
from urllib.error import URLError

from ci.market import get, numeric
from ci.sources import BTC_ISSUANCE, SOURCES

DAY = 86400


def issuance(body, cutoff):
    doc = json.loads(body)
    metric = doc['metric']
    if (doc['interval'] != '24h' or doc['reduction']['method'] != 'exact'
            or metric['id'] != 'ckh.CumulativeIssued' or metric['unit'] != 'BTC'
            or metric['method']['id'] != 'ckh-native-v1:ckh.CumulativeIssued'
            or metric['method']['sourceName'] != 'Bitcoin Core mainnet, locally validated'):
        raise ValueError('Unexpected issuance series')
    values = {}
    for row in doc['points']:
        start = row['t']
        if type(start) is not int or start % DAY:
            raise ValueError('Invalid UTC period start')
        end = start + DAY
        if row['finality'] != 'final' or end > cutoff:
            continue
        stock = numeric(row['v'], price=True)
        if end in values or stock > 21_000_000:
            raise ValueError('Invalid or duplicate issued stock')
        values[end] = stock
    return values


def collect(history, now):
    if not history or history['currency'] != 'USD':
        return None
    try:
        body, retrieved = get(BTC_ISSUANCE, 21600)
        supply = issuance(body, now.timestamp())
    except (ValueError, KeyError, TypeError, TimeoutError, URLError):
        return None
    recent = [dict(end=row['end'], amount_usd=row['close'] * supply[row['end']],
                   issued_btc=supply[row['end']], close_usd=row['close'])
              for row in history['rows'][-45:] if row['end'] in supply]
    if not recent:
        return None
    latest = recent[-1]
    return dict(symbol='BTC', estimated=True, time=datetime.fromtimestamp(latest['end'], timezone.utc).isoformat(),
                amount_usd=latest['amount_usd'], recent=recent, source_url=BTC_ISSUANCE,
                attribution=SOURCES[BTC_ISSUANCE]['attribution'], retrieved_at=retrieved,
                price_source=history['source_url'], price_retrieved_at=history['retrieved_at'])
