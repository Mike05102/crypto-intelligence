"""Fixed rules. Absent inputs leave a rule unevaluated."""
from datetime import datetime, timezone
from math import sqrt
from statistics import mean, median

from ci.network_signals import detect_network, timestamp
from ci.sources import SPECTRUM_LIVE
from ci.turnover import observations as turnover_observations

HORIZONS = (1, 6, 24, 72, 168, 720)
RECOVERY_FEE = .005
OUTCOME_COST_SCENARIO = .005
DAY = 86400
CURRENT_DAYS = 7
HOLDOUT_START = int(datetime(2026, 7, 1, tzinfo=timezone.utc).timestamp())
RULES = {
    'CI-S01': ('出来高急増', 'Volume surge', '直前20日中央値の2倍以上、当日終値変動の絶対値3%以下', 'At least 2× prior 20-day median volume, with close change within ±3%'),
    'CI-S02': ('大口残高増加', 'Large-holder balances', '同一追跡アドレス群の残高が7日で2%以上増加', 'Tracked large-holder cohort balance up at least 2% in 7 days'),
    'CI-S03': ('利用急増', 'Network usage surge', 'アクティブアドレスと、取引件数またはトークン移転件数がともに直前30日中央値の1.5倍以上', 'Active addresses and either native transactions or token transfers both reach 1.5× their prior 30-day medians'),
    'CI-S04': ('評価乖離', 'Network valuation divergence', '時価総額／利用実績が同種5銘柄以上の中央値の半分以下', 'Market cap per usage unit at or below half the median of at least five comparable peers'),
    'CI-S05': ('供給増加', 'Supply increase', '次の7日間の公式放出予定が現在の流通量の1%以上', 'Official releases within 7 days total at least 1% of circulating supply'),
    'CI-S06': ('低迷からの回復', 'Recovery from weakness', '前日が30日高値を15%以上下回り、当日終値が前日までの7日高値を上回る', 'Prior close at least 15% below its 30-day high, then a close above the prior 7-day high'),
    'CI-S07': ('取引所価格差', 'Executable venue spread', '同時刻の板・数量・手数料に基づく実質価格差が0.5%以上', 'At least 0.5% net spread at matching size using synchronized books and fees'),
    'CI-S08': ('上場前後の変化', 'Listing event', '公式発表で各業者の現物取扱開始の日付または時刻を確認', 'Observe an official venue-specific spot opening date or timestamp'),
}


def daily_observations(rows):
    for index, today in enumerate(rows):
        previous = rows[max(0, index - 30):index]
        if not previous or today['end'] - previous[0]['end'] != len(previous) * DAY:
            continue
        if values := volume_measurement(previous[-20:], today):
            yield 'CI-S01', today['end'], values, volume_trigger(values)
        if len(previous) == 30:
            drawdown = previous[-1]['close'] / max(row['close'] for row in previous) - 1
            trigger = max(row['close'] for row in previous[-7:])
            values = dict(drawdown=drawdown, close=today['close'], trigger=trigger)
            yield 'CI-S06', today['end'], values, drawdown <= -.15 and today['close'] > trigger


def daily_events(symbol, rows):
    return [dict(id=rule, symbol=symbol, time=when, values=values)
            for rule, when, values, matched in daily_observations(rows) if matched]


def volume_measurement(previous, today):
    volumes = [row['volume'] for row in previous]
    if len(volumes) != 20 or any(volume is None for volume in volumes) or today['volume'] is None:
        return None
    baseline = median(volumes)
    if baseline:
        return dict(volume_ratio=today['volume'] / baseline, volume=today['volume'], baseline=baseline,
                    close_change=today['close'] / previous[-1]['close'] - 1)


def volume_trigger(values):
    return values['volume_ratio'] >= 2 and abs(values['close_change']) <= .03


def pool_volume(panel, built_at, observe=None):
    rows = panel['rows']
    cutoff = timestamp(built_at)
    published = [timestamp(row['published_at']) for row in rows]
    evaluated = 0
    events = []
    for i in range(20, len(rows)):
        current, known = rows[i], published[i]
        prior = rows[i - 20:i]
        if not current['end'] <= known <= cutoff or max(published[i - 20:i]) > known:
            continue
        if [row['end'] for row in prior] != list(range(current['end'] - 20 * DAY, current['end'], DAY)):
            continue
        values = volume_measurement(prior, current)
        if values is None:
            continue
        evaluated += 1
        matches = volume_trigger(values)
        values.update(volume=current['volume'], swaps=current['swaps'], close=current['close'],
                      window_scope=panel['venue'])
        if observe:
            observe('CI-S01', panel['symbol'], current['end'], values, matches, [panel['source_url']], known,
                    current.get('retrieved_at'))
        if matches:
            events.append(dict(id='CI-S01', symbol=panel['symbol'], time=known, observed_end=current['end'],
                               entry=(known // DAY + 1) * DAY, values=values, venue=panel['venue'],
                               sources=[panel['source_url'], *current['partitions']],
                               retrieved_at=current['retrieved_at']))
            if 'price_symbol' in panel:
                events[-1]['price_symbol'] = panel['price_symbol']
    return evaluated, events


# GCFI gcfi/patterns.py, Wilson score interval.
def wilson(success, count, z=1.959963984540054):
    if not count:
        return None
    p = success / count
    denom = 1 + z*z/count
    center = (p + z*z/(2*count))/denom
    spread = z*sqrt(p*(1-p)/count + z*z/(4*count*count))/denom
    return [max(0., center-spread), min(1., center+spread)]


def close_prices(histories):
    return {symbol: {row['end']: row['close'] for row in (*history.get('outcome_rows', ()), *history['rows'])}
            for symbol, history in histories.items() if history}


def observed_return(event, hours, prices, minimum_start=0, before_exit=None):
    # Start one full bar after detection, so the signal close is not a fill.
    start = event.get('entry', event['time'] + 86400)
    end = start + hours * 3600
    if start <= minimum_start or (before_exit is not None and end >= before_exit):
        return None
    points = prices.get(event.get('price_symbol', event['symbol']), {})
    window = range(start, end + 1, 86400)
    if end not in points or any(point not in points for point in window):
        return None
    entry = points[start]
    value = points[end] / entry - 1
    benchmark = prices.get('BTC', {})
    relative = value - (benchmark[end] / benchmark[start] - 1) if start in benchmark and end in benchmark else None
    return dict(hours=hours, start=start, end=end, entry=entry, exit=points[end], change=value,
                max_adverse=min(points[point] / entry - 1 for point in window), btc_difference=relative)


def evaluate(events, histories, *, from_event=0, before_exit=None, rules=RULES, horizons=HORIZONS):
    prices = close_prices(histories)
    summary = {}
    for rule in rules:
        results = []
        candidates = sorted((event for event in events if event['id'] == rule and event['time'] >= from_event),
                            key=lambda event: (event.get('entry', event['time'] + DAY), event['time'], event['symbol']))
        for hours in horizons:
            outcomes = []
            last_exit = {}
            for event in candidates:
                symbol = event.get('price_symbol', event['symbol'])
                result = observed_return(event, hours, prices, last_exit.get(symbol, 0), before_exit)
                if result is None:
                    continue
                outcomes.append(result)
                last_exit[symbol] = result['end']
            results.append(dict(hours=hours, **outcome_summary(outcomes), net=None, independent=None, prospective=None))
        summary[rule] = results
    return summary


def outcome_summary(outcomes):
    gross = [result['change'] for result in outcomes]
    relative = [result['btc_difference'] for result in outcomes if result['btc_difference'] is not None]
    count = len(gross)
    wins = sum(value > 0 for value in gross)
    average = mean(gross) if count else None
    return dict(count=count, up_probability=wins/count if count else None,
                mean=average, median=median(gross) if count else None,
                max_adverse=min(result['max_adverse'] for result in outcomes) if count else None,
                wilson_95=wilson(wins,count), btc_mean_difference=mean(relative) if relative else None,
                btc_count=len(relative), net_scenario=average - OUTCOME_COST_SCENARIO if count else None)


def joint_recovery(events, histories):
    # The comparison is fixed to usage surges and recovery (same UTC close).
    # Wait for both signals and require non-overlapping outcomes in both periods.
    combination = ('CI-S03', 'CI-S06')
    by_close = {}
    for event in events:
        if event['id'] in combination:
            key = event['symbol'], event.get('observed_end', event['time'])
            by_close.setdefault(key, {}).setdefault(event['id'], event)
    candidates = []
    for (symbol, _), rows in by_close.items():
        if len(rows) != 2 or len({row.get('price_symbol', symbol) for row in rows.values()}) != 1:
            continue
        available = max(row['time'] for row in rows.values())
        entry = max(row.get('entry', row['time'] + DAY) for row in rows.values())
        if available < entry:
            candidates.append(dict(id='joint', symbol=symbol, time=available, entry=entry,
                                   price_symbol=next(iter(rows.values())).get('price_symbol', symbol)))
    candidates.sort(key=lambda row: (row['entry'], row['symbol']))
    early = evaluate(candidates, histories, before_exit=HOLDOUT_START, rules=('joint',),
                     horizons=(24, 72, 168, 720))['joint']
    late = evaluate(candidates, histories, from_event=HOLDOUT_START, rules=('joint',),
                    horizons=(24, 72, 168, 720))['joint']
    qualifying = [dict(hours=a['hours'], early=a, late=b)
                  for a,b in zip(early, late) if min(a['count'], b['count']) >= 10]
    return dict(rules=combination, split=HOLDOUT_START, minimum_per_period=10,
                same_close=len(candidates), early_24h=early[0]['count'], late_24h=late[0]['count'],
                results=qualifying)


def recovery_regimes(events, histories, *, from_event=0, before_exit=None):
    # Fixed subgroup: the trailing BTC close was above its close seven days earlier.
    # Missing contemporaneous BTC data are kept out of both comparison groups.
    covered = []
    prices = close_prices(histories)
    last_exit = {}
    for event in events:
        if event['id'] != 'CI-S06' or event['time'] < from_event or 'btc_7d' not in event.get('values', {}):
            continue
        symbol = event['symbol']
        result = observed_return(event, 24, prices, last_exit.get(symbol, 0), before_exit)
        if result is not None:
            covered.append(event)
            last_exit[symbol] = result['end']
    groups = {
        'all': covered,
        'positive': [event for event in covered if event['values']['btc_7d'] > 0],
        'nonpositive': [event for event in covered if event['values']['btc_7d'] <= 0],
    }
    results = {}
    for label, group in groups.items():
        row, = evaluate(group, histories, rules=('CI-S06',), horizons=(24,))['CI-S06']
        if row['mean'] is not None:
            row['net'] = (1 + row['mean']) * (1 - RECOVERY_FEE) - 1
        results[label] = row
    return results


def annotate_btc_regime(events, prices):
    btc = prices.get('BTC', {})
    for event in events:
        day = event['time']
        baseline = day - 7 * DAY
        if event['id'] == 'CI-S06' and all(point in btc for point in range(baseline, day + 1, DAY)):
            event['values']['btc_7d'] = btc[day] / btc[baseline] - 1


def analyze(market, turnover=()):
    from ci.spike_research import PATTERN_RULES, research

    coverage = {rule: {} for rule in RULES}
    checks = {}

    def observe(rule, symbol, when, values, matched, sources, available=None, retrieved=None):
        row = coverage[rule].setdefault(symbol, dict(first=when, latest=when, checks=0, matches=0, observations={}))
        row['checks'] += 1
        row['matches'] += bool(matched)
        row['first'] = min(row['first'], when)
        if when >= row['latest']:
            row.update(latest=when, values=values, matched=bool(matched), sources=sources,
                       available_at=available, retrieved_at=retrieved)
        row['observations'][when] = dict(time=when, values=values, matched=bool(matched))
        if rule in PATTERN_RULES:
            # Midnight closes belong to the UTC session that just finished.
            by_rule = checks.setdefault((symbol, (when - 1) // DAY), {})
            clock = max(when, available or when)
            existing = by_rule.get(rule)
            if not existing or (when, clock) < existing[:2]:
                by_rule[rule] = (when, clock, bool(matched))

    events = []
    for symbol, series in market['history'].items():
        if not series:
            continue
        for rule, when, values, matched in daily_observations(series['rows']):
            sources = [series['source_url']]
            observe(rule, symbol, when, values, matched, sources, retrieved=series['retrieved_at'])
            if matched:
                events.append(dict(id=rule, symbol=symbol, time=when, values=values,
                                   sources=sources, retrieved_at=series['retrieved_at']))
    pool_count = market_count = 0
    if panel := market.get('dex_activity'):
        checked = {}
        def pool_check(rule, symbol, when, values, matched, sources, available, retrieved):
            checked[when] = (rule, symbol, when, values, matched, sources, available, retrieved)

        pool_count, pool_events = pool_volume(panel, market['built_at'], pool_check)
        narrow_checks = checked.copy()
        checked.clear()
        market_count, market_events = pool_volume(panel['multi_pool'], market['built_at'], pool_check) if panel.get('multi_pool') else (0, [])
        # One test per UTC day. Prefer the wider panel wherever it has a
        # complete baseline, including when its outcome is a non-detection.
        for when, details in {**narrow_checks, **checked}.items():
            observe(*details)
        events.extend(event for event in pool_events if event['observed_end'] not in checked)
        events.extend(market_events)
    for symbol, observed, available, values in turnover_observations(turnover):
        values['window_scope'] = 'reference_turnover'
        matched = volume_trigger(values)
        observe('CI-S01', symbol, observed, values, matched, [SPECTRUM_LIVE], available, available)
        if matched:
            events.append(dict(id='CI-S01', symbol=symbol, time=available, observed_end=observed,
                               entry=(available // DAY + 1) * DAY, values=values,
                               sources=[SPECTRUM_LIVE], scope='reference_turnover'))
    for row in market['spreads'].get('observations', []):
        observe('CI-S07', row['symbol'], row['time'], row['values'],
                row['values']['net_spread'] >= .005, row['sources'], retrieved=row.get('retrieved_at'))
    events.extend(market['spreads']['events'])
    _, network_events = detect_network(market.get('signal_inputs', {}), market['sources'], market['built_at'], observe)
    events.extend(network_events)
    events.sort(key=lambda event: (event['time'], event['symbol'], event['id']))
    evaluated = [rule for rule, symbols in coverage.items() if symbols]
    grouped = {}
    for event in events:
        key = event['id'], event['symbol']
        grouped.setdefault(key, []).append(event)
    for rule, symbols in coverage.items():
        for symbol, row in symbols.items():
            timeline = row.pop('observations')
            row['observations'] = [timeline[stamp] for stamp in sorted(timeline)[-75:]]
            detected = grouped.get((rule, symbol), [])
            # Outcome calculation uses the same non-overlapping windows as
            # the aggregate. A symbol with no outcome has no return estimate.
            price_symbols = {event.get('price_symbol', symbol) for event in detected} | {'BTC'}
            histories = {name: market['history'][name] for name in price_symbols & market['history'].keys()}
            results = evaluate(detected, histories, rules=(rule,),
                               horizons=HORIZONS if detected else (24,))[rule]
            row['performance_24h'] = next(result for result in results if result['hours'] == 24)
            if settled := [result for result in results if result['count']]:
                row['settled'] = settled
                early = evaluate(detected, histories, rules=(rule,), horizons=(24,), before_exit=HOLDOUT_START)[rule][0]
                late = evaluate(detected, histories, rules=(rule,), horizons=(24,), from_event=HOLDOUT_START)[rule][0]
                if early['count'] or late['count']:
                    row['time_split_24h'] = dict(start=HOLDOUT_START, early=early, late=late)
            row['last_detection'] = detected[-1]['time'] if detected else None
    prices = close_prices(market['history'])
    annotate_btc_regime(events, prices)
    for rule in RULES:
        candidates = [event for event in events if event['id'] == rule]
        for event in candidates[-12:]:
            event['outcomes'] = [result for hours in HORIZONS
                                 if (result := observed_return(event, hours, prices)) is not None]
    performance = evaluate(events, market['history'])
    windows = dict(start=HOLDOUT_START,
                   early=evaluate(events, market['history'], before_exit=HOLDOUT_START),
                   late=evaluate(events, market['history'], from_event=HOLDOUT_START))
    recovery = dict(fee=RECOVERY_FEE, split=HOLDOUT_START,
                    early=recovery_regimes(events, market['history'], before_exit=HOLDOUT_START),
                    late=recovery_regimes(events, market['history'], from_event=HOLDOUT_START))
    usage_by_network = {}
    for symbol, observation in market.get('network_activities', {}).items():
        detections = [event for event in events if event['id'] == 'CI-S03' and event['symbol'] == symbol]
        outcome, = evaluate(detections, market['history'], rules=('CI-S03',), horizons=(24,))['CI-S03']
        usage_by_network[symbol] = dict(days=observation['dates'], scope=observation.get('scope'),
                                        chain=observation.get('chain'), detections=len(detections),
                                        count=outcome['count'], mean=outcome['mean'])
    return dict(rules=RULES, evaluated=evaluated, events=events, performance=performance,
                windows=windows, outcome_cost_scenario=OUTCOME_COST_SCENARIO,
                spike_research=research(checks, prices, market.get('price_series_aliases', {}),
                    timestamp(market['built_at']), supplies=market.get('supplies', {})),
                joint_recovery=joint_recovery(events, market['history']),
                recovery_regimes=recovery, pool_volume_windows=pool_count,
                multi_pool_volume_windows=market_count,
                usage_by_network=usage_by_network, coverage=coverage)
