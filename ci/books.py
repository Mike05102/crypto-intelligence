"""Synchronized read-only books and fee-adjusted, pre-funded spread observations."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal, InvalidOperation
from math import lcm
from urllib.parse import urlencode

from ci.market import GMO, GMO_ID
from ci.venues import BANK, BANK_ID, BANK_RULES, FAILURES, read, timestamp

NOTIONAL_JPY = Decimal('10000')
DEPTH_LEVELS = 20
MAX_SKEW_SECONDS = 5


def levels(rows, *, descending):
    return sorted(((Decimal(price), Decimal(quantity)) for price, quantity in rows
                   if Decimal(price) > 0 and Decimal(quantity) > 0),
                  reverse=descending)[:DEPTH_LEVELS]


def make_book(venue, symbol, url, retrieved, observed, rule, bids, asks):
    minimum, maximum, step, fee = map(Decimal, rule)
    if not (0 < step <= maximum and 0 < minimum <= maximum and 0 <= fee < 1):
        raise ValueError('Invalid trading rules')
    return dict(venue=venue, symbol=symbol, source_url=url, retrieved_at=retrieved,
                observed_at=observed, minimum=minimum, maximum=maximum, step=step,
                fee=fee, bids=levels(bids, descending=True), asks=levels(asks, descending=False))


def bank_book(symbol, rule):
    url = BANK + rule['name'] + '/depth'
    payload, retrieved = read(url)
    data = payload['data']
    if payload['success'] != 1 or Decimal(rule['taker_fee_rate_base']) != 0:
        raise ValueError('Unsupported bitbank book or fee currency')
    return make_book(BANK_ID, symbol, url, retrieved, timestamp(data['timestamp'], 1000),
                     (rule['unit_amount'], rule['market_max_amount'],
                      str(Decimal(10) ** -int(rule['amount_digits'])), rule['taker_fee_rate_quote']),
                     data['bids'], data['asks'])


def gmo_book(symbol, rule):
    url = GMO + 'orderbooks?' + urlencode(dict(symbol=symbol))
    payload, retrieved = read(url)
    if payload['status'] != 0 or payload['data']['symbol'] != symbol:
        raise ValueError('GMO order book error')
    # The source supplies response time, not a matching-engine timestamp.
    return make_book(GMO_ID, symbol, url, retrieved, payload['responsetime'],
                     (rule['minOrderSize'], rule['maxOrderSize'], rule['sizeStep'], rule['takerFee']),
                     ((row['price'], row['size']) for row in payload['data']['bids']),
                     ((row['price'], row['size']) for row in payload['data']['asks']))


def fill(levels_, quantity):
    remaining = quantity
    value = Decimal(0)
    for price, available in levels_:
        take = min(remaining, available)
        value += take * price
        remaining -= take
        if not remaining:
            return value
    return None


def spread(buy, sell):
    if buy['venue'] == sell['venue'] or buy['symbol'] != sell['symbol']:
        return None
    times = [datetime.fromisoformat(book['observed_at'].replace('Z', '+00:00')) for book in (buy, sell)]
    ages = [(datetime.fromisoformat(book['retrieved_at'].replace('Z', '+00:00')) - observed).total_seconds()
            for book, observed in zip((buy, sell), times)]
    if any(not -2 <= age <= 15 for age in ages) or abs((times[0] - times[1]).total_seconds()) > MAX_SKEW_SECONDS:
        return None
    if not buy['asks'] or not sell['bids']:
        return None
    scale = Decimal(10) ** max(0, *(-book['step'].as_tuple().exponent for book in (buy, sell)))
    step = Decimal(lcm(*(int(book['step'] * scale) for book in (buy, sell)))) / scale
    fee_factor = 1 + buy['fee']
    remaining = NOTIONAL_JPY / fee_factor
    affordable = Decimal(0)
    for price, available in buy['asks']:
        take = min(available, remaining / price)
        affordable += take
        remaining -= take * price
        if take < available:
            break
    sell_depth = sum(quantity for _, quantity in sell['bids'])
    quantity = min(affordable, sell_depth, buy['maximum'], sell['maximum']) // step * step
    if quantity < max(buy['minimum'], sell['minimum']):
        return None
    cost = fill(buy['asks'], quantity)
    proceeds = fill(sell['bids'], quantity)
    if cost is None or proceeds is None:
        return None
    net_cost = cost * fee_factor
    net_proceeds = proceeds * (1 - sell['fee'])
    if net_cost > NOTIONAL_JPY:
        return None
    return dict(id='CI-S07', symbol=buy['symbol'], time=int(max(times).timestamp()),
                values=dict(net_spread=float(net_proceeds / net_cost - 1), quantity=float(quantity),
                            buy_cost_jpy=float(net_cost), sell_proceeds_jpy=float(net_proceeds),
                            buy_fee_rate=float(buy['fee']), sell_fee_rate=float(sell['fee']),
                            clock_skew_s=abs((times[0] - times[1]).total_seconds())),
                buy=buy['venue'], sell=sell['venue'],
                sources=[book['source_url'] for book in (buy, sell)])


def candidate_markets(notices):
    """Official public listings for possible comparisons. No book prices are requested."""
    by_symbol = {}
    for row in notices:
        if ('order_book' not in (row.get('modes') or ()) or row.get('limit_order_only_source')
                or row.get('institutional_only') or row.get('restricted') or row.get('quote_asset', 'JPY') != 'JPY'):
            continue
        by_symbol.setdefault(row['symbol'], {})[row['operator_id']] = row['source_url']
    return {symbol: sources for symbol, sources in sorted(by_symbol.items()) if len(sources) >= 2}


def collect_spreads(venues):
    try:
        bank, _ = read(BANK_RULES, 300)
        gmo, _ = read(GMO + 'symbols', 3600)
        if bank['success'] != 1 or gmo['status'] != 0:
            raise ValueError('Missing trade rules')
    except FAILURES:
        return dict(eligible=0, compared=[], observations=[], events=[], books={})
    shared = set(venues[BANK_ID]['spot']) & set(venues[GMO_ID]['spot'])
    banks = {('BCH' if row['base_asset'] == 'bcc' else row['base_asset'].upper()): row for row in bank['data']['pairs']
             if row['quote_asset'] == 'jpy' and row['is_enabled'] and not row['stop_market_order']}
    gmos = {row['symbol']: row for row in gmo['data']}
    compared, observations, events, books = [], [], [], {}
    with ThreadPoolExecutor(max_workers=2) as executor:
        for symbol in sorted(shared & banks.keys() & gmos.keys()):
            first = executor.submit(bank_book, symbol, banks[symbol])
            second = executor.submit(gmo_book, symbol, gmos[symbol])
            try:
                pair = first.result(), second.result()
                directions = [spread(*pair), spread(*reversed(pair))]
            except (*FAILURES, InvalidOperation, OverflowError):
                continue
            books[symbol] = [{**book, 'time_basis': 'response' if book['venue'] == GMO_ID else 'book'}
                             for book in pair]
            valid = [direction for direction in directions if direction is not None]
            if valid:
                compared.append(symbol)
                observations.extend(valid)
                events.extend(direction for direction in valid
                              if direction['values']['net_spread'] >= .005)
    return dict(eligible=len(shared), compared=compared, observations=observations, events=events, books=books)
