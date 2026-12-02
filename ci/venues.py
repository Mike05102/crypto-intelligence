"""Additional independently validated Japanese spot market feeds."""
import json
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.parse import urlencode

from ci.market import SYMBOL, get, market_quote

BANK_ID = '1010801024625'
CHECK_ID = '1010001148860'
OKJ_ID = '8030001122337'
BANK = 'https://public.bitbank.cc/'
BANK_RULES = 'https://api.bitbank.cc/v1/spot/pairs'
CHECK = 'https://coincheck.com/api/'
OKJ = 'https://api.okj.com/api/v5/'
FAILURES = (ValueError, KeyError, TypeError, URLError, TimeoutError)


def read(url, ttl=0):
    body, retrieved = get(url, ttl)
    return json.loads(body), retrieved


def timestamp(value, units=1):
    return datetime.fromtimestamp(int(value) / units, timezone.utc).isoformat()


def quote(symbol, venue, source, retrieved, observed, price, bid, ask, volume):
    return market_quote(symbol, venue, dict(timestamp=observed, last=price, bid=bid, ask=ask,
                                            volume=volume), source, retrieved)


def parse_quotes(rows, parser):
    result = []
    for row in rows:
        try:
            result.append(parser(row))
        except FAILURES:
            continue
    return result


def bitbank():
    rules, _ = read(BANK_RULES, 300)
    source = BANK + 'tickers'
    data, retrieved = read(source)
    if rules['success'] != 1 or data['success'] != 1:
        raise ValueError('bitbank API error')
    active = {row['name']: row['base_asset'].upper() for row in rules['data']['pairs']
              if row['quote_asset'] == 'jpy' and row['is_enabled'] is True
              and row['stop_order'] is False and row['stop_buy_order'] is False
              and row['stop_order_and_cancel'] is False}

    def parse(row):
        symbol = active[row['pair']]
        return quote('BCH' if symbol == 'BCC' else symbol, BANK_ID, source, retrieved,
                     timestamp(row['timestamp'], 1000), row['last'], row['buy'], row['sell'], row['vol'])

    return {'BCH' if symbol == 'BCC' else symbol for symbol in active.values()}, parse_quotes(data['data'], parse)


def okj():
    rules, _ = read(OKJ + 'public/instruments?instType=SPOT', 300)
    source = OKJ + 'market/tickers?instType=SPOT'
    data, retrieved = read(source)
    if rules['code'] != '0' or data['code'] != '0':
        raise ValueError('OKJ API error')
    active = {row['instId']: row['baseCcy'] for row in rules['data']
              if row['quoteCcy'] == 'JPY' and row['state'] == 'live' and row['instType'] == 'SPOT'}

    def parse(row):
        return quote(active[row['instId']], OKJ_ID, source, retrieved, timestamp(row['ts'], 1000),
                     row['last'], row['bidPx'], row['askPx'], row['vol24h'])

    return set(active.values()), parse_quotes(data['data'], parse)


def coincheck():
    rules, _ = read(CHECK + 'exchange_status', 300)
    active = sorted(row['pair'] for row in rules['exchange_status']
                    if row['pair'].endswith('_jpy') and row['status'] == 'available'
                    and row['availability']['order'] is True and SYMBOL.fullmatch(row['pair'][:-4].upper()))

    def parse(pair):
        source = CHECK + 'ticker?' + urlencode(dict(pair=pair))
        row, retrieved = read(source)
        return quote(pair[:-4].upper(), CHECK_ID, source, retrieved, timestamp(row['timestamp']),
                     row['last'], row['bid'], row['ask'], row['volume'])

    # Keep the adapter serial to bound bursts against the public endpoint.
    return {pair[:-4].upper() for pair in active}, parse_quotes(active, parse)


ADAPTERS = ((BANK_ID, bitbank), (CHECK_ID, coincheck), (OKJ_ID, okj))
