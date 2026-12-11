"""Estimate Bitcoin capitalization with two licensed observations on the same UTC boundary."""
import json
from datetime import datetime, timezone
from math import isclose
from urllib.error import URLError

from ci.market import get, numeric
from ci.sources import BTC_BOUNDARY_QUOTE_TERMS, BTC_DAILY_VALUE, BTC_ISSUANCE, SOURCES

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


def boundary_values(body, supply, cutoff):
    document = json.loads(body)
    metric = document['metric']
    method = metric['method']
    if (document['interval'] != '24h' or document['reduction']['method'] != 'exact'
            or metric['id'] != 'ckh.DailyIssuedSupplyMarketValueUSD' or metric['unit'] != 'USD'
            or method['id'] != 'ckh-daily-capitalization-priced-prefix-v1:ckh.DailyIssuedSupplyMarketValueUSD'
            or not any(source['source_id'] == 'alternative-ticker' and source['source_url'] == BTC_BOUNDARY_QUOTE_TERMS
                       and source['commercial_use_admitted'] is True for source in method['priceSources'])):
        raise ValueError('Unexpected market valuation method')
    values = {}
    for row in document['points']:
        start = row['t']
        if type(start) is not int or start % DAY:
            raise ValueError('Invalid valuation day')
        end = start + DAY
        if row['finality'] != 'final' or not cutoff - 90 * DAY < end <= cutoff or end not in supply:
            continue
        price = row.get('inputSourceQuality', {}).get('b', {})
        observed = price.get('source_observed_at')
        if (price.get('observed') is not True or price.get('source_id') != 'alternative-ticker'
                or price.get('source_kind') != 'prospective_sampled_quote' or price.get('price_boundary') != end
                or price.get('native_finality') != 'final' or price.get('price_finality') != 'final'
                or type(observed) is not int or not end - 900 <= observed <= end):
            continue
        close = numeric(price['value_exact'], price=True)
        amount = numeric(row['v'], price=True)
        if end in values or not isclose(amount, supply[end] * close, rel_tol=1e-10):
            raise ValueError('Duplicate valuation or issued supply did not reconcile')
        values[end] = dict(end=end, amount_usd=amount, issued_btc=supply[end], close_usd=close,
                           price_observed_at=observed)
    return [values[end] for end in sorted(values)]


def collect(history, now, *, supplies=None):
    try:
        body, retrieved = get(BTC_ISSUANCE, 21600)
        supply = issuance(body, now.timestamp())
    except (ValueError, KeyError, TypeError, TimeoutError, URLError):
        return None
    if supplies is not None and supply:
        rows = sorted(supply.items())[-90:]
        end, value = rows[-1]
        supplies['BTC'] = dict(symbol='BTC', scope='issued_pow',
                               time=datetime.fromtimestamp(end, timezone.utc).isoformat(), amount=value,
                               source_url=BTC_ISSUANCE, attribution=SOURCES[BTC_ISSUANCE]['attribution'],
                               retrieved_at=retrieved,
                               recent=[dict(end=day, close=amount) for day, amount in rows])
    history = history if history and history['currency'] == 'USD' else None
    fitted = [dict(end=row['end'], amount_usd=row['close'] * supply[row['end']],
                   issued_btc=supply[row['end']], close_usd=row['close'])
              for row in (history['rows'][-90:] if history else []) if row['end'] in supply]
    try:
        body, receipt = get(BTC_DAILY_VALUE, 21600)
        sampled = boundary_values(body, supply, now.timestamp())
    except (ValueError, KeyError, TypeError, TimeoutError, URLError):
        sampled = []
    if sampled and (not fitted or sampled[-1]['end'] >= fitted[-1]['end']):
        recent, source, price_source, price_receipt = sampled, BTC_DAILY_VALUE, BTC_DAILY_VALUE, receipt
    else:
        recent, source = fitted, BTC_ISSUANCE
        price_source, price_receipt = ((history['source_url'], history['retrieved_at']) if history else (None, None))
    if not recent:
        return None
    latest = recent[-1]
    return dict(symbol='BTC', estimated=True, time=datetime.fromtimestamp(latest['end'], timezone.utc).isoformat(),
                amount_usd=latest['amount_usd'], recent=recent, source_url=source,
                attribution=SOURCES[source]['attribution'], retrieved_at=max(retrieved, price_receipt),
                price_source=price_source, price_retrieved_at=price_receipt,
                price_basis='utc_boundary_sample' if source == BTC_DAILY_VALUE else 'daily_close',
                quote_terms=BTC_BOUNDARY_QUOTE_TERMS if source == BTC_DAILY_VALUE else None,
                issuance_source=SOURCES[BTC_ISSUANCE]['attribution'])
