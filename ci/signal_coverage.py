"""Report actual inputs and outcomes separately from formal rule coverage."""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from ci.network_signals import timestamp
from ci.signals import CURRENT_DAYS, DAY

BASELINE = Path('data/signal-coverage-baseline.json')
STATES = {'inputs': 'input', 'judged': 'checks', 'historical': 'historical', 'prospective': 'prospective'}


def epoch(value):
    return timestamp(value) if value else 0


def coverage(market, symbols, baseline_path=BASELINE):
    signals = market['signals']
    cutoff = timestamp(market['built_at'])
    recent = cutoff - CURRENT_DAYS * DAY
    turnover = market['turnover_archive']
    valuation = market.get('token_valuation') or {}
    payment = market.get('payment_peers') or {}
    sol_rows = market.get('sol_turnover_reference', {}).get('rows', [])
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
        reported_supply = market.get('latest_tickers', {}).get(symbol, {})
        latest_activity = (market.get('chain_activity', {}).get(symbol) or
                           market.get('network_activities', {}).get(symbol, {})).get('latest', {})
        freshness = {
            'CI-S01': max(turnover.get('last_by_asset', {}).get(symbol, 0),
                          epoch(market['rolling_turnover'].get(symbol, {}).get('time')),
                          sol_rows[-1]['observed'] if symbol == 'SOL' and sol_rows else 0),
            'CI-S02': epoch((market.get('large_transfers') or {}).get('latest_by_asset', {}).get(symbol)),
            'CI-S03': epoch(latest_activity.get('time')),
            'CI-S04': epoch(valuation.get('time') if symbol in valuations else
                            payment.get('end') if symbol in payments else None),
            'CI-S05': max(epoch((market.get('supplies', {}).get(symbol) or {}).get('time')),
                          epoch(reported_supply.get('time')) if reported_supply.get('reported_circulating') else 0),
            'CI-S06': daily[-1]['end'] if daily else 0,
        }
        hints = {
            'CI-S01': (symbol in market['rolling_turnover'] or raw_volume,
                       max(turnover['by_asset'].get(symbol, 0), raw_volume, len(sol_rows) if symbol == 'SOL' else 0)),
            'CI-S02': (symbol in transfers, 0),
            'CI-S03': (activity, activity),
            'CI-S04': (symbol in valuations or symbol in payments, len(valuation.get('history', {}).get(symbol, []))),
            'CI-S05': (supply or reported_supply.get('reported_circulating') or
                       symbol in market.get('vesting_disclosures', {}), len(supply)),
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
                series = max(series, len(values.get('price_window', [])))
            forward = signals['forward']['by_asset'].get(symbol, {}).get(rule, {})
            last_check = row.get('latest', 0)
            last_input = max(freshness.get(rule, 0), last_check)
            has_input = bool(row or partial or series)
            assessments[rule] = dict(input=has_input, checks=row.get('checks', 0),
                                     series=max(series, len(observations)) if rule != 'CI-S08' else series,
                                     latest_input=last_input or None, latest_check=last_check or None,
                                     current_input=has_input and recent <= last_input <= cutoff,
                                     current_judged=recent <= last_check <= cutoff,
                                     historical={str(point['hours']): point['count'] for point in row.get('settled', [])},
                                     prospective={str(point['hours']): point['count'] for point in forward.get('settled', [])})
            if rule == 'CI-S01' and (symbol in turnover['by_asset'] or symbol in market['rolling_turnover']):
                assessments[rule]['remaining_aligned_days'] = 20 - turnover['baselines'].get(symbol, 0)
        assets[symbol] = assessments
    summary = {rule: dict(inputs=sum(item[rule]['input'] for item in assets.values()),
                          judged=sum(item[rule]['checks'] > 0 for item in assets.values()),
                          series=sum(item[rule]['series'] > 1 for item in assets.values()),
                          historical=sum(bool(item[rule]['historical']) for item in assets.values()),
                          prospective=sum(bool(item[rule]['prospective']) for item in assets.values()))
               for rule in signals['rules']}
    baseline = json.loads(baseline_path.read_text(encoding='utf-8')) if baseline_path.exists() else {}
    for rule, row in summary.items():
        row['current_inputs'] = sum(item[rule]['current_input'] for item in assets.values())
        row['current_judged'] = sum(item[rule]['current_judged'] for item in assets.values())
        row['historical_only_judged'] = row['judged'] - row['current_judged']
        row['historical_only_inputs'] = row['inputs'] - row['current_inputs']
    totals = dict(possible=len(assets) * len(signals['rules']),
                  **{name:sum(row[name] for row in summary.values()) for name in (*STATES, 'current_inputs', 'current_judged',
                     'historical_only_inputs', 'historical_only_judged')})
    pending = {rule: [symbol for symbol, rows in assets.items() if rows[rule]['input'] and not rows[rule]['checks']]
               for rule in signals['rules']}
    changes = {}
    for rule, prior in baseline.get('rules', {}).items():
        changes[rule] = {}
        for field, key in STATES.items():
            before = set(prior[field])
            after = {symbol for symbol, rows in assets.items() if rows[rule][key]}
            changes[rule][field] = dict(added=sorted(after - before), missing=sorted(before - after))
    return dict(built_at=market['built_at'], current_window_days=CURRENT_DAYS,
                candidates=len(assets), totals=totals, summary=summary, assets=assets,
                unjudged_with_input=pending, baseline_revision=baseline.get('revision'), changes=changes)

COVERAGE_CSV = 'signal-evidence.csv'
COVERAGE_HORIZONS = (24, 72, 168, 720, 2160)
COVERAGE_FIELDS = ('snapshot_at_utc', 'freshness_window_days', 'symbol', 'rule', 'evidence_status',
                   'checks', 'series_observations', 'latest_input_utc', 'latest_check_utc',
                   *(f'historical_n_{hours}h' for hours in COVERAGE_HORIZONS),
                   *(f'prospective_n_{hours}h' for hours in COVERAGE_HORIZONS))

def coverage_csv_rows(report):
    """A spreadsheet-friendly projection of the same public coverage report."""
    def utc(value):
        return datetime.fromtimestamp(value, timezone.utc).isoformat() if value else ''
    for symbol, assessments in sorted(report['assets'].items()):
        # Prevent spreadsheet formula interpretation of source-supplied ticker strings.
        ticker = "'" + symbol if symbol.startswith(('=', '+', '-', '@', '\t', '\r', '\n')) else symbol
        for rule, row in assessments.items():
            status = ('recent_assessment' if row['current_judged'] else 'historical_assessment' if row['checks']
                      else 'reference_only' if row['input'] else 'no_input')
            yield (report['built_at'], report['current_window_days'], ticker, rule, status, row['checks'],
                   row['series'], utc(row['latest_input']), utc(row['latest_check']),
                   *(row['historical'].get(str(hours), '') for hours in COVERAGE_HORIZONS),
                   *(row['prospective'].get(str(hours), '') for hours in COVERAGE_HORIZONS))


def write_coverage_csv(path, report):
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(COVERAGE_FIELDS)
        writer.writerows(coverage_csv_rows(report))
