"""Official FSA registry and read-only exchange observations."""
import io
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from math import isfinite
from urllib.error import URLError
from urllib.parse import urlencode

from openpyxl import load_workbook
from ci.http import download

FSA = 'https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx'
GMO = 'https://api.coin.z.com/public/v1/'
FLYER = 'https://api.bitflyer.com/v1/'
GMO_ID = '7011001113188'
FLYER_ID = '2011101068824'
SYMBOL = re.compile(r'[A-Z0-9][A-Z0-9.-]*')


def registry(body):
    workbook = load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    try:
        rows = list(workbook.worksheets[0].values)
    finally:
        workbook.close()
    expected = next(re.search(r'全業者数\s*[:：]\s*(\d+)', row[0])
                    for row in rows if isinstance(row[0], str) and '全業者数' in row[0])
    operators = []
    for _, registration, _, name, corporate_id, _, _, _, assets in rows:
        if not (registration and name and re.fullmatch(r'\d{13}', str(corporate_id))):
            continue
        holdings = {}
        listed = unicodedata.normalize('NFKC', str(assets or '')).replace('\n', '')
        for symbol, asset in re.findall(r'([A-Z0-9.-]+)\(([^()]+)\)', listed):
            holdings[symbol] = asset
        operators.append(dict(id=str(corporate_id), name=name, assets=holdings))
    if len(operators) != int(expected[1]):
        raise ValueError('Registry operator count differs from the FSA header')
    return rows[1][-1], operators


def get(url, ttl=0):
    return download(url, ttl=ttl, timeout=12, max_attempts=2,
                    extra_headers={'User-Agent': 'Crypto-Intelligence/1.0 research'})


def numeric(value, *, price=False):
    value = float(value)
    if not isfinite(value) or value < 0 or (price and value == 0):
        raise ValueError('Invalid numeric observation')
    return value


def stamp(value):
    moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if moment.tzinfo is None:
        return None
    return moment.astimezone(timezone.utc).isoformat()


def market_quote(symbol, venue, row, source, retrieved):
    return dict(symbol=symbol, venue=venue, source_url=source, retrieved_at=retrieved,
                observed_at=stamp(row['timestamp']), price=numeric(row['last'], price=True),
                volume=numeric(row['volume']), bid=numeric(row['bid'], price=True),
                ask=numeric(row['ask'], price=True), currency='JPY', status='observed')


def gmo_json(url, ttl=0):
    body, retrieved = get(url, ttl)
    payload = json.loads(body)
    if payload.get('status') != 0 or not isinstance(payload.get('data'), list):
        raise ValueError('GMO API returned an error')
    return payload['data'], retrieved


def gmo():
    rules, _ = gmo_json(GMO + 'symbols', 3600)
    source = GMO + 'ticker'
    ticks, retrieved = gmo_json(source)
    symbols = {row['symbol'] for row in rules if SYMBOL.fullmatch(row['symbol'])}
    quotes = [market_quote(row['symbol'], GMO_ID, row, source, retrieved)
              for row in ticks if row['symbol'] in symbols]
    return symbols, quotes


def flyer():
    url = FLYER + 'markets'
    body, _ = get(url, 3600)
    codes = sorted(row['product_code'] for row in json.loads(body)
                   if row['market_type'] == 'Spot' and row['product_code'].endswith('_JPY')
                   and SYMBOL.fullmatch(row['product_code'][:-4]))
    quotes = []
    for code in codes:
        source = FLYER + 'ticker?' + urlencode(dict(product_code=code))
        try:
            data, retrieved = get(source)
            row = json.loads(data)
            if row['product_code'] != code:
                raise ValueError('Ticker product mismatch')
            # bitFlyer documents the timestamps it returns as UTC.
            timestamp = row['timestamp']
            if datetime.fromisoformat(timestamp.replace('Z', '+00:00')).tzinfo is None:
                timestamp += 'Z'
            quotes.append(market_quote(code[:-4], FLYER_ID, dict(timestamp=timestamp,
                last=row['ltp'], volume=row['volume_by_product'],
                bid=row['best_bid'], ask=row['best_ask']), source, retrieved))
        except (ValueError, KeyError, TypeError, URLError, TimeoutError):
            continue
    return {code[:-4] for code in codes}, quotes


def daily(symbol, now):
    url = GMO + 'klines?' + urlencode(dict(symbol=symbol, interval='1day', date=now.year))
    try:
        rows, retrieved = gmo_json(url, 1800)
        candles = []
        for row in rows:
            start = int(row['openTime']) // 1000
            end = start + 86400
            if end <= now.timestamp():
                candles.append(dict(start=start, end=end, close=numeric(row['close'], price=True),
                                    volume=numeric(row['volume'])))
        candles.sort(key=lambda row: row['end'])
        if len({row['end'] for row in candles}) != len(candles):
            raise ValueError('Duplicate candle close timestamp')
        return symbol, dict(source_url=url, retrieved_at=retrieved, rows=candles[-65:])
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return symbol, None


def collect():
    from ci.books import collect_spreads
    from ci.venues import ADAPTERS

    body, retrieved = get(FSA, 3600)
    edition, operators = registry(body)
    now = datetime.now(timezone.utc)
    venues = {}
    quotes = []
    for venue, fetch in ((GMO_ID, gmo), (FLYER_ID, flyer), *ADAPTERS):
        try:
            symbols, records = fetch()
            venues[venue] = dict(status='observed', spot=sorted(symbols), priced=len(records))
            quotes.extend(records)
        except (ValueError, KeyError, TypeError, URLError, TimeoutError) as exc:
            venues[venue] = dict(status='missing', spot=[], priced=0, error=type(exc).__name__)
    with ThreadPoolExecutor(max_workers=2) as pool:
        history = dict(pool.map(lambda symbol: daily(symbol, now), venues[GMO_ID]['spot']))
    spreads = collect_spreads(venues)
    now = datetime.now(timezone.utc)
    for row in quotes:
        age = (now - datetime.fromisoformat(row['observed_at'])).total_seconds() if row['observed_at'] else None
        # Collection may straddle the start of this build.
        row['status'] = 'fresh' if age is not None and -120 <= age <= 900 else 'stale'
    return dict(registry=dict(source_url=FSA, observed_at=edition, retrieved_at=retrieved,
                              operators=operators), venues=venues, quotes=quotes,
                history=history, spreads=spreads, built_at=datetime.now(timezone.utc).isoformat())
