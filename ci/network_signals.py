"""Detectors for licensed, attributable observations beyond price and books."""
from datetime import datetime
from math import isfinite
from statistics import median

DAY = 86400


def timestamp(value):
    moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if moment.tzinfo is None:
        raise ValueError('Missing time zone')
    return int(moment.timestamp())


def amount(value, *, positive=False):
    quantity = float(value)
    if not isfinite(quantity) or quantity < 0 or (positive and quantity == 0):
        raise ValueError('Invalid measurement')
    return quantity


def large_holders(row, observed):
    start = timestamp(row['start'])
    if observed - start != 7 * DAY or not row['cohort_id'] or row['classification_changed']:
        raise ValueError('Holder cohort is not comparable')
    previous = amount(row['previous_balance'], positive=True)
    current = amount(row['current_balance'])
    increase = current / previous - 1
    if increase >= .02:
        result = dict(previous_balance=previous, current_balance=current, increase=increase)
        if scope := row.get('scope'):
            result['scope'] = scope
        return result


def usage_ratios(row, observed):
    baseline = row['baseline']
    dates = [timestamp(item['time']) for item in baseline]
    if dates != list(range(observed - 30 * DAY, observed, DAY)):
        raise ValueError('Daily baseline has gaps')
    ratios = {}
    for metric in ('active_addresses', 'transactions'):
        previous = median(amount(item[metric]) for item in baseline)
        if previous <= 0:
            raise ValueError('Baseline is zero')
        ratios[metric] = amount(row[metric]) / previous
    if row.get('scope') in {'ethereum_token_transfers', 'chain_sender_transactions'}:
        ratios['scope'] = row['scope']
    return ratios


def usage_surge(row, observed):
    ratios = usage_ratios(row, observed)
    if min(ratios['active_addresses'], ratios['transactions']) >= 1.5:
        return ratios


def valuation(row, observed):
    peers = row['peers']
    identities = {item['asset_id'] for item in peers}
    if len(peers) < 5 or len(identities) != len(peers) or row['asset_id'] in identities:
        raise ValueError('Not enough unique peers')
    if any(item['category'] != row['category'] or item['usage_metric'] != row['usage_metric']
           or item['currency'] != row['currency'] or timestamp(item['time']) != observed for item in peers):
        raise ValueError('Peer measurements are not comparable')

    def multiple(item):
        return amount(item['capitalization'], positive=True) / amount(item['usage'], positive=True)

    peer_median = median(multiple(item) for item in peers)
    value = multiple(row)
    if value <= .5 * peer_median:
        return dict(multiple=value, peer_median=peer_median, peers=len(peers), scope=row['category'])


def release(row, observed):
    events = row['releases']
    if len({item['release_id'] for item in events}) != len(events):
        raise ValueError('Duplicate release')
    qualifying = [item for item in events
                  if timestamp(item['published_at']) <= observed < timestamp(item['release_at']) <= observed + 7 * DAY
                  and item['kind'] == 'newly_circulating']
    scheduled = sum(amount(item['quantity']) for item in qualifying)
    supply = amount(row['circulating_supply'], positive=True)
    if scheduled / supply >= .01:
        result = dict(scheduled=scheduled, circulating_supply=supply, ratio=scheduled / supply)
        if supply_day := row.get('supply_day'):
            result['supply_day'] = supply_day
        release_days = sorted({item['release_day'] for item in qualifying if item.get('release_day')})
        if release_days:
            result['release_days'] = release_days
        return result


def listing(row, observed):
    if row.get('listing_day'):
        if row['market_kind'] != 'spot' or row['day_end'] - row['day_start'] != DAY or row['day_end'] > observed:
            raise ValueError('Confirmed spot day has not ended')
        values = dict(listing_day=row['listing_day'])
        if operator := row.get('operator'):
            values['operator'] = operator
        if mode := row.get('mode'):
            values['mode'] = mode
        if instrument := row.get('instrument'):
            values['instrument'] = instrument
        if notice := row.get('notice_url'):
            values.update(notice_url=notice, published_at=row['published_at'])
        if prices := row.get('daily_prices'):
            if not prices['before'] <= row['day_start'] < row['day_end'] <= prices['after'] <= observed:
                raise ValueError('Daily closes must bracket the entire local date')
            start = amount(prices['before_close'], positive=True)
            values.update(prices, observed_change=amount(prices['after_close'], positive=True) / start - 1)
        return values
    started = timestamp(row['first_spot_at'])
    if timestamp(row['published_at']) > observed or started > observed or row['market_kind'] != 'spot':
        raise ValueError('First spot listing is not observable')
    values = dict(listing_time=started)
    if operator := row.get('operator'):
        values['operator'] = operator
    before = row.get('before')
    after = row.get('after')
    if before and after and before['currency'] == after['currency'] and before['venue'] == after['venue']:
        if timestamp(before['time']) < started <= timestamp(after['time']) <= observed:
            values['observed_change'] = amount(after['price'], positive=True) / amount(before['price'], positive=True) - 1
    return values


DETECTORS = {
    'CI-S02': large_holders, 'CI-S03': usage_surge, 'CI-S04': valuation,
    'CI-S05': release, 'CI-S08': listing,
}


def measurements(rule, row, observed, values):
    if rule == 'CI-S03':
        result = dict(values or usage_ratios(row, observed))
        for metric in ('active_addresses', 'transactions'):
            result[metric + '_count'] = amount(row[metric])
            result[metric + '_baseline'] = median(amount(item[metric]) for item in row['baseline'])
        return result
    if rule == 'CI-S05':
        scheduled = {}
        for item in row['releases']:
            end = timestamp(item['release_at'])
            if timestamp(item['published_at']) <= observed < end <= observed + 7 * DAY and item['kind'] == 'newly_circulating':
                key = (end, item.get('release_day') or '')
                scheduled[key] = scheduled.get(key, 0) + amount(item['quantity'])
        supply = amount(row['circulating_supply'], positive=True)
        quantity = sum(scheduled.values())
        return dict(values or dict(scheduled=quantity, circulating_supply=supply, ratio=quantity / supply),
                    schedule=[dict(time=time, day=day or None, quantity=scheduled[time, day])
                              for time, day in sorted(scheduled)])
    if values:
        return values
    if rule == 'CI-S02':
        previous = amount(row['previous_balance'], positive=True)
        current = amount(row['current_balance'])
        result = dict(previous_balance=previous, current_balance=current, increase=current / previous - 1)
        if scope := row.get('scope'):
            result['scope'] = scope
        return result
    if rule == 'CI-S04':
        ratio = amount(row['capitalization']) / amount(row['usage'])
        peer_median = median(amount(item['capitalization']) / amount(item['usage']) for item in row['peers'])
        return dict(multiple=ratio, peer_median=peer_median, peers=len(row['peers']), scope=row['category'])
    return {}


def detect_network(inputs, approved_sources, built_at, observe=None):
    events = []
    checked = set()
    cutoff = timestamp(built_at)
    for rule, detector in DETECTORS.items():
        for row in inputs.get(rule, []):
            try:
                sources = row['source_urls']
                observed = timestamp(row['observed_at'])
                available = timestamp(row.get('available_at', row['observed_at']))
                retrieved = timestamp(row['retrieved_at'])
                if not isinstance(sources, list) or not sources or any(source not in approved_sources for source in sources):
                    continue
                if not observed <= available <= retrieved <= cutoff or not row['symbol']:
                    continue
                values = detector(row, observed)
            except (ValueError, TypeError, KeyError, OverflowError):
                continue
            checked.add(rule)
            if observe:
                observe(rule, row['symbol'], observed, measurements(rule, row, observed, values), bool(values), sources,
                        available, row['retrieved_at'])
            if values:
                events.append(dict(id=rule, symbol=row['symbol'], time=available, values=values,
                                   sources=sources, retrieved_at=row['retrieved_at']))
                if 'price_symbol' in row:
                    events[-1]['price_symbol'] = row['price_symbol']
                if available != observed:
                    events[-1]['observed_end'] = observed
                if available != observed or rule in {'CI-S05', 'CI-S08'}:
                    events[-1]['entry'] = (available // DAY + 1) * DAY
    return checked, events
