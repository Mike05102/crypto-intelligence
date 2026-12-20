"""Official FSA registry and read-only exchange observations."""
import io
import json
import re
import unicodedata
from datetime import datetime, timezone
from math import isfinite
from urllib.error import URLError
from urllib.parse import urlencode

from openpyxl import load_workbook
from ci.http import download

from ci.sources import FSA, SOURCES, require_approved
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
    require_approved(url)
    return download(url, ttl=ttl, timeout=12, max_attempts=2,
                    extra_headers={'User-Agent': 'Crypto-Intelligence/1.0 research https://github.com/Mike05102/crypto-intelligence/issues'})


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


def documented_spot(operators, now):
    from ci.operators import SUPPLEMENTAL_ASSETS, VENUE_NOTICES, current_spot_notice, retail_evidence

    reported_assets = {operator['id']: set(operator['assets']) for operator in operators}
    registered = set().union(*reported_assets.values())
    supplemental = {symbol: evidence for symbol, evidence in SUPPLEMENTAL_ASSETS.items()
                    if symbol not in registered and evidence['operator_id'] in reported_assets}
    symbols = registered | supplemental.keys()
    notices = [current_spot_notice(notice, now) for notice in VENUE_NOTICES
               if notice['symbol'] in symbols and (notice['operator_id'] != FLYER_ID
                   or notice['symbol'] in reported_assets.get(notice['operator_id'], set()))]
    return registered, supplemental, notices, retail_evidence(notices, reported_assets)


def collect():
    from ci.books import candidate_markets
    from ci.btc_cap import collect as collect_btc_cap
    from ci.growthepie import collect as collect_chain_activity
    from ci.history import collect_history
    from ci.keyhole import collect as collect_keyhole
    from ci.network_signals import timestamp
    from ci.news import collect as collect_news
    from ci.operators import HISTORICAL_NOTICES, MEMBER_DIRECTORY, MIGRATIONS, OFFICIAL
    from ci.payment_peers import collect as collect_payment_peers, valuation_inputs
    from ci.reference import collect as collect_reference
    from ci.sol_turnover import collect as collect_sol_turnover
    from ci.spectrum import collect as collect_spectrum
    from ci.listings import collect as collect_listings, read as read_listings
    from ci.large_transfers import collect as collect_large_transfers
    from ci.holder_balances import collect as collect_btc_holders
    from ci.token_valuation import COHORT, collect as collect_token_valuation
    from ci import token_releases
    from ci.ton_balances import measure as measure_ton_balances
    from ci.ton_dex import read_panel as read_dex_panel
    from ci.onchain import collect_samples, collect_stale_blocks, collect_supply

    body, retrieved = get(FSA, 3600)
    edition, operators = registry(body)
    for operator in operators:
        # The FSA workbook describes reported handling, not current purchase availability.
        operator['purchase_status'] = 'unverified'
        operator['official_url'] = OFFICIAL.get(operator['id'])
        if operator['official_url']:
            operator['link_reviewed_at'] = '2026-12-02'
            operator['link_source'] = MEMBER_DIRECTORY
        if notice := HISTORICAL_NOTICES.get(operator['id']):
            operator['historical_notice'] = notice
            operator['link_source'] = notice['source_url']
    onchain = collect_stale_blocks()
    now = datetime.now(timezone.utc)
    registered, supplemental, venue_notices, retail = documented_spot(operators, now)
    symbols = registered | supplemental.keys()
    indices, activity_inputs, networks, caps, ether_supply, token_activity, supplies = collect_keyhole(now, symbols, COHORT)
    chain_activity, chain_inputs = collect_chain_activity(now, symbols)
    # Respect distinct definitions for ERC-20 transfers and native chain senders.
    for symbol, observation in chain_activity.items():
        if symbol not in networks:
            record = {key: value for key, value in observation.items() if key != 'daily'}
            record['recent_addresses'] = [dict(end=timestamp(row['time']), count=row['active_addresses'])
                                          for row in observation['daily'][-30:]]
            networks[symbol] = record
    activity_inputs.extend(row for row in chain_inputs if networks[row['symbol']]['scope'] == row['scope'])
    btc_holders = collect_btc_holders(now) if 'BTC' in symbols else None
    btc_samples = btc_holders['samples'] if btc_holders else []
    outcome_window = ((timestamp(btc_samples[0]['observed_at']) - 30 * 86400,
                       timestamp(btc_samples[-1]['observed_at']) + 91 * 86400)
                      if btc_samples else None)
    history = {**collect_history(now, outcome_window=outcome_window), **indices}
    if btc_cap := collect_btc_cap(history.get('BTC'), now, supplies=supplies):
        caps['BTC'] = btc_cap
    payment_peers = collect_payment_peers(now, caps)
    peer_inputs = valuation_inputs(payment_peers, caps, symbols)
    token_valuation, token_inputs = collect_token_valuation(networks, caps)
    for symbol in COHORT:
        if symbol in networks:
            networks[symbol]['recent_addresses'] = networks[symbol]['recent_addresses'][-7:]
        if symbol in caps:
            caps[symbol]['recent'] = caps[symbol]['recent'][-7:]
    if payment_peers:
        payment_peers.pop('latest_qualifying')
    listing_inputs = collect_listings(symbols, history, read_listings())
    holder_activity = measure_ton_balances() if 'GRAM' in symbols else None
    indicative, turnover, quote_audit = collect_spectrum(symbols, datetime.now(timezone.utc))
    sol_turnover = collect_sol_turnover(datetime.now(timezone.utc)) if 'SOL' in symbols else None
    reference, indicative_jpy, ecb_rates = collect_reference(history, now.date(), indicative)
    for symbol, checks in quote_audit['by_asset'].items():
        checks['jpy'] = ('observed' if symbol in indicative_jpy else
                         'fx_unavailable' if symbol in indicative else 'usd_unavailable')
    book_candidates = candidate_markets(venue_notices)
    return dict(registry=dict(source_url=FSA, observed_at=edition, retrieved_at=retrieved,
                              operators=operators, reported_symbol_count=len(registered), supplemental_assets=supplemental,
                              confirmed_purchase_count=None,
                              venue_notices=venue_notices, retail_evidence=retail,
                              migrations=[dict(previous=old, current=new, official_url=url, checked_at='2026-12-02')
                                          for old, new, url in MIGRATIONS if {old, new} <= symbols]),
                venues={}, quotes=[], history=history, indicative_usd=indicative, indicative_jpy=indicative_jpy,
                reference_jpy=reference, ecb_rates=ecb_rates, rolling_turnover=turnover, sol_turnover=sol_turnover,
                quote_audit=quote_audit, news=collect_news(symbols),
                network_activity=networks.get('ETH'), network_activities=networks, chain_activity=chain_activity,
                capitalization=caps.get("ETH"), market_caps={symbol: cap for symbol, cap in caps.items() if symbol in symbols},
                payment_peers=payment_peers, token_valuation=token_valuation,
                ether_supply=ether_supply, supplies=supplies, holder_activity=holder_activity,
                holder_cohorts={'BTC': btc_holders} if btc_holders else {},
                dex_activity=read_dex_panel() if 'GRAM' in symbols else None, token_activity=token_activity,
                signal_inputs={'CI-S02': [*(holder_activity['samples'] if holder_activity else []), *btc_samples],
                    'CI-S03': activity_inputs, 'CI-S04': [*peer_inputs, *token_inputs], 'CI-S08': listing_inputs,
                    'CI-S05': token_releases.collect(symbols, '2026-12-03T03:15:00+00:00')},
                vesting_disclosures=token_releases.disclosures(symbols),
                large_transfers=collect_large_transfers(symbols, now, history),
                spreads=dict(eligible=0, candidates=book_candidates, compared=[], observations=[], events=[], books={}),
                sources=SOURCES, onchain=onchain, samples=collect_samples(), supply=collect_supply(), built_at=datetime.now(timezone.utc).isoformat())
