"""Report actual inputs and outcomes separately from formal rule coverage."""
from datetime import datetime, timezone

from ci.signals import DAY


def coverage(market, symbols):
    signals = market['signals']
    turnover = market['turnover_archive']
    valuation = market.get('token_valuation') or {}
    payment = market.get('payment_peers') or {}
    valuations = {row['symbol'] for row in valuation.get('rows', []) if row.get('addresses') and row.get('cap_usd')}
    payments = {row['symbol'] for row in payment.get('rows', []) if row.get('addresses') and row.get('cap_usd')}
    transfers = {symbol for window in (market.get('large_transfers') or {}).get('windows', {}).values()
                 for symbol in window['assets']}
    assets = {}
    for symbol in sorted(symbols):
        history_symbol = market['price_series_aliases'].get(symbol, {}).get('symbol', symbol)
        daily = (market['history'].get(history_symbol) or {}).get('rows', [])
        raw_volume = sum(row['volume'] is not None for row in daily)
        activity = max(len((market.get(key, {}).get(symbol) or {}).get('daily', []))
                       for key in ('network_activities', 'chain_activity'))
        supply = (market.get('supplies', {}).get(symbol) or {}).get('recent', [])
        hints = {
            'CI-S01': (symbol in market['rolling_turnover'] or raw_volume,
                       turnover['by_asset'].get(symbol, 0) or raw_volume),
            'CI-S02': (symbol in transfers, 0),
            'CI-S03': (activity, activity),
            'CI-S04': (symbol in valuations or symbol in payments, len(valuation.get('history', {}).get(symbol, []))),
            'CI-S05': (supply or symbol in market.get('vesting_disclosures', {}), len(supply)),
            'CI-S06': (daily, len(daily)),
        }
        assessments = {}
        for rule in signals['rules']:
            partial, series = hints.get(rule, (False, 0))
            row = signals['coverage'][rule].get(symbol, {})
            observations = row.get('observations', [])
            values = row.get('values', {})
            if rule == 'CI-S01':
                observations = [point for point in observations
                                if point['values'].get('window_scope') == values.get('window_scope')]
            if rule == 'CI-S03':
                observations = [point for point in observations if point['values'].get('scope') == values.get('scope')]
            if rule == 'CI-S08' and row:
                opening = values.get('listing_time')
                if opening is None:
                    opening = datetime.fromisoformat(values['listing_day']).replace(tzinfo=timezone.utc).timestamp() - 9 * 3600
                series = sum(abs(point['end'] - opening) <= 7 * DAY for point in daily)
            forward = signals['forward']['by_asset'].get(symbol, {}).get(rule, {})
            assessments[rule] = dict(input=bool(row or partial or series), checks=row.get('checks', 0),
                                     series=max(series, len(observations)) if rule != 'CI-S08' else series,
                                     historical={str(point['hours']): point['count'] for point in row.get('settled', [])},
                                     prospective={str(point['hours']): point['count'] for point in forward.get('settled', [])})
        assets[symbol] = assessments
    summary = {rule: dict(inputs=sum(item[rule]['input'] for item in assets.values()),
                          judged=sum(item[rule]['checks'] > 0 for item in assets.values()),
                          series=sum(item[rule]['series'] > 1 for item in assets.values()),
                          historical=sum(bool(item[rule]['historical']) for item in assets.values()),
                          prospective=sum(bool(item[rule]['prospective']) for item in assets.values()))
               for rule in signals['rules']}
    return dict(built_at=market['built_at'], candidates=len(assets), summary=summary, assets=assets)
