"""UTC-aligned homepage panels from already licensed observations."""
from datetime import datetime, timezone

from ci.network_signals import timestamp
from ci.reference import quote_conversion
from ci.sources import ECB_FX, SPECTRUM_LIVE

DAY = 86400
DAYS = 90
LIMIT = 10


def panels(market, turnover, fx):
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
        if modes:
            retail.add(row['symbol'])
    cap_days = {}
    for symbol, cap in market['market_caps'].items():
        if symbol not in retail or symbol == 'FET':
            continue
        for point in cap['recent']:
            day = point['end']
            if end - 3 * DAY <= day <= end and point['amount_usd'] > 0:
                cap_days.setdefault(day, {})[symbol] = point['amount_usd']
    eligible_days = [day for day, caps in cap_days.items() if len(caps) >= LIMIT]
    ranking_day = max(eligible_days or list(cap_days), default=None)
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
        series[symbol] = dict(symbol=symbol, price=reference, close_days=len(raw) if history.get('currency') == 'USD' else 0,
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
    # Market-cap controls share the price observation’s UTC calendar day.
    fx_days = {day: float(rate['JPY']) / float(rate['USD']) for day, rate in fx.items()}
    return dict(start=start, end=end, ranking_end=ranking_day, eligible=len(caps), limit=LIMIT,
                fx_source=ECB_FX, fx=fx_days, rows=list(series.values()))
