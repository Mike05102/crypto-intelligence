"""UTC-aligned homepage panels from already licensed observations."""
from datetime import datetime, timezone
from math import ceil

from ci.network_signals import timestamp
from ci.reference import daily_rate, quote_conversion
from ci.sources import ECB_FX, SOL_TURNOVER, SPECTRUM_LIVE

DAY = 86400
DAYS = 90
LIMIT = 10


def panels(market, turnover, fx, sol_turnover=()):
    now = timestamp(market['built_at'])
    end = now // DAY * DAY
    start = end - DAYS * DAY
    retail = set()
    for row in market['registry']['venue_notices']:
        if not row.get('retail_account_source_url'):
            continue
        modes = set(row.get('modes', ()))
        if row.get('scheduled_end') and timestamp(row['scheduled_end']) <= now:
            modes.difference_update(row.get('ending_modes', modes))
        modes.difference_update(mode for mode, end_at in row.get('planned_mode_ends', {}).items() if timestamp(end_at) <= now)
        if modes:
            retail.add(row['symbol'])
    cap_days = {}
    for symbol, cap in market['market_caps'].items():
        if symbol not in retail or symbol == 'FET':
            continue
        for point in cap['recent']:
            day = point['end']
            if end - 3 * DAY < day <= end and point['amount_usd'] > 0:
                cap_days.setdefault(day, {})[symbol] = point['amount_usd']
    peak_coverage = max(map(len, cap_days.values()), default=0)
    # Some providers publish smaller tokens before major assets. A thin date
    # would push those tokens up the ranking solely because the majors are late.
    threshold = max(min(LIMIT, peak_coverage), ceil(peak_coverage * 0.8))
    ranking_day = max((day for day, caps in cap_days.items() if len(caps) >= threshold), default=None)
    caps = cap_days.get(ranking_day, {})
    selected = sorted(caps, key=lambda symbol: (-caps[symbol], symbol))[:LIMIT]
    series = {}
    for symbol in selected:
        history = market['history'].get(symbol) or {}
        prices = market['reference_jpy'].get(symbol, {})
        raw = [row for row in history.get('rows', ()) if start <= row['start'] and row['end'] <= end]
        reference = [dict(end=row['end'] - DAY, value=row['close'])
                     for row in prices.get('rows', ()) if start <= row['end'] - DAY and row['end'] <= end]
        daily = [dict(end=row['start'], value=row['volume']) for row in raw if row['volume'] is not None]
        close_days = len(raw) if history.get('currency') == 'USD' else 0
        cap = market['market_caps'][symbol]
        sampled = cap.get('price_basis') == 'utc_boundary_sample'
        if sampled:
            observed = [point for point in cap['recent'] if start <= point['end'] - DAY and point['end'] <= end]
            close_days = len(observed)
            reference = []
            for point in observed:
                day = datetime.fromtimestamp(point['end'] - DAY, timezone.utc).date().isoformat()
                fx_day, rate = daily_rate(fx, day)
                if rate:
                    reference.append(dict(end=point['end'] - DAY,
                                          fx_day=fx_day, value=point['close_usd'] * float(rate['JPY']) / float(rate['USD'])))
            prices = dict(prices, source_urls=[cap['price_source']], price_retrieved_at=cap['price_retrieved_at'])
        series[symbol] = dict(symbol=symbol, price=reference, close_days=close_days, sampled_boundary=sampled,
                              quote_terms=cap.get('quote_terms'),
                              price_source=prices.get('source_urls', [None])[0],
                              price_retrieved_at=prices.get('price_retrieved_at'),
                              fx_retrieved_at=prices.get('rate_retrieved_at'), daily_count=len(daily),
                              volume=daily, volume_kind='daily' if daily else 'missing',
                              volume_source=history.get('source_url') if daily else None,
                              volume_retrieved_at=history.get('retrieved_at') if daily else None,
                              rolling_count=0)
    rolling = {symbol: [] for symbol in selected if series[symbol]['daily_count'] < DAYS}
    for row in turnover:
        observed = row['observed']
        if not start <= observed < end:
            continue
        for symbol in rolling.keys() & row['values'].keys():
            cell = series[symbol]
            cell['rolling_count'] += 1
            quote = dict(time=datetime.fromtimestamp(observed, timezone.utc).isoformat(),
                         amount_usd=row['values'][symbol][1])
            converted = quote_conversion(quote, fx, None)
            if converted:
                rolling[symbol].append(dict(end=observed, value=converted['amount_jpy'],
                                            fx_day=converted['fx_day']))
                cell['volume_retrieved_at'] = row['retrieved']
    for symbol, rows in rolling.items():
        if rows:
            series[symbol].update(volume=rows, volume_kind='rolling', volume_source=SPECTRUM_LIVE)
    if 'SOL' in series and not series['SOL']['volume']:
        rows = []
        last = None
        receipt = None
        samples = [(point, True) for point in sol_turnover]
        if current := market.get('sol_turnover'):
            samples.append((current, False))
        for point, archived in samples:
            observed = point['observed']
            quote = dict(time=datetime.fromtimestamp(observed, timezone.utc).isoformat(), amount_usd=point['usd'])
            converted = quote_conversion(quote, fx, None)
            if not converted or not start <= observed <= now:
                continue
            sample = dict(end=observed, value=converted['amount_jpy'], fx_day=converted['fx_day'])
            if last is None or observed > last['end']:
                last, receipt = sample, point['retrieved']
            if archived and observed < end:
                rows.append(sample)
        if last:
            series['SOL'].update(volume=rows, volume_kind='provider_rolling', volume_source=SOL_TURNOVER,
                                 volume_retrieved_at=receipt, volume_latest=last,
                                 rolling_count=sum(start <= point['observed'] < end for point in sol_turnover))
    # Market-cap controls share the price observation’s UTC calendar day.
    fx_days = {day: float(rate['JPY']) / float(rate['USD']) for day, rate in fx.items()}
    return dict(start=start, end=end, ranking_end=ranking_day, eligible=len(caps), limit=LIMIT,
                fx_source=ECB_FX, fx=fx_days, rows=list(series.values()))
