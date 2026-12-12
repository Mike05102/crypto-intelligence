"""Fixed retrospective study of large close-to-close moves, separate from trading rules."""
from ci.signals import DAY, HOLDOUT_START, OUTCOME_COST_SCENARIO, observed_return, outcome_summary, wilson

PATTERNS = (('CI-S01',), ('CI-S02',), ('CI-S03',), ('CI-S04',), ('CI-S06',),
            ('CI-S01', 'CI-S06'), ('CI-S03', 'CI-S06'), ('CI-S03', 'CI-S04'))
PATTERN_RULES = set().union(*PATTERNS)
HORIZONS = (24, 72, 168, 720)
SPIKE = .10
MINIMUM = 10


def group_summary(samples):
    result = outcome_summary(samples)
    hits = sum(sample['change'] >= SPIKE for sample in samples)
    result.update(spikes=hits, spike_probability=hits/len(samples) if samples else None,
                  spike_wilson_95=wilson(hits, len(samples)))
    return result


def compare(candidates, prices, hours, *, start, stop):
    last_exit = {}
    groups = {True: [], False: []}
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
    return dict(matched=group_summary(groups[True]), comparison=group_summary(groups[False]))


def research(checks, prices, aliases, cutoff):
    sessions = {}
    for (symbol, session), by_rule in checks.items():
        instrument = aliases.get(symbol, {}).get('symbol', symbol)
        selected = sessions.setdefault((instrument, session), {})
        for rule, reading in by_rule.items():
            if rule not in selected or reading[:2] < selected[rule][:2]:
                selected[rule] = reading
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
                matched=all(by_rule[rule][2] for rule in rules)))
        candidates.sort(key=lambda row: (row['entry'], row['time'], row['symbol'], row['session']))
        horizons = []
        for hours in HORIZONS:
            early = compare(candidates, prices, hours, start=0, stop=HOLDOUT_START)
            late = compare(candidates, prices, hours, start=HOLDOUT_START, stop=cutoff + 1)
            horizons.append(dict(hours=hours, early=early, late=late,
                                 minimum_met=all(group['count'] >= MINIMUM for period in (early,late) for group in period.values())))
        patterns.append(dict(rules=rules, sessions=len(candidates), matched_sessions=sum(row['matched'] for row in candidates), horizons=horizons))
    return dict(version=1, cutoff=cutoff, split=HOLDOUT_START, spike_return=SPIKE,
                minimum_per_group_per_period=MINIMUM, cost_scenario=OUTCOME_COST_SCENARIO, patterns=patterns)
