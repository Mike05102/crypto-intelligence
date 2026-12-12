"""Bounded use of CryptoKeyhole's own free daily indices and network data."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.error import URLError

from ci.market import get, numeric
from ci.listings import SBI_OPENINGS
from ci.network_signals import timestamp, usage_ratios
from ci.sources import (KEYHOLE, KEYHOLE_CAPS, KEYHOLE_FEES, KEYHOLE_NATIVE_BTC, KEYHOLE_NETWORK,
                        KEYHOLE_NETWORKS, KEYHOLE_PRICE_SYMBOLS, KEYHOLE_SUPPLY, KEYHOLE_TOKENS, SOURCES)
from ci.token_releases import ARB_PUBLICATION

DAY = 86400
LISTING_WINDOWS = {symbol.lower() + '.PriceUSD': (timestamp(day + 'T00:00:00Z') - 8 * DAY,
                                                 timestamp(day + 'T00:00:00Z') + 34 * DAY)
                   for assets, day, *_ in SBI_OPENINGS if day < '2025-01-01' for symbol in assets}
# Use a full UTC day after the current asset began trading. Some source
# histories explicitly include a converted legacy token before that date.
PRICE_START = {
    'fet.PriceUSD': '2024-07-02',
    'fet.ActiveAddresses': '2024-07-02',
    'fet.TransferCount': '2024-07-02',
    'sky.ActiveAddresses': '2025-07-11',
    'sky.TransferCount': '2025-07-11',
    'kaia.PriceUSD': '2024-11-01',
    'night.PriceUSD': '2025-12-10',
    'pol.PriceUSD': '2024-09-05',
    'pol.MarketCapUSD': '2024-09-05',
    'pol.CirculatingSupply': '2024-09-05',
    'pol.ActiveAddresses': '2024-09-05',
    'pol.TransferCount': '2024-09-05',
    'render.PriceUSD': '2024-07-27',
    'sky.PriceUSD': '2025-07-11',
    'sky.MarketCapUSD': '2025-07-11',
    'sky.CirculatingSupply': '2025-07-11',
    'trump.PriceUSD': '2025-01-19',
}
SPEC = {
    **{symbol.lower() + '.PriceUSD': (f'USD/{symbol}', 'CryptoKeyhole price index')
       for symbol in KEYHOLE_PRICE_SYMBOLS},
    **{symbol.lower() + '.' + metric: (unit, source) for symbol, source in KEYHOLE_NETWORKS.items()
       for metric, unit in (('TransactionCount', 'transactions'), ('ActiveAddresses', 'addresses'), ('FeesTotal', symbol))},
    **{symbol.lower() + '.MarketCapUSD': ('USD', source) for symbol, source in KEYHOLE_CAPS.items()},
    **{metric: (unit, 'Bitcoin Core mainnet, locally validated') for metric, unit in KEYHOLE_NATIVE_BTC.items()},
    **{symbol.lower() + '.CirculatingSupply': (symbol, source)
       for symbol, (source, _) in KEYHOLE_SUPPLY.items()},
    **{symbol.lower() + '.' + metric: (unit, source) for symbol, source in KEYHOLE_TOKENS.items()
       for metric, unit in (('ActiveAddresses', 'addresses'), ('TransferCount', 'transfers'))},
}


def parse(body, metric, cutoff):
    document = json.loads(body)
    definition = document['metric']
    method = definition['method']
    unit, source_name = SPEC[metric]
    # Bitcoin's native charts use UTC bucket starts in the chart contract and
    # identify the canonical method separately from the other chain feeds.
    bucket_schema = (method.get('id') == f'ckh-native-v1:{metric}' if metric in KEYHOLE_NATIVE_BTC
                     else method.get('timestampConvention') == 'utc_period_start_exclusive_end')
    if (document['interval'] != '24h' or definition['id'] != metric or definition['unit'] != unit
            or method['sourceName'] != source_name or not bucket_schema or
            document['reduction']['method'] != 'exact'):
        raise ValueError('Unexpected or reduced daily observation series')
    minimum_start = (datetime.fromisoformat(PRICE_START[metric]).replace(tzinfo=timezone.utc).timestamp()
                     if metric in PRICE_START else 0)
    final = {}
    seen = set()
    for point in document['points']:
        start = point['t']
        if type(start) is not int or start % DAY:
            raise ValueError('Invalid UTC day')
        end = start + DAY
        if point['finality'] != 'final' or start < minimum_start or end > cutoff:
            continue
        if end in seen:
            raise ValueError('Duplicate observation')
        seen.add(end)
        value = numeric(point['v'], price=metric.endswith('.PriceUSD'))
        if metric.endswith(('.MarketCapUSD', '.CirculatingSupply')) and value == 0:
            # Zero before a contract was active provides no supply or valuation.
            continue
        final[end] = value
    if not final:
        raise ValueError('No completed observations')
    points = sorted(final.items())
    if metric == 'arb.PriceUSD':
        # Preserve the registered cliff's outcome window after the usual
        # two-year price window rolls past it.
        day = timestamp(ARB_PUBLICATION) // DAY * DAY
        recent = dict(points[-730:])
        recent.update((end, value) for end, value in points if day <= end <= day + 31 * DAY)
        return dict(sorted(recent.items()))
    if metric in LISTING_WINDOWS:
        start, end = LISTING_WINDOWS[metric]
        recent = dict(points[-730:])
        recent.update((day, value) for day,value in points if start <= day <= end)
        return dict(sorted(recent.items()))
    return dict(points[-730:])


def collect(now, symbols, valuation_symbols=()):
    cap_symbols = sorted(KEYHOLE_CAPS.keys() & (symbols | {'DASH'}))
    def fetch(metric):
        url = KEYHOLE[metric]
        try:
            body, retrieved = get(url, 21600)
            rows = parse(body, metric, now.timestamp())
        except (ValueError, KeyError, TypeError, URLError, TimeoutError):
            return metric, None
        return metric, dict(rows=rows, source_url=url, retrieved_at=retrieved,
                            attribution=SOURCES[url]['attribution'])

    eligible = sorted(set(KEYHOLE_PRICE_SYMBOLS) & symbols)
    metrics = [symbol.lower() + '.PriceUSD' for symbol in eligible]
    metrics.extend(symbol.lower() + '.MarketCapUSD' for symbol in cap_symbols)
    metrics.extend(metric for metric in KEYHOLE_NETWORK if metric.split('.')[0].upper() in symbols)
    network_pairs = {symbol: (symbol.lower() + '.ActiveAddresses', symbol.lower() + '.TransactionCount')
                     for symbol in KEYHOLE_NETWORKS}
    network_pairs.update({symbol: (symbol.lower() + '.ActiveAddresses', symbol.lower() + '.TransferCount')
                          for symbol in KEYHOLE_TOKENS if symbol in symbols})
    if 'BTC' in symbols:
        metrics.extend(KEYHOLE_NATIVE_BTC)
        network_pairs['BTC'] = ('addresses.ActiveCount', 'transactions.Count')
    with ThreadPoolExecutor(max_workers=4) as pool:
        feeds = dict(pool.map(fetch, metrics))

    history = {}
    for symbol in eligible:
        data = feeds[symbol.lower() + '.PriceUSD']
        if data:
            rows = [dict(start=end-DAY, end=end, close=value, volume=None) for end,value in data['rows'].items()]
            separate = symbol.lower() + '.PriceUSD' in LISTING_WINDOWS
            history[symbol] = dict(currency='USD', venue=None, source_url=data['source_url'],
                                   retrieved_at=data['retrieved_at'], attribution=data['attribution'],
                                   publisher='CryptoKeyhole', license='CC BY 4.0',
                                   rows=rows[-730:] if separate else rows)
            if separate:
                history[symbol]['outcome_rows'] = rows[:-730]
    inputs = []
    networks = {}
    for symbol, (address_metric, transaction_metric) in network_pairs.items():
        addresses = feeds.get(address_metric)
        transactions = feeds.get(transaction_metric)
        if not (addresses and transactions):
            continue
        dates = sorted(addresses['rows'].keys() & transactions['rows'].keys())
        if not dates:
            continue
        retrieved = max((addresses['retrieved_at'], transactions['retrieved_at']), key=timestamp)
        sources = [addresses['source_url'], transactions['source_url']]
        observations = [dict(time=stamp(day), active_addresses=addresses['rows'][day],
                             transactions=transactions['rows'][day]) for day in dates]
        scope = 'ethereum_token_transfers' if symbol in KEYHOLE_TOKENS else 'native_transactions'
        series_inputs = []
        for index, row in enumerate(observations[30:], 30):
            series_inputs.append(dict(row, symbol=symbol, observed_at=row['time'],
                                      retrieved_at=retrieved, source_urls=sources, scope=scope,
                                      baseline=observations[index-30:index]))
        inputs.extend(series_inputs)
        retained = 90 if symbol in valuation_symbols else 7
        network = dict(symbol=symbol, source_urls=sources, retrieved_at=retrieved,
                       latest=observations[-1], dates=len(observations), scope=scope,
                       daily=observations[-90:],
                       recent_addresses=[dict(end=day, count=addresses['rows'][day]) for day in dates[-retained:]])
        fees = feeds.get(KEYHOLE_FEES.get(symbol))
        if fees and dates[-1] in fees['rows']:
            network['daily_fees'] = dict(amount=fees['rows'][dates[-1]], currency=symbol,
                                         end=stamp(dates[-1]), retrieved_at=fees['retrieved_at'],
                                         source_url=fees['source_url'], attribution=fees['attribution'])
        networks[symbol] = network
        if series_inputs:
            try:
                network['latest_ratios'] = usage_ratios(series_inputs[-1], timestamp(observations[-1]['time']))
            except ValueError:
                # A gap or a zero denominator leaves the comparison unknown.
                pass
    caps = {}
    for symbol in cap_symbols:
        record = feeds[symbol.lower() + '.MarketCapUSD']
        if record:
            end, value = next(reversed(record['rows'].items()))
            retained = 90 if symbol in {'BCH', 'DASH', 'DOGE', 'LTC'} or symbol in valuation_symbols else 7
            caps[symbol] = dict(symbol=symbol, time=stamp(end), amount_usd=value,
                                source_url=record['source_url'], attribution=record['attribution'],
                                retrieved_at=record['retrieved_at'],
                                recent=[dict(end=day, amount_usd=amount)
                                        for day, amount in list(record['rows'].items())[-retained:]])
    token_activity = {}
    for metric in ('fet.ActiveAddresses', 'fet.TransferCount', 'fet.CirculatingSupply', 'arb.CirculatingSupply'):
        record = feeds.get(metric)
        if record:
            end, value = next(reversed(record['rows'].items()))
            token_activity[metric] = dict(value=value, time=stamp(end), source_url=record['source_url'],
                                          retrieved_at=record['retrieved_at'], attribution=record['attribution'])
    supplies = {}
    for symbol, (_, scope) in KEYHOLE_SUPPLY.items():
        record = feeds.get(symbol.lower() + '.CirculatingSupply')
        if not record:
            continue
        rows = list(record['rows'].items())[-90:]
        end, value = rows[-1]
        supplies[symbol] = dict(symbol=symbol, scope=scope, time=stamp(end), amount=value,
                                source_url=record['source_url'], attribution=record['attribution'],
                                retrieved_at=record['retrieved_at'],
                                recent=[dict(end=day, close=amount) for day, amount in rows])
        if scope in {'eth_total','issued_pow','token_ex_burn'}:
            supplies[symbol]['study_days'] = record['rows']
    ether = supplies.get('ETH')
    ether_supply = {key: ether[key] for key in ('symbol', 'time', 'source_url', 'attribution', 'retrieved_at')} if ether else None
    if ether_supply:
        ether_supply['amount_eth'] = ether['amount']
    return history, inputs, networks, caps, ether_supply, token_activity, supplies


def stamp(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()
