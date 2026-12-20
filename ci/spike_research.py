"""Fixed retrospective study of large close-to-close moves, separate from trading rules."""
import json
from pathlib import Path
from statistics import NormalDist

from ci.signals import DAY, HOLDOUT_START, OUTCOME_COST_SCENARIO, observed_return, outcome_summary, wilson

PATTERNS = (('CI-S01',), ('CI-S02',), ('CI-S03',), ('CI-S04',), ('CI-S06',),
            ('CI-S01', 'CI-S06'), ('CI-S03', 'CI-S06'), ('CI-S03', 'CI-S04'),
            ('CI-S02', 'price_weakness'), ('CI-S03', 'stable_supply'))
PATTERN_RULES = {rule for pattern in PATTERNS for rule in pattern if rule.startswith('CI-')}
HORIZONS = {24: (10, 20, 50), 72: (10, 20, 50), 168: (10, 20, 50, 100),
            720: (10, 20, 50, 100), 2160: (100,)}
SPIKE = .10
MINIMUM = 10
PRICE_WEAKNESS = .15
SUPPLY_CHANGE = .01
MOMENTUM_DAYS = 7
MOMENTUM_THRESHOLD = .05
BENCHMARK_RULES = ('CI-S01', 'CI-S02', 'CI-S03')
COMPONENT_COMPARISON = ('CI-S03', 'CI-S06')
COMPONENT_GROUPS = {(True, True): 'both', (True, False): 'usage_only',
                    (False, True): 'recovery_only', (False, False): 'neither'}
# Two directions, two time periods, two comparison groups per contrast.
FAMILY_INTERVALS = len(PATTERNS) * sum(map(len, HORIZONS.values())) * 2 * 2 * 2
ADJUSTED_Z = NormalDist().inv_cdf(1 - .05 / (2 * FAMILY_INTERVALS))
REFERENCE = Path('data/spike-study-benchmark.json')


def replication_summary(patterns):
    eligible = compared = replicated = 0
    for pattern in patterns:
        for horizon in pattern['horizons']:
            if not horizon['minimum_met']:
                continue
            eligible += 1
            early = horizon['early']['contrasts']
            late = horizon['late']['contrasts']
            for threshold, directions in early.items():
                for direction, case in directions.items():
                    holdout = late[threshold][direction]
                    if case is None or holdout is None:
                        continue
                    compared += 1
                    before = case['difference_adjusted_interval']
                    after = holdout['difference_adjusted_interval']
                    if min(before[0], after[0]) > 0 or max(before[1], after[1]) < 0:
                        replicated += 1
    return dict(eligible_pattern_windows=eligible, compared_tails=compared, replicated_tails=replicated)


def group_summary(samples, thresholds):
    result = outcome_summary(samples)
    hits = sum(sample['change'] >= SPIKE for sample in samples)
    result.update(spikes=hits, spike_probability=hits/len(samples) if samples else None,
                  spike_wilson_95=wilson(hits, len(samples)))
    tails = {}
    for threshold in thresholds:
        for direction, sign in (('up', 1), ('down', -1)):
            if threshold == 100 and direction == 'down':
                # Positive closes cannot observe a total loss or a delisting with no price.
                tails.setdefault(threshold, {})[direction] = dict(hits=None, rate=None, wilson_95=None,
                    adjusted_interval=None, estimable=False)
                continue
            occurrences = hits if threshold == 10 and direction == 'up' else sum(
                sign * sample['change'] >= threshold / 100 - 1e-12 for sample in samples)
            tails.setdefault(threshold, {})[direction] = dict(hits=occurrences,
                rate=occurrences/len(samples) if samples else None, wilson_95=wilson(occurrences, len(samples)),
                adjusted_interval=wilson(occurrences, len(samples), ADJUSTED_Z), estimable=True)
    result['tails'] = tails
    return result


def prior_momentum(event, points):
    # The signal's availability time can equal a UTC close. Use only closes
    # strictly before that time, including the same seven-day window each time.
    latest = ((event['time'] - 1) // DAY) * DAY
    first = latest - MOMENTUM_DAYS * DAY
    if any(points.get(day, 0) <= 0 for day in range(first, latest + 1, DAY)):
        return None
    return points[latest] / points[first] >= 1 + MOMENTUM_THRESHOLD


def benchmark_summary(outcomes):
    return dict(outcome_summary(outcomes), gains_10pct=sum(row['change'] + 1e-12 >= SPIKE for row in outcomes))


def compare(candidates, prices, hours, *, start, stop, price_benchmark=False, compare_components=False):
    last_exit = {}
    groups = {True: [], False: []}
    common = []
    signal_entries = []
    price_entries = []
    components = {label: [] for label in COMPONENT_GROUPS.values()} if compare_components else {}
    for event in candidates:
        if not start <= event['time'] < stop:
            continue
        instrument = event['price_symbol']
        result = observed_return(event, hours, prices, last_exit.get(instrument, 0), stop)
        if result is None:
            continue
        # Choose windows chronologically, regardless of match status or outcome.
        last_exit[instrument] = result['end']
        groups[event['matched']].append(result)
        if compare_components:
            components[COMPONENT_GROUPS[event['components']]].append(result)
        if price_benchmark:
            momentum = prior_momentum(event, prices.get(instrument, {}))
            if momentum is None:
                continue
            common.append(result)
            if event['matched']:
                signal_entries.append(result)
            if momentum:
                price_entries.append(result)
    matched = group_summary(groups[True], HORIZONS[hours])
    comparison = group_summary(groups[False], HORIZONS[hours])
    differences = {}
    for threshold in HORIZONS[hours]:
        differences[threshold] = {}
        for direction in ('up', 'down'):
            case, control = (group['tails'][threshold][direction] for group in (matched,comparison))
            if case['rate'] is None or control['rate'] is None:
                differences[threshold][direction] = None
                continue
            low, high = case['adjusted_interval']
            control_low, control_high = control['adjusted_interval']
            differences[threshold][direction] = dict(rate_difference=case['rate'] - control['rate'],
                risk_ratio=case['rate'] / control['rate'] if control['rate'] else None,
                difference_adjusted_interval=[low-control_high, high-control_low],
                ratio_adjusted_interval=[low/control_high, high/control_low if control_low else None])
    report = dict(matched=matched, comparison=comparison, contrasts=differences)
    if price_benchmark:
        report['price_benchmark'] = dict(universe=benchmark_summary(common), signal=benchmark_summary(signal_entries),
                                         momentum=benchmark_summary(price_entries))
    if compare_components:
        report['components'] = {label: dict(outcome_summary(rows),
            gains_10pct=sum(row['change'] >= SPIKE - 1e-12 for row in rows),
            losses_20pct=sum(row['change'] <= -.20 + 1e-12 for row in rows))
            for label, rows in components.items()}
    return report


def research(checks, prices, aliases, cutoff, supplies=None):
    sessions = {}
    for (symbol, session), by_rule in checks.items():
        instrument = aliases.get(symbol, {}).get('symbol', symbol)
        selected = sessions.setdefault((instrument, session), {})
        for rule, reading in by_rule.items():
            if rule not in selected or reading[:2] < selected[rule][:2]:
                selected[rule] = reading
    # These are research qualifiers. Neither creates a formal signal or a score.
    supply_days = {symbol: series['study_days'] for symbol,series in (supplies or {}).items()
                   if series.get('study_days') and series['scope'] in {'eth_total','issued_pow','token_ex_burn'}}
    for (symbol, session), readings in sessions.items():
        close = (session + 1) * DAY
        if 'CI-S02' in readings:
            closes = prices.get(symbol, {})
            prior = range(close - 30 * DAY, close, DAY)
            if all(day in closes for day in prior):
                drawdown = closes[close-DAY] / max(closes[day] for day in prior) - 1
                readings['price_weakness'] = (close, close, drawdown <= -PRICE_WEAKNESS)
        if 'CI-S03' in readings and symbol in supply_days:
            series = supply_days[symbol]
            if all(series.get(day, 0) > 0 for day in range(close - 7 * DAY, close + DAY, DAY)):
                relative = series[close] / series[close - 7 * DAY] - 1
                readings['stable_supply'] = (close, close, abs(relative) <= SUPPLY_CHANGE)
    patterns = []
    for rules in PATTERNS:
        candidates = []
        for (symbol, session), by_rule in sessions.items():
            if any(rule not in by_rule for rule in rules):
                continue
            available = max(by_rule[rule][1] for rule in rules)
            if available > cutoff:
                continue
            candidates.append(dict(symbol=symbol, session=session, time=available,
                entry=(available // DAY + 1) * DAY, price_symbol=symbol,
                matched=all(by_rule[rule][2] for rule in rules),
                components=tuple(bool(by_rule[rule][2]) for rule in rules)))
        candidates.sort(key=lambda row: (row['entry'], row['time'], row['symbol'], row['session']))
        horizons = []
        for hours in HORIZONS:
            use_benchmark = len(rules) == 1 and rules[0] in BENCHMARK_RULES and hours in (24, 168, 720)
            use_components = rules == COMPONENT_COMPARISON and hours == 168
            early = compare(candidates, prices, hours, start=0, stop=HOLDOUT_START,
                            price_benchmark=use_benchmark, compare_components=use_components)
            late = compare(candidates, prices, hours, start=HOLDOUT_START, stop=cutoff + 1,
                           price_benchmark=use_benchmark, compare_components=use_components)
            horizons.append(dict(hours=hours, early=early, late=late,
                                 minimum_met=all(period[group]['count'] >= MINIMUM for period in (early,late)
                                                 for group in ('matched','comparison'))))
        patterns.append(dict(rules=rules, sessions=len(candidates), matched_sessions=sum(row['matched'] for row in candidates), horizons=horizons))
    reference = json.loads(REFERENCE.read_text(encoding='utf-8'))
    usage = next(pattern for pattern in patterns if pattern['rules'] == (reference['rule'],))
    horizon = next(row for row in usage['horizons'] if row['hours'] == reference['hours'])
    reproduced = {name:{group:{'hits':horizon[name][group]['spikes'], 'count':horizon[name][group]['count']}
                        for group in ('matched','comparison')} for name in ('early','late')}
    reference['latest_matches'] = reference['periods'] == reproduced
    return dict(version=2, cutoff=cutoff, split=HOLDOUT_START, spike_return=SPIKE, thresholds=HORIZONS,
                price_benchmark=dict(rules=BENCHMARK_RULES, lookback_days=MOMENTUM_DAYS, threshold=MOMENTUM_THRESHOLD,
                                     round_trip_cost=OUTCOME_COST_SCENARIO),
                qualifiers={'price_weakness': PRICE_WEAKNESS, 'stable_supply': SUPPLY_CHANGE},
                multiple_comparisons=dict(method='bonferroni_wilson', family_intervals=FAMILY_INTERVALS, alpha=.05),
                minimum_per_group_per_period=MINIMUM, cost_scenario=OUTCOME_COST_SCENARIO, patterns=patterns,
                replication=replication_summary(patterns),
                reference_benchmark=reference)
