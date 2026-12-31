"""Bilingual, crawlable reports generated from the published market datasets."""
import csv
import json
from collections import Counter, defaultdict
from datetime import timedelta
from html import escape
from math import isclose, isfinite
from urllib.parse import quote

from ci.asset_pages import write_page
from ci.drawdown_report import drawdown_report
from ci.market_comovement import comovement_report, compute as comovement_data
from ci.listing_breadth import render as listing_breadth_render
from ci.activity_price import report as activity_price_report
from ci.close_extremes import render as close_extremes
from ci.return_windows import report as return_windows_report, compute as return_window_data
from ci.volatility_report import report as volatility_report
from ci.btc_coinlore_daily import report as btc_daily_report
from ci.btc_comovement import render as btc_correlation
from ci.briefing import href, instant, signed, timestamp, JST
from ci.explainer_guides import crosslinks, guide_link, write_explainers
from ci.volume_direction_example import report as volume_direction_case
from ci.planned_access import render as planned_access_projection
from ci.policy import SOURCE_LEDGER
from ci.operators import HISTORICAL_NOTICES, ZAIF_DELIST, BITTRADE_DELIST
from ci.research_context import FOCUS_ASSETS, SPOT_MODES, research_footer, spot_mode_counts
from ci.spike_research import COMPONENT_COMPARISON

PRICE_MOVE_PAGES = {'ja': '/price-move-research/', 'en': '/en/price-move-research/'}
JAPAN_LISTING_PAGES = {'ja': '/japan-crypto-listings/', 'en': '/en/japan-crypto-listings/'}
NEWS_PAGES = {'ja': '/news/', 'en': '/en/news/'}


def table(headers, rows):
    columns = ''.join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = ''.join(f'<tr><th scope="row">{first}</th>'
                   + ''.join(f'<td>{cell}</td>' for cell in cells) + '</tr>'
                   for first, *cells in rows)
    return f'<table class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table>'


def sources(links):
    return '<p>' + ' · '.join(href(url, label) for url, label in links) + '</p>'


def holdout_chart(study, labels, language):
    ja = language == 'ja'
    candidates = []
    for pattern in study['patterns']:
        for window in pattern['horizons']:
            if window['hours'] != 168:
                continue
            minimum = min(window[period][group]['count'] for period in ('early', 'late')
                          for group in ('matched', 'comparison'))
            if minimum >= study['minimum_per_group_per_period']:
                candidates.append((minimum, pattern['rules'], window['late']))
    if not candidates:
        return ''
    _, rules, groups = max(candidates, key=lambda candidate: candidate[0])
    condition = escape(' + '.join(labels[rule] for rule in rules))
    heading = '分割後の7日間で起きた値動き' if ja else 'Seven-day outcomes in the later period'
    note = ('両期間の最小標本数が最も多い条件を選びました。棒は各群の標本に占める割合です。'
            if ja else 'We selected the condition with the largest minimum sample across both periods. Bars show the share within each group.')
    rows = []
    for direction, threshold, title in (('up', 10, '+10%'), ('down', 20, '−20%')):
        title += '以上' if ja else (' or more' if direction == 'up' else ' or worse')
        for key, group_title in (('matched', '該当群' if ja else 'Matched'),
                                 ('comparison', '比較群' if ja else 'Comparison')):
            group = groups[key]
            tail = group['tails'].get(threshold, group['tails'].get(str(threshold), {})).get(direction)
            if not tail:
                continue
            rate = 100 * tail['hits'] / group['count']
            label = f'{title} · {group_title}'
            rows.append(f'<div><dt>{label}</dt><dd><meter aria-label="{label}" min="0" max="100" value="{rate:.4f}"></meter>'
                        f'<span>{rate:.1f}% ({tail["hits"]}/{group["count"]})</span></dd></div>')
    if not rows:
        return ''
    return (f'<figure class="research-chart" id="holdout-chart"><figcaption><strong>{heading}</strong> · {condition}</figcaption>'
            f'<dl>{"".join(rows)}</dl><p>{note}</p></figure>')


def benchmark_tables(study, labels, language):
    settings = study.get('price_benchmark')
    if not settings:
        return ''
    ja = language == 'ja'
    periods = ('分割前', '分割後') if ja else ('Before split', 'After split')
    columns = ('条件と比較方法', '+10%以上', '費用控除後平均', 'BTCとの差（ポイント）') if ja else (
        'Condition and rule', 'Up ≥10%', 'Mean after costs', 'Gap to BTC (pp)')
    sections = []
    for period, label in zip(('early', 'late'), periods):
        rows = []
        for pattern in study['patterns']:
            window = next((row for row in pattern['horizons'] if row['hours'] == 168), None)
            benchmark = window[period].get('price_benchmark') if window else None
            if not benchmark or not benchmark['universe']['count']:
                continue
            condition = labels[pattern['rules'][0]]
            for kind, name in (('signal', 'シグナル' if ja else 'Signal'), ('momentum', '価格のみ' if ja else 'Price only')):
                group = benchmark[kind]
                size, hits = group['count'], group['gains_10pct']
                gain = f'{hits}/{size}' if size else '—'
                net = signed(group['net_scenario']) if size else '—'
                relative = group['btc_mean_difference']
                btc = f'{relative * 100:+.2f} ({group["btc_count"]})' if relative is not None else '—'
                rows.append((escape(f'{condition} · {name}'), gain, net, btc))
        if rows:
            sections.append(f'<h3>{label}</h3>' + table(columns, rows))
    if not sections:
        return ''
    days, threshold, fee = settings['lookback_days'], settings['threshold'], settings['round_trip_cost']
    title = '7日後の値動き · 価格だけの条件と比較' if ja else 'Seven-day outcomes compared with a price-only rule'
    note = (f'同じ銘柄・同じ時点で判定可能な標本が対象です。価格条件は観測直前の{days}日終値騰落率が'
            f'+{threshold:.0%}以上。往復費用は{fee:.1%}を仮定し、BTCとの差の括弧内は比較可能な標本数です。'
            '両条件を満たす標本もあるため、この表だけで予測力の差は判断できません。'
            if ja else
            f'Both rules use the same eligible asset and observation windows. The price-only rule requires a {days}-day '
            f'gain of at least {threshold:.0%} before observation. Costs assume {fee:.1%} round trip. Parentheses give '
            'the paired BTC sample count. Some windows meet both rules, so this table alone cannot establish predictive superiority.')
    return f'<details class="source-details" id="price-baseline"><summary>{title}</summary><p>{note}</p>{"".join(sections)}</details>'


def prospective_results(forward, labels, language):
    ja = language == 'ja'
    rows = []
    for rule, windows in forward.get('statuses', {}).items():
        status = windows.get(168, windows.get('168'))
        if not status or not status['registered']:
            continue
        result = next(row for row in forward['results'][rule] if row['hours'] == 168)
        difference = result['btc_mean_difference']
        paired = f'{difference * 100:+.2f} ({result["btc_count"]})' if difference is not None else '—'
        costs = signed(result['net_scenario']) if result['count'] else '—'
        rows.append((escape(labels[rule]), *(str(status[key]) for key in ('registered', 'waiting', 'missing_prices', 'evaluated')),
                     costs, paired))
    if not rows:
        return ''
    title = '前向き検証 · 登録後7日間の結果' if ja else 'Forward tracking of crypto signals after seven days'
    note = ('登録の次のUTC日足終値を起点に7日間を評価します。評価済み件数は同じ価格系列の期間重複を除いた数です。'
            '費用は往復を仮定し、BTC差は同期間で比較できた組の平均です。括弧内はその組数です。'
            if ja else 'The seven-day return starts at the next UTC daily close after registration. Evaluated windows exclude '
            'overlaps within the same price series. Costs use a round-trip scenario. The BTC gap is the mean paired difference, '
            'with the pair count in parentheses.')
    headers = ('条件', '登録', '待機', '欠測', '評価済み', '費用後平均', 'BTC差（pt）') if ja else (
        'Rule', 'Registered', 'Pending', 'Missing prices', 'Evaluated', 'Mean after costs', 'BTC gap (pp)')
    return (f'<section id="forward-results"><h2>{title}</h2><p>{note}</p>{table(headers, rows)}'
            f'{sources([("/market.json", "前向き検証のデータ（JSON）" if ja else "Forward results data (JSON)")])}</section>')


def component_comparison(study, language):
    ja = language == 'ja'
    window = next((horizon for pattern in study['patterns'] if tuple(pattern['rules']) == COMPONENT_COMPARISON
                   for horizon in pattern['horizons'] if horizon['hours'] == 168), None)
    if not window or 'components' not in window['late']:
        return ''
    names = ('両条件', '利用急増のみ', '回復のみ', 'どちらもなし') if ja else (
        'Both rules', 'Usage surge only', 'Recovery only', 'Neither')
    headings = ('期間・条件', '観測数', '+10%以上', '−20%以下', '費用後平均', 'BTC差（pt）') if ja else (
        'Period and rule', 'Windows', 'Up ≥10%', 'Down ≥20%', 'Mean after costs', 'BTC gap (pp)')
    rows = []
    for period, label in zip(('early', 'late'), ('分割前', '分割後') if ja else ('Before split', 'After split')):
        groups = window[period]['components']
        for group, name in zip(('both', 'usage_only', 'recovery_only', 'neither'), names):
            result = groups[group]
            count = result['count']
            outcomes = [f'{result[key]}/{count}' if count else '—' for key in ('gains_10pct', 'losses_20pct')]
            relative = result['btc_mean_difference']
            btc = f'{relative * 100:+.2f} ({result["btc_count"]})' if relative is not None else '—'
            rows.append((f'{label} · {name}', str(count), *outcomes, signed(result['net_scenario']) if count else '—', btc))
    minimum = study['minimum_per_group_per_period']
    sparse = any(window[period]['components'][group]['count'] < minimum for period in ('early', 'late')
                 for group in ('both', 'usage_only', 'recovery_only'))
    title = '利用急増と価格回復を組み合わせると7日後はどうなるか' if ja else 'Seven-day outcomes for combined usage and recovery signals'
    fee = study['cost_scenario']
    note = (f'両条件を判定できた同じ観測を4群に分け、7日後の上昇・下落を集計します。往復費用は{fee:.1%}の仮定です。'
            'BTC差は同期間の比較で、括弧内は比較可能な件数です。' if ja else
            f'The four groups partition the same eligible observations. Returns use a {fee:.1%} round-trip cost scenario. '
            'The BTC gap uses the same holding dates, with the paired sample count in parentheses.')
    if sparse:
        note += (f' 一部の群は片方の期間で{minimum}件未満です。複合条件による予測精度の改善は未確認です。' if ja else
                 f' Some groups have fewer than {minimum} observations in one period. Predictive improvement remains unverified.')
    return f'<section id="combined-signals"><h2>{title}</h2><p>{note}</p>{table(headings, rows)}</section>'


def large_transfer_report(tape, source, language):
    ja = language == 'ja'
    title = '暗号資産の大口移転 · 取引所への入出金' if ja else 'Large crypto transfers to and from exchanges'
    heading = f'<h2 id="large-exchange-transfers">{title}</h2>'
    if not tape or not source:
        return heading + ('<p>今回の集計では大口移転データを確認できませんでした。</p>' if ja else
                          '<p>Large-transfer data was unavailable for this snapshot.</p>')
    current, prior = (tape['windows'][key] for key in ('7', 'previous_7'))
    rows = []
    for symbol in sorted(current['assets'].keys() | prior['assets'].keys()):
        counts = [period['assets'].get(symbol, {}).get(kind) for period in (current, prior)
                  for kind in ('deposits', 'withdrawals')]
        if any(counts):
            rows.append((escape(symbol), *(f'{count:,}' if count is not None else '—' for count in counts)))
    labels = ('銘柄', '今期入金', '今期出金', '前期入金', '前期出金') if ja else (
        'Asset', 'Latest deposits', 'Latest withdrawals', 'Prior deposits', 'Prior withdrawals')
    threshold = tape['minimum_usd'] // 1_000_000
    note = (f'Bitcoin・Ethereumの公開資料から、1億USD以上の移転を取引単位で集計しました。'
            '「—」は公開資料に該当する記録がない欄です。対象範囲外の移転や、売買・純資金流入の有無はこの表では判断できません。'
            if ja else f'Counts are based on public Bitcoin and Ethereum transfer records worth at least USD {threshold:,} million. '
            'A dash marks an unobserved category. Smaller transfers, trading activity and net flows fall outside this comparison.')
    dates = (f'{current["from_day"]}～{current["through_day"]} と {prior["from_day"]}～{prior["through_day"]}（UTC）' if ja else
             f'{current["from_day"]} to {current["through_day"]} versus {prior["from_day"]} to {prior["through_day"]} (UTC)')
    empty = '<p>対象期間の該当記録は確認できませんでした。</p>' if ja else '<p>No qualifying records were observed in these windows.</p>'
    outcome_rows = []
    directions = {'deposits': ('入金のみ', 'Deposits only'), 'withdrawals': ('出金のみ', 'Withdrawals only'),
                  'both': ('入金と出金', 'Deposits and withdrawals')}
    study = tape.get('next_day_study')
    periods = study['periods'] if study else {'all': dict(tape['windows']['30'], outcomes=tape.get('next_day_outcomes', {}))}
    for symbol, outcomes in sorted(periods['all']['outcomes'].items()):
        for kind, result in outcomes.items():
            relative = result['btc_mean_difference']
            btc = f'{relative * 100:+.2f} ({result["btc_count"]})' if relative is not None else '—'
            average = signed(result['mean']) if result['count'] else '—'
            row = (f'{escape(symbol)} · {directions[kind][int(not ja)]}',
                   f'{result["count"]}/{result["observed_days"]}', average, btc)
            if study:
                split = []
                for label in ('earlier', 'later'):
                    sample = periods[label]['outcomes'].get(symbol, {}).get(kind)
                    split.append(f'{signed(sample["mean"])} ({sample["count"]})' if sample and sample['count'] else '—')
                net = signed(result['net_scenario']) if result['count'] else '—'
                row += (net, *split)
            outcome_rows.append(row)
    follow_through = ''
    if outcome_rows:
        period = periods['all']
        outcome_title = '大口移転が観測された日の翌日リターン' if ja else 'Next-day returns after observed large transfers'
        outcome_labels = ('銘柄・移転', '評価日／観測日', '平均騰落率', 'BTC差（pt）') if ja else (
            'Asset and transfers', 'Priced / observed days', 'Mean return', 'BTC gap (pp)')
        outcome_note = ('同日・同銘柄の移転を1日として数え、その日の終了時点から次のUTC終値までを比較。'
                        '価格欠測日は分母に残し、BTC差の括弧には同日比較の件数を示します。事後集計であり、因果や発注可能時刻は検証していません。'
                        if ja else 'Each asset contributes at most once per UTC day. Returns run from the end of that day to the next UTC close. '
                        'Days without prices stay in the denominator. Parentheses count paired BTC days. These retrospective results do not establish causality or signal availability.')
        dates = f'{period["from_day"]}–{period["through_day"]} UTC'
        if study:
            outcome_labels += ('費用控除後', '前半の平均', '後半の平均') if ja else ('After costs', 'Earlier mean', 'Later mean')
            dates = (f'{dates}（{study["lookback_days"]}日）' if ja else f'{dates} ({study["lookback_days"]} days)')
            cost = study['outcome_cost_scenario']
            midpoint = periods['later']['from_day']
            outcome_note += (f' {midpoint}（UTC）で前後を区切り、括弧は各期間の評価日数です。'
                             f'費用控除後は往復費用{cost:.2%}の仮定です。予測力は未確立です。'
                             if ja else f' Periods split on {midpoint} UTC. Parentheses show priced days per period. '
                             f'The net scenario assumes a {cost:.2%} round-trip cost. Predictive power remains unestablished.')
        follow_through = (f'<h3 id="large-transfer-returns">{outcome_title}</h3>'
                          f'<p>{dates}</p>'
                          f'{table(outcome_labels, outcome_rows)}<p>{outcome_note}</p>')
    return (f'<section>{heading}<p>{dates}</p>{table(labels, rows) if rows else empty}<p>{note}</p>'
            f'{follow_through}{sources([(source["attribution"], "CryptoKeyhole · CC BY 4.0"), ("/market-brief.json", "集計データ（JSON）" if ja else "Aggregated data (JSON)")])}</section>')


def seven_day_window(study, rule):
    return next((window for pattern in study['patterns'] if tuple(pattern['rules']) == (rule,)
                 for window in pattern['horizons'] if window['hours'] == 168), None)


def valuation_evidence(study, language):
    ja = language == 'ja'
    window = seven_day_window(study, 'CI-S04')
    if not window:
        return ''
    title = '利用実績に対して割安に見える銘柄の7日後' if ja else 'Seven-day outcomes for crypto with low valuation relative to usage'
    note = ('時価総額を利用実績で割った値が同種5銘柄以上の中央値の半分以下を目安にしています。'
            '利用指標が比較できる範囲の結果です。適正価値を算定したり、値上がりを予測したりする指標ではありません。' if ja else
            'The rule flags market cap per usage unit at or below half the median of at least five comparable peers. '
            'Observed results cover comparable activity measures. The ratio does not estimate fair value or establish future gains.')
    labels = ('時系列分割後の条件', '標本数', '費用後平均', 'BTC差（pt）') if ja else (
        'Later-period rule', 'Windows', 'Mean after costs', 'BTC gap (pp)')
    rows = []
    for key, label in zip(('matched', 'comparison'), ('該当', '非該当') if ja else ('Matched', 'Comparison')):
        row = window['late'][key]
        relative = row['btc_mean_difference']
        btc = f'{relative * 100:+.2f} ({row["btc_count"]})' if relative is not None else '—'
        rows.append((label, str(row['count']), signed(row['net_scenario']) if row['count'] else '—', btc))
    return f'<section id="crypto-valuation-evidence"><h2>{title}</h2><p>{note}</p>{table(labels, rows)}</section>'


def recovery_regime_evidence(study, rules, language):
    """Present the fixed recovery rule in both periods, rather than selecting a winning window."""
    ja = language == 'ja'
    rule = rules.get('CI-S06')
    window = seven_day_window(study, 'CI-S06')
    minimum = study.get('minimum_per_group_per_period')
    if not (rule and len(rule) > 3 and window and type(minimum) is int and minimum > 0 and
            type(study.get('split')) is int and type(study.get('cutoff')) is int and study['cutoff'] >= study['split'] and
            study.get('multiple_comparisons', {}).get('method') == 'bonferroni_wilson' and
            study['multiple_comparisons'].get('alpha') == .05):
        return ''
    comparisons = {}
    # Require the observed hits, denominators and published adjusted contrast to
    # reconcile. Older/missing estimates are not rendered as zero outcomes.
    for threshold, direction in ((10, 'up'), (20, 'down')):
        readings = []
        for period in ('early', 'late'):
            try:
                data = window[period]
                groups = []
                for kind in ('matched', 'comparison'):
                    group = data[kind]
                    count = group['count']
                    tail = group['tails'].get(threshold, group['tails'].get(str(threshold)))[direction]
                    hits = tail['hits']
                    if not (type(count) is int and type(hits) is int and count > 0 and 0 <= hits <= count):
                        return ''
                    rate = hits / count
                    if not isclose(rate, tail['rate'], rel_tol=1e-10, abs_tol=1e-12):
                        return ''
                    groups.append((hits, count, rate))
                contrast = data['contrasts'].get(threshold, data['contrasts'].get(str(threshold)))[direction]
                difference = groups[0][2] - groups[1][2]
                lo, hi = contrast['difference_adjusted_interval']
                if (not all(isfinite(v) for v in (lo, hi, difference))
                        or not -1 <= lo <= difference <= hi <= 1
                        or not isclose(contrast['rate_difference'], difference, rel_tol=1e-10, abs_tol=1e-12)):
                    return ''
            except (KeyError, TypeError, AttributeError, ValueError):
                return ''
            readings.append((groups, difference, (lo, hi)))
        comparisons[direction] = readings
    up = comparisons['up']
    sign_change = up[0][1] * up[1][1] < 0
    enough = min(group[1] for side in up for group in side[0]) >= minimum
    if sign_change:
        interpretation = ('分割前と分割後で急騰割合の差の符号が逆転しました。後半の成績だけを根拠に一貫した効果があるとは言えません。' if ja else
                          'The observed surge-rate difference changed sign between the two periods. Looking only at the later period would miss the earlier contrast.')
    else:
        interpretation = ('両期間を並べると、後の期間だけでは見えない標本数と割合差の違いを確認できます。' if ja else
                          'Showing both periods exposes changes in sample size and rate differences that the later period alone cannot show.')
    zero = any(lo <= 0 <= hi for _, _, (lo, hi) in up)
    both_positive = all(lo > 0 for _, _, (lo, hi) in up)
    both_negative = all(hi < 0 for _, _, (lo, hi) in up)
    if not enough:
        verdict = (f'再現判定に必要な各群・各期間{study["minimum_per_group_per_period"]}件の標本数を満たしていません。' if ja else
                   f'The sample does not meet the replication requirement of {study["minimum_per_group_per_period"]} windows per group and period.')
    elif zero:
        verdict = ('急騰割合の差は少なくとも一方の多重比較補正区間が0を含みます。両期間で同じ方向の差を示す再現判定には達していません。' if ja else
                   'At least one adjusted interval for the surge-rate difference contains zero, so the same-direction replication criterion is not met.')
    elif both_positive or both_negative:
        verdict = ('急騰割合の補正区間は両期間で0を含まず同方向です。この比較は設定した再現判定を満たしますが、因果や将来の収益を保証しません。' if ja else
                   'Both adjusted surge-rate intervals exclude zero in the same direction, meeting this comparison’s replication criterion; this does not establish causality or future returns.')
    else:
        verdict = ('両期間で同方向の差を示す再現判定には達していません。' if ja else
                   'The same-direction replication criterion is not met.')
    title = '低迷から回復した仮想通貨は7日後に急騰するのか？' if ja else 'Do recoveries from crypto weakness precede seven-day surges?'
    definition = '固定の検証条件：' if ja else 'Fixed rule tested: '
    rows = []
    for direction in ('up', 'down'):
        readings = comparisons[direction]
        event = ('10%以上上昇' if direction == 'up' else '20%以上下落') if ja else ('Gain ≥10%' if direction == 'up' else 'Loss ≥20%')
        for idx, label in enumerate(('該当群', '比較群') if ja else ('Matched', 'Comparison')):
            counts = [result[0][idx] for result in readings]
            rows.append((event + ' · ' + label, *(f'{hits}/{count} ({rate:.2%})' for hits, count, rate in counts)))
        rows.append((event + (' · 割合差（pt）' if ja else ' · rate gap (pp)'),
                     *(f'{result[1]*100:+.2f}' for result in readings)))
        rows.append((event + (' · 補正区間（pt）' if ja else ' · adjusted interval (pp)'),
                     *(f'{result[2][0]*100:+.2f}{" ～ " if ja else " to "}{result[2][1]*100:+.2f}' for result in readings)))
    method = ('割合差は該当群の割合から比較群の割合を引いた値です。補正区間は同時に調べた多数の比較で偶然の差を拾うことを抑えるためのBonferroni法で多重比較を補正した割合差の95%区間です。'
              '価格変化は次のUTC日足終値を起点とした7日後終値の変化（期間中高値ではありません）。'
              '同一価格系列の評価期間が重ならないよう集計した観測数で、銘柄数・売買時の実現損益ではありません。価格変化と手数料・流動性は別です。' if ja else
              'The rate gap is the matched group’s frequency minus the control group’s frequency. The Bonferroni-adjusted 95% difference interval accounts for examining many comparisons. '
              'Price change is measured from the next UTC daily close to the close seven days later, not an intraperiod high. '
              'These are nonoverlapping windows within each price series, not counts of assets or realised trading profit; execution, fees and liquidity are separate.')
    labels = ('7日後の結果', '分割前', '分割後') if ja else ('Seven-day outcome', 'Before split', 'After split')
    data = (href('/spike-research.json', '元の検証データ（JSON）' if ja else 'Underlying study data (JSON)') +
            ' · ' + href(SOURCE_LEDGER, 'データ提供元と利用条件' if ja else 'Data publishers and reuse terms'))
    return (f'<section id="recovery-holdout-evidence"><h2>{escape(title)}</h2>'
            f'<p>{definition}{escape(rule[2 if ja else 3])}</p>'
            f'<p>{"時系列分割" if ja else "Time split"} {timestamp(study["split"], language)} · '
            f'{"集計基準" if ja else "Data cutoff"} {timestamp(study["cutoff"], language)}</p>'
            f'<p>{escape(interpretation)} {escape(verdict)}</p>'
            + table(labels, rows) + f'<p>{escape(method)}</p><p>{data}</p></section>')


def surge_quick_answer(study, language, rules=None):
    """Show fixed historical comparisons before unrelated market research.

    No later-period cherry picking, no outcome rate for an empty denominator,
    and no replication judgment without the published adjusted contrasts.
    """
    ja=language=='ja'
    minimum=study.get('minimum_per_group_per_period')
    if not isinstance(minimum,int) or minimum<=0:return ''
    if not (type(study.get('split')) is int and type(study.get('cutoff')) is int and study['cutoff']>=study['split']):return ''
    policy=study.get('multiple_comparisons',{})
    comparable=policy.get('method')=='bonferroni_wilson' and policy.get('alpha')==.05
    rules=rules or {}
    details=seven_day_evidence(study,rules,language) if rules else ''
    detailed_recovery=recovery_regime_evidence(study,rules,language) if rules else ''
    cards=[]
    for rule,title_en,title_ja,target in [
        ('CI-S01','Volume spike','出来高急増','#volume-surge'),
        ('CI-S03','Network usage surge','ネットワーク利用急増','#usage-vs-momentum'),
        ('CI-S06','Recovery from weakness','下落・低迷からの回復','#recovery-holdout-evidence')]:
        window=seven_day_window(study,rule)
        if window is None:continue
        periods=[];intervals=[];gaps=[];counts=[]
        try:
            for period,period_ja,period_en in [('early','分割前','Before split'),('late','分割後','After split')]:
                data=window[period];groups=[]
                for key in ('matched','comparison'):
                    group=data[key];n=group['count'];tails=group['tails'];hits=tails.get(10,tails.get('10'))['up']['hits']
                    if type(n) is not int or type(hits) is not int or n<0 or not 0<=hits<=n:raise ValueError('Invalid study count')
                    rate=tails.get(10,tails.get('10'))['up'].get('rate')
                    if n and rate is not None and (not isfinite(rate) or not isclose(rate,hits/n,rel_tol=1e-10,abs_tol=1e-12)):raise ValueError('Invalid study frequency')
                    groups.append((hits,n));counts.append(n)
                def fmt(pair):
                    hits,n=pair
                    return f'{hits}/{n} ({hits/n:.1%})' if n else ('評価0件' if ja else '0 evaluated')
                a,b=groups;periods.append(f'<p data-surge-period="{period}" data-matched-hits="{a[0]}" data-matched-count="{a[1]}" data-comparison-hits="{b[0]}" data-comparison-count="{b[1]}"><strong>{period_ja if ja else period_en}</strong> {fmt(a)} <span class="surge-vs">vs</span> {fmt(b)}</p>')
                if a[1] and b[1] and comparable:
                    contrast=(data.get('contrasts',{}).get(10,data.get('contrasts',{}).get('10')) or {}).get('up')
                    if not contrast:continue
                    gap=a[0]/a[1]-b[0]/b[1];lo,hi=contrast['difference_adjusted_interval']
                    if not all(isfinite(x) for x in (gap,lo,hi)) or not -1<=lo<=gap<=hi<=1 or not isclose(contrast['rate_difference'],gap,rel_tol=1e-10,abs_tol=1e-12):raise ValueError('Invalid adjusted contrast')
                    intervals.append((lo,hi));gaps.append(gap)
        except (KeyError,TypeError,AttributeError,ValueError,ZeroDivisionError):continue
        if min(counts)<minimum:
            message=(f'標本不足：各群・各期間{minimum}件が再現判定に必要。急騰しないという意味ではありません。' if ja else f'Insufficient sample: replication requires {minimum} windows per group and period. This does not establish no effect.')
            state='insufficient'
        elif len(intervals)!=2:
            message='補正区間が揃わず、再現判定は未確認。' if ja else 'Replication unverified: adjusted intervals unavailable.';state='unverified'
        elif gaps[0]*gaps[1]<0:
            message='前後で割合差が逆転。後半だけを根拠に予測できません。' if ja else 'The rate gap reversed across periods. The later result alone is not predictive evidence.';state='reversed'
        elif any(lo<=0<=hi for lo,hi in intervals):
            message='補正後の差は少なくとも一方で0を含み、再現判定に未達。' if ja else 'At least one adjusted interval contains zero; the replication criterion is not met.';state='not_replicated'
        elif all(lo>0 for lo,hi in intervals) or all(hi<0 for lo,hi in intervals):
            message='設定した再現条件を満たす。ただし将来の価格や因果は保証しません。' if ja else 'Meets the specified replication criterion, not proof of causality or future prices.';state='replicated'
        else:
            message='両期間の同方向の差は再現判定に未達。' if ja else 'The same-direction replication criterion is not met.';state='not_replicated'
        # A method link is only offered if the existing detailed section would render.
        detailed=details+detailed_recovery
        detail=target if f'id="{target[1:]}"' in detailed else '#surge-study-method'
        label='条件・根拠を見る' if ja else 'Method and evidence'
        cards.append(f'<article data-surge-rule="{rule}" data-surge-status="{state}"><h3>{title_ja if ja else title_en}</h3>{"".join(periods)}<p class="surge-verdict">{escape(message)}</p><p>{href(detail,label)}</p></article>')
    if not cards:return ''
    heading='仮想通貨の急騰の前兆はあるのか？ 3条件の検証結果' if ja else 'What signals precede crypto surges? Start with the evidence'
    lead=('次のUTC確定日足終値から7日後に10%以上上昇した割合。各行の左は条件に該当した観測区間、右は同じ条件を判定できた非該当区間。銘柄数や期間中高値ではありません。' if ja else 'Frequency of gains of at least 10% from the next UTC daily close to the close seven days later. Qualifying versus assessable nonqualifying windows, not asset counts or intraperiod highs.')
    method=('時系列分割と多重比較補正により、たまたま後半だけ当たる条件と一貫した差を区別します。7日後を評価できない観測は欠測として扱います。' if ja else 'The chronological split and multiple-comparison adjustment distinguish a later-period result from a consistent historical contrast. Windows without an evaluable outcome remain missing.')
    return (f'<section id="surge-quick-answer"><h2>{heading}</h2><p>{lead}</p><div class="surge-quick-grid">{"".join(cards)}</div>'
            f'<p id="surge-study-method">{"時系列分割" if ja else "Time split"} {timestamp(study["split"],language)} · {"集計基準" if ja else "Cutoff"} {timestamp(study["cutoff"],language)}. {method} '
            f'{href("/spike-research.json","元データ（JSON）" if ja else "Original study data (JSON)")}</p></section>')


def seven_day_evidence(study, rules, language):
    ja = language == 'ja'
    volume = seven_day_window(study, 'CI-S01')
    sections = []
    if volume and (rule := rules.get('CI-S01')) and len(rule) > 3:
        heading = '出来高急増は仮想通貨の急騰の前兆になるか' if ja else 'Do crypto volume spikes predict a price surge?'
        definition = '検証した条件' if ja else 'Rule tested'
        matched, comparison = (volume['late'][key] for key in ('matched', 'comparison'))
        if matched['count'] and comparison['count']:
            def outcome(group):
                tails = group['tails']
                hits = tails.get(10, tails.get('10'))['up']['hits']
                return f'{hits}/{group["count"]} ({hits / group["count"]:.1%})'

            result = (f'分割後の期間で、7日後に10%以上上昇したのは、出来高急増ありで{outcome(matched)}、'
                      f'同じ条件を判定できた非該当群で{outcome(comparison)}でした。' if ja else
                      f'In the later period, a gain of at least 10% after seven days occurred in {outcome(matched)} '
                      f'of qualifying windows and {outcome(comparison)} of eligible windows without the signal.')
            if min(matched['count'], comparison['count']) < study['minimum_per_group_per_period']:
                result += ' この期間は再現判定に必要な標本数に達していません。' if ja else ' The sample is too small for the replication test.'
        else:
            result = (f'分割後の7日検証は、条件に合う観測が{matched["count"]}件、非該当が{comparison["count"]}件です。'
                      '比較に必要な標本が揃っていないため、急騰の予測力は未確認です。' if ja else
                      f'The later seven-day sample has {matched["count"]} qualifying windows and {comparison["count"]} '
                      'comparison windows. Evidence is insufficient to estimate predictive value.')
        sections.append(f'<h2 id="volume-surge">{heading}</h2><p>{result}</p>'
                        f'<p>{definition} · {escape(rule[2 if ja else 3])}</p>')

    usage = seven_day_window(study, 'CI-S03')
    benchmark = usage['late'].get('price_benchmark') if usage else None
    if benchmark:
        signal, momentum = benchmark['signal'], benchmark['momentum']
        if min(signal['count'], momentum['count']) >= study['minimum_per_group_per_period']:
            heading = 'ネットワーク利用急増と価格だけの条件を比較' if ja else 'Network usage surges compared with price momentum'
            signal_result, momentum_result = (f'{row["gains_10pct"]}/{row["count"]} ({row["gains_10pct"] / row["count"]:.1%})'
                                             for row in (signal, momentum))
            result = (f'分割後に7日で10%以上上昇したのは、ネットワーク利用急増の条件で{signal_result}、'
                      f'過去7日間の価格上昇だけを使った条件で{momentum_result}でした。一部の観測は両方に含まれます。' if ja else
                      f'In the later period, {signal_result} of network usage surge windows and {momentum_result} of '
                      'price-only momentum windows gained at least 10% in seven days. Some observations meet both rules.')
            details = href('#price-baseline', '取引費用を仮定した結果とBTC比較' if ja else 'Cost scenario and BTC comparison')
            sections.append(f'<span id="recovery-vs-momentum"></span><h2 id="usage-vs-momentum">{heading}</h2><p>{result} {details}</p>')
    return ''.join(sections)


def current_rule_coverage(market, language):
    """Distinguish recent formal assessments, historical-only evidence and missing input."""
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    signals = market['signals']
    universe = set(market.get('quote_audit', {}).get('by_asset', {}))
    if not universe:
        return ''
    days = signals.get('current_window_days', 7)
    cutoff = instant(market['built_at']).timestamp()
    start = cutoff - days * 86400
    sections = {'CI-S01':'chart', 'CI-S02':'fundamentals', 'CI-S03':'fundamentals',
                'CI-S04':'fundamentals', 'CI-S05':'fundamentals', 'CI-S06':'chart',
                'CI-S07':'chart', 'CI-S08':'news'}
    rows = []
    for rule, labels in signals['rules'].items():
        observed = {symbol:row for symbol,row in signals['coverage'].get(rule, {}).items()
                    if symbol in universe and row.get('checks', 0) > 0 and 0 < row.get('latest', 0) <= cutoff}
        recent = sorted((symbol for symbol,row in observed.items() if row['latest'] >= start),
                        key=lambda symbol: (-observed[symbol]['latest'], symbol))
        historical = len(observed) - len(recent)
        # Link to genuinely assessed examples, not to hypothetical matches.
        examples = ' · '.join(href(f'{base}#signals/{quote(symbol, safe="")}/{sections[rule]}/{rule}',symbol)
                              for symbol in recent[:3]) or '—'
        rows.append((escape(labels[int(not ja)]), str(len(recent)), str(historical),
                     str(len(universe)-len(observed)), examples))
    title = '直近の判定に使えるデータはどの銘柄にある？' if ja else 'Which assets have recently assessable signal data?'
    note = (f'集計対象は{len(universe)}銘柄。直近{days}日以内に正式な判定が行われた銘柄数と、それ以前の判定のみの銘柄数、正式判定がない銘柄数を分けました。'
            '判定可能はシグナル検出・買い推奨を意味しません。価格や出来高などの参考値があっても、定義した条件を満たすデータがなければ判定なしとなります。'
            'リンクは最近判定が記録された銘柄例を最大3件示します。' if ja else
            f'Across {len(universe)} assets, this table separates formal assessments during the last {days} days, older assessments only, and no formal assessment. '
            'Assessability is not a detected signal, a buy recommendation or proof of current trading availability. Reference prices or turnover alone may not meet the required input definition. '
            'Up to three examples link to recently assessed assets.')
    columns = ('条件',f'直近{days}日','過去のみ','判定なし','銘柄例') if ja else ('Rule',f'Last {days} days','Historical only','No assessment','Examples')
    label = '全銘柄の判定範囲・元データ（JSON）' if ja else 'Full asset-level coverage evidence (JSON)'
    download_label = '銘柄・シグナル別の判定データ（無料CSV）' if ja else 'Download asset-by-rule evidence (CSV)'
    download_note = ('Excel等で銘柄・条件・判定の有無・最新確認日時・評価済み標本数を絞り込めます。空欄は未確認、0は記録上0件です。'
                     if ja else 'Filter by asset, rule, evidence status, latest check time and evaluated sample count in a spreadsheet. Blank means unavailable; 0 means a recorded zero.')
    return (f'<section id="current-rule-coverage"><h2>{title}</h2><p>{escape(note)}</p>'
            + f'<p>{"集計時点" if ja else "Snapshot cutoff"} {timestamp(market["built_at"], language)}</p>'
            + table(columns, rows) + f'<p>{escape(download_note)}</p><p><a href="/signal-evidence.csv" download>{escape(download_label)}</a> · '
            + href('/signal-coverage.json',label) + '</p></section>')


def research_navigation(market,language,links):
    """Keep existing report links together before long tables."""
    ja=language=='ja'
    available=list(dict(links).items())
    if not available:return ''
    cards=[]
    returns=return_window_data(market)
    if returns and "#return-windows" in dict(available):
        count=len(returns['rows']);a,b,c=returns['medians']
        label=(f'{count}/{returns["eligible"]}銘柄：7日中央値{a:+.2%}・30日{b:+.2%}' if ja else
               f'{count}/{returns["eligible"]} assets: median 7d {a:+.2%}, 30d {b:+.2%}')
        cards.append(f'<li>{href("#return-windows",label)} · {timestamp(returns["end"],language)}</li>')
    moves=comovement_data(market)
    if moves and '#shared-down-days' in dict(available) and len(moves.get('breadth',[]))==30:
        n=moves['cohort'];broad=sum(5*r['down']>=4*n for r in moves['breadth'])
        label=(f'同じ{n}銘柄の80%以上が下落：30日中{broad}日' if ja else
               f'{broad} of 30 days: at least 80% of the same {n} assets fell')
        cards.append(f'<li>{href("#shared-down-days",label)} · {timestamp(moves["end"],language)}</li>')
    heading='知りたいことを選ぶ' if ja else 'Find the answer you need'
    label='過去の確定日足から確認できたこと' if ja else 'Findings from completed historical closes'
    card_html=f'<p>{label}</p><ul>{"".join(cards)}</ul>' if cards else ''
    items=''.join(f'<li>{href(url,text)}</li>' for url,text in available)
    return (f'<nav id="research-report-jumps" aria-label="{heading}"><h2>{heading}</h2>{card_html}'
            f'<ul class="search-reports">{items}</ul></nav>')


def price_report_description(market,language):
    """Single focused, factual search description instead of accumulated feature copy."""
    ja=language=='ja'
    data=return_window_data(market)
    if data:
        n=len(data['rows'])
        return (f'仮想通貨の急騰の前兆はある？出来高急増・ネットワーク利用急増・低迷からの回復を、7日後の上昇率と比較群で過去検証。分割前後の標本数・欠測・{n}銘柄の過去騰落率を公開。' if ja else
                f'Crypto surge signals: compare volume spikes, network activity and recovery by seven-day outcomes, samples, missing data and {n}-asset historical returns.')
    return ('仮想通貨の出来高急増後に何が起きたか。急騰・急落を7日後の過去結果、標本数、価格条件、出典で確認。' if ja else
            'What happened after crypto volume spikes? Compare seven-day surge and crash outcomes, sample counts, price-only rules and original sources.')


def price_move_report(market, language, slugs=()):
    study = market['signals']['spike_research']
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    rule_labels = {rule: names[int(not ja)] for rule, names in market['signals']['rules'].items()}
    qualifier_labels = {
        'price_weakness': ('前日終値が30日高値から{:.0%}以上下落', 'Prior close ≥{:.0%} below the 30-day high'),
        'stable_supply': ('7日間の供給量変動が±{:.0%}以内', 'Seven-day supply change within ±{:.0%}'),
    }
    rule_labels.update({rule: qualifier_labels[rule][int(not ja)].format(value)
                        for rule, value in study.get('qualifiers', {}).items()})
    replication = study['replication']
    passed = replication['eligible_pattern_windows']
    comparisons = replication['compared_tails']
    repeated = replication['replicated_tails']
    if ja:
        summary = (f'急騰・急落の前兆として調べた{comparisons}比較のうち、偶然の差を考慮した補正後も、'
                   f'過去の両期間で同じ方向の差を確認できたのは{repeated}件です。'
                   f'検証に必要な標本数を満たした条件と期間の組み合わせは{passed}組でした。')
        labels = ('条件', '7日後に+10%以上', '7日後に−20%以上')
        periods = ('分割前', '分割後')
        heading = '出来高・実需などの条件別に見る7日後の結果'
        legend = '各セルは該当群・比較群の順で、値動きが起きた件数／標本数を示します。'
        method = ('シグナル観測の次のUTC日足終値を起点に、7日後の終値を比較します。'
                  '該当群は条件を満たした観測、比較群は同じ条件を判定できた非該当の観測です。'
                  '欠測は「—」で示し、同一価格系列の評価期間が重ならないように集計しています。')
        limitation = (f'再現判定には、各期間の両群に少なくとも{study["minimum_per_group_per_period"]}件が必要です。'
                      '少数標本や相場環境の変化で割合は大きく変わります。これらは過去の結果であり、'
                      '将来の価格、取引コストや流動性を含む売買成績は保証できません。')
        folio = '時系列分割'
        cutoff = '集計基準'
        data_labels = ('全期間・比較結果（JSON）', 'データ提供元と利用条件')
    else:
        summary = (f'Of {comparisons} comparisons for possible surge and crash signals, {repeated} showed a difference '
                   f'in the same direction in both historical periods after statistical correction. '
                   f'{passed} rule-window pairs had enough observations in both periods.')
        labels = ('Condition', 'Up ≥10% after 7 days', 'Down ≥20% after 7 days')
        periods = ('Before split', 'After split')
        heading = 'Seven-day results by volume, usage and other conditions'
        legend = 'Cells show events / observations for the matched group first, followed by the comparison group.'
        method = ('The baseline is the next UTC daily close after a signal observation. The comparison group '
                  'contains observations that could be evaluated but did not meet the condition. A dash marks missing results. '
                  'Evaluation windows do not overlap within the same price series.')
        limitation = (f'Replication requires at least {study["minimum_per_group_per_period"]} observations '
                      'per group in each period. Small samples and changes in market conditions can move '
                      'these rates significantly. Historical frequencies cannot establish future returns or '
                      'trading performance after fees and liquidity constraints.')
        folio = 'Time split'
        cutoff = 'Data cutoff'
        data_labels = ('All windows and comparison results (JSON)', 'Data sources and reuse terms')
    result = f'<p class="research-answer" data-replicated="{repeated}">{escape(summary)}</p>'
    result += f'<p>{folio} {timestamp(study["split"], language)} · {cutoff} {timestamp(study["cutoff"], language)}</p>'
    question = '急騰や急落を予測できる？' if ja else 'Can these crypto signals predict prices?'
    answer = ('この検証で分かるのは、ある条件の後にどれくらいの頻度で値動きが起きたかです。'
              '「価格だけの条件と比較」で、過去7日の上昇率を使った単純な方法と比べられます。'
              if ja else 'These tests estimate how often a move followed an observable condition. '
              'The price-only comparison shows how the signals performed against a simple seven-day momentum rule, '
              'with a separate BTC benchmark and a round-trip cost scenario.')
    result += surge_quick_answer(study,language,market['signals']['rules'])
    result += f'<h2>{question}</h2><p>{answer}</p>'
    live_link = guide_link(language, 0, '出来高倍率ランキングと実際の急増の見方' if ja else 'turnover ratio ranking and volume-spike checks')
    live_lead = ('今起きている変化を読みたいときは、' if ja else 'If you are looking at a move happening now, start with ')
    result += f'<p>{live_lead}{live_link}{("から。" if ja else ".")}</p>'
    recovery = recovery_regime_evidence(study, market['signals']['rules'], language)
    historical_risk = drawdown_report(market, language)
    comovement = comovement_report(market,language)
    btc_relation = btc_correlation(market,language)
    activity = activity_price_report(market,language)
    windows = return_windows_report(market,language)
    extremes = close_extremes(market,language)
    volatility=volatility_report(market,language,slugs)
    links=[]
    if recovery: links.append(('#recovery-holdout-evidence','低迷からの回復：7日後の上昇・下落比較' if ja else 'Recovery from weakness: seven-day results'))
    if volume_direction_case(market,language): links.append(('#volume-direction-case','出来高2倍と価格方向：GRAM/USDT実例' if ja else 'Observed 2× volume and close direction'))
    if activity: links.append(('#activity-price','出来高増加と価格方向を比較' if ja else 'Activity and price direction'))
    if windows: links.append(('#return-windows','7日・30日・60日騰落率を比較' if ja else '7-, 30- and 60-day returns'))
    if extremes: links.append(('#close-extremes','7日・30日高値・安値更新銘柄' if ja else 'New 7- and 30-day closing highs/lows'))
    if 'id="return-asset-compare"' in windows:
        links.append(('#return-asset-compare','2〜3銘柄の騰落率を選んで比較' if ja else 'Choose two or three asset returns'))
    if 'id="btc-altcoin-return-compare"' in windows:
        links.append(('#btc-altcoin-return-compare','BTCとアルトコインの同日付比較（別配信）' if ja else 'BTC and altcoin returns (separate feeds)'))
    if btc_relation: links.append(('#btc-altcoin-correlation','BTCとアルトコインの相関・同方向日数（別配信）' if ja else 'BTC-altcoin correlations and shared direction (separate feeds)'))
    if historical_risk:
        links.append(('#drawdown-study','30日最大下落と高値への回復率' if ja else 'Drawdown and gain to recover'))
        links.append(('#drawdown-case','銘柄別の高値・安値・必要回復率' if ja else 'Dated highs/lows and required gain by asset'))
    if comovement:
        links.append(('#market-comovement','市場連動性・同時下落' if ja else 'Market comovement and co-declines'))
        if 'id="shared-down-days"' in comovement: links.append(('#shared-down-days','30日で一斉に下落した回数' if ja else 'Days with widespread losses'))
    if volatility: links.append(('#volatility','ボラティリティ・大幅下落日数' if ja else 'Volatility and large-loss days'))
    if 'btc' in slugs and btc_daily_report(market,language):
        btc_path=('/assets/btc/' if ja else '/en/assets/btc/')+'#btc-independent-daily'
        links.append((btc_path,'BTCの別配信確定日足（母集団外）' if ja else 'BTC independent daily reference (outside cohort)'))
    result += research_navigation(market,language,links)
    result += activity + windows + extremes + volatility
    result += current_rule_coverage(market, language)
    result += seven_day_evidence(study, market['signals']['rules'], language)
    result += volume_direction_case(market,language)
    result += historical_risk
    result += btc_relation + comovement
    result += recovery
    result += holdout_chart(study, rule_labels, language)
    result += f'<h2>{heading}</h2><p>{escape(legend)}</p>'
    for period, label in zip(('early', 'late'), periods):
        rows = []
        for pattern in study['patterns']:
            window = next((row for row in pattern['horizons'] if row['hours'] == 168), None)
            if not window:
                continue
            groups = [window[period][key] for key in ('matched', 'comparison')]
            if not any(group['count'] for group in groups):
                continue
            outcomes = []
            for threshold, direction in ((10, 'up'), (20, 'down')):
                counts = []
                for group in groups:
                    tails = group['tails']
                    tail = tails.get(threshold, tails.get(str(threshold), {})).get(direction)
                    counts.append(f'{tail["hits"]}/{group["count"]}' if tail and group['count'] else '—')
                outcomes.append(' · '.join(counts))
            conditions = ' + '.join(rule_labels[rule] for rule in pattern['rules'])
            rows.append((escape(conditions), *outcomes))
        if rows:
            result += f'<h3>{label}</h3>' + table(labels, rows)
    result += benchmark_tables(study, rule_labels, language)
    result += component_comparison(study, language)
    result += valuation_evidence(study, language)
    result += prospective_results(market['signals'].get('forward', {}), rule_labels, language)
    tape = market.get('large_transfers')
    result += large_transfer_report(tape, market.get('sources', {}).get(tape['source_url']) if tape else None, language)
    result += (f'<h2>{"検証方法と限界" if ja else "Method and limitations"}</h2>'
               f'<p>{escape(method)}</p><p>{escape(limitation)}</p>')
    return (result + sources(zip(('/spike-research.json', SOURCE_LEDGER), data_labels))
            + research_footer(language, 'ci/spike_research.py', 'price-move-research'))


LISTING_CSV='/japan-spot-evidence.csv'
LISTING_FIELDS=('symbol','evidence_status','documented_operator_count','documented_order_book_count',
                'documented_dealer_count','documented_brokered_dealer_count','latest_evidence_review',
                'register_retrieved_at','register_source','evidence_source_urls','asset_guide')


def listing_evidence_rows(registry, slugs, origin):
    # Same qualifying individual-account evidence as the human-readable listing
    # report. A missing record is not evidence of unavailable trading.
    reviewed = defaultdict(list)
    for notice in registry['venue_notices']:
        if notice.get('retail_account_source_url'):
            reviewed[notice['symbol']].append(notice)
    for slug in slugs:
        symbol=slug.upper()
        entries=reviewed[symbol]
        modes=spot_mode_counts(entries)
        reviews=[max(n['reviewed_at'],n['retail_account_reviewed_at']) for n in entries]
        urls=sorted({n[k] for n in entries for k in ('source_url','retail_account_source_url') if n.get(k)})
        yield (symbol,'documented' if entries else 'not_documented',
               len({n['operator_id'] for n in entries}) if entries else '',
               *(modes[m] if entries else '' for m in ('order_book','dealer','brokered_dealer')),
               max(reviews,default=''),registry.get('retrieved_at',''),registry['source_url'],
               ' | '.join(urls),origin+'/assets/'+slug+'/')


def write_listing_evidence_csv(output, registry, slugs, origin):
    with (output / LISTING_CSV.lstrip('/')).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(LISTING_FIELDS)
        writer.writerows(listing_evidence_rows(registry,slugs,origin))


def listing_dataset(registry, language, origin):
    ja=language=='ja'
    name='日本の暗号資産・現物取扱資料の確認データ' if ja else 'Documented crypto spot access in Japan'
    description=('金融庁登録一覧と業者の公式資料から個人口座の現物取扱を確認した銘柄別集計。未確認は取引不可を意味しません。'
                 if ja else 'Asset-level counts of official spot-access evidence for individual accounts in Japan. Missing documentation does not mean unavailable trading.')
    return {'@type':'Dataset','@id':origin+JAPAN_LISTING_PAGES['ja']+'#dataset','name':name,'description':description,
            'url':origin+JAPAN_LISTING_PAGES[language],
            'creator':{'@type':'Organization','name':'Crypto Intelligence','url':origin+'/'},
            'isBasedOn':registry['source_url'],'isAccessibleForFree':True,
            'distribution':{'@type':'DataDownload','contentUrl':origin+LISTING_CSV,'encodingFormat':'text/csv'}}


MODE_GROUPS = {
    'both': ('板取引と販売所・仲介を確認', 'Order book and dealer/brokered dealer'),
    'book_only': ('板取引のみ確認', 'Order book evidence only'),
    'dealer_only': ('販売所・仲介のみ確認', 'Dealer/brokered dealer evidence only'),
    'unconfirmed': ('現物方式の資料未確認', 'No spot-mode evidence'),
}


def listing_mode_group(counts):
    """Mutually exclusive asset-level mode evidence (not trading availability)."""
    book = bool(counts.get('order_book'))
    dealer = bool(counts.get('dealer') or counts.get('brokered_dealer'))
    return ('both' if dealer else 'book_only') if book else ('dealer_only' if dealer else 'unconfirmed')


def listing_mode_distribution(groups, language):
    ja = language == 'ja'
    counts = Counter(groups)
    total = sum(counts.values())
    if not total:
        return ''
    book = counts['both'] + counts['book_only']
    heading = '日本で現物板取引の資料を確認できた暗号資産は何銘柄？' if ja else 'How many assets have documented spot order books in Japan?'
    intro = (f'この比較表の{total}銘柄のうち、現物板取引の根拠が揃ったのは{book}銘柄です。'
             f'うち{counts["both"]}銘柄で販売所または仲介販売の資料も確認でき、{counts["book_only"]}銘柄では板取引の資料のみ確認しました。' if ja else
             f'Of the {total} assets in this comparison, {book} have documented spot order books. '
             f'For {counts["both"]}, dealer or brokered dealer evidence was also collected; '
             f'for {counts["book_only"]}, only order-book evidence was collected.')
    note = ('銘柄ごとに1区分へ分類。異なる業者で確認した方式も含めます。'
            '「のみ確認」は未確認の方式を提供していないという意味ではありません。'
            '各銘柄の公式取扱資料・個人口座条件は下の表の業者別根拠で確認できます。'
            '業者数・方式は流動性、費用、安全性、現在の注文可否の指標ではありません。' if ja else
            'Each asset appears in one category. Evidence can come from different operators. '
            '“Only” means only that mode was documented, not that other modes are unavailable. '
            'See the operator-specific listing and individual-account sources in the asset table below. '
            'Modes and operator counts do not establish liquidity, costs, safety or whether orders are currently accepted.')
    columns = ('収録資料による区分', '銘柄数', '構成比') if ja else ('Evidence category', 'Assets', 'Share')
    rows = ''.join(f'<tr data-mode-count-group="{key}" data-mode-count="{counts[key]}">'
                   f'<th scope="row">{escape(label[int(not ja)])}</th><td>{counts[key]}</td>'
                   f'<td>{counts[key]/total:.1%}</td></tr>' for key, label in MODE_GROUPS.items())
    return (f'<section id="listing-mode-summary"><h2>{escape(heading)}</h2><p>{escape(intro)}</p>'
            '<table class="search-report-table"><thead><tr>' +
            ''.join(f'<th scope="col">{escape(label)}</th>' for label in columns) +
            f'</tr></thead><tbody>{rows}</tbody></table><p>{escape(note)}</p></section>')


def searchable_listing_table(headers, rows, language, operator_evidence=()):
    ja = language == 'ja'
    # All assets remain static HTML; filters are optional mobile conveniences.
    columns = ''.join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = ''.join(f'<tr data-listing-search-text="{escape(text, quote=True)}" '
                   f'data-listing-symbol="{escape(symbol, quote=True)}" data-listing-mode="{escape(group, quote=True)}">'
                   f'<th scope="row">{first}</th>' + ''.join(f'<td>{cell}</td>' for cell in cells) + '</tr>'
                   for text, symbol, group, first, *cells in rows)
    label = '銘柄名・ティッカー・業者名で絞り込む' if ja else 'Filter by asset name, ticker or operator'
    placeholder = '例：ビットコイン、BTC、Coincheck' if ja else 'e.g. Bitcoin, BTC, Coincheck'
    mode_label = '確認済みの現物取扱方式' if ja else 'Documented spot mode'
    options = [('all', '全銘柄' if ja else 'All assets'),
               ('book', '板取引の根拠あり（両方式を含む）' if ja else 'Order book documented (including both modes)'),
               *((key, title[int(not ja)]) for key, title in MODE_GROUPS.items())]
    option_html = ''.join(f'<option value="{key}">{escape(title)}</option>' for key, title in options)
    operator_options = '<option value="">'+('全業者（銘柄全体）' if ja else 'All operators (asset-wide)')+'</option>'+''.join(
        f'<option value="{escape(row["id"],quote=True)}">{escape(row["name"])}</option>' for row in operator_evidence)
    operator_label = '特定の業者で確認する' if ja else 'Filter one specific operator'
    note = ('特定業者を選ぶと、その業者の個人口座・銘柄・方式が同時に確認できた資料で絞り込みます。銘柄名または記号を入力できます。全業者では銘柄全体の方式区分。表の業者数は全業者の集計で、選択業者には個別資料を表示します。未確認は取引不可を意味しません。' if ja else
            'Select one operator to match the asset and spot mode in that operator’s individual-account evidence. Search asset names or tickers. All operators uses asset-wide modes. Counts remain asset-wide; the selected operator’s own evidence is shown. Missing evidence does not prove unavailability.')
    return (f'<section id="listing-filter" hidden><label for="listing-query">{escape(label)}</label>'
            f'<input id="listing-query" type="search" autocomplete="off" placeholder="{escape(placeholder, quote=True)}">'
            f'<label for="listing-operator">{operator_label}</label><select id="listing-operator">{operator_options}</select>'
            f'<label for="listing-mode">{escape(mode_label)}</label><select id="listing-mode">{option_html}</select>'
            f'<p id="listing-count" role="status" aria-live="polite"></p><p>{escape(note)}</p></section>'
            f'<table id="listing-assets" class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table>'
            '<script type="module" src="/listing-filter.mjs"></script>')


def documented_operator_details(entries, operators, symbol, language):
    """Show which registered operators have the same evidence used for the counts."""
    ja = language == 'ja'
    names = {row['id']: row['name'] for row in operators}
    grouped = defaultdict(list)
    for row in entries:
        if row.get('retail_account_source_url') and row['operator_id'] in names:
            grouped[row['operator_id']].append(row)
    if not grouped:
        return ''
    items = []
    for operator_id, records in sorted(grouped.items(), key=lambda item: names[item[0]]):
        modes = set().union(*(set(row['modes']) for row in records))
        labels = '・'.join(label[int(not ja)] for mode, label in SPOT_MODES.items() if mode in modes)
        guides = sorted({row['retail_account_source_url'] for row in records})
        listing = sorted({row['source_url'] for row in records if row.get('source_url')})
        references = [href(url, ('取扱資料' if ja else 'Listing evidence') + f' {i}')
                      for i, url in enumerate(listing, 1)]
        references += [href(url, ('口座条件' if ja else 'Account terms') + f' {i}')
                       for i, url in enumerate(guides, 1)]
        group=listing_mode_group({mode:mode in modes for mode in SPOT_MODES})
        items.append(f'<li data-listing-operator-id="{escape(operator_id,quote=True)}" data-listing-operator-mode="{group}"><strong>{escape(names[operator_id])}</strong> · {escape(labels)}<br>'
                     + ' · '.join(references) + '</li>')
    label = (f'{symbol}を取り扱う確認済み業者' if ja else f'Documented operators for {symbol}')
    note = ('資料上の取扱です。現在の注文可否や口座条件は各社公式案内で確認してください。'
            if ja else 'Documented access only; verify current order availability and account terms with each operator.')
    return (f'<details data-listing-operators="{escape(symbol)}"><summary>{escape(label)}</summary>'
            + '<ul>' + ''.join(items) + f'</ul><p>{escape(note)}</p></details>')


def multi_asset_evidence(reviewed, operators, slugs):
    """Individual-account spot evidence, keyed by operator and symbol."""
    known = set(slug.upper() for slug in slugs)
    names = {operator['id']: operator['name'] for operator in operators}
    result = {}
    for row in reviewed:
        symbol, operator_id = row['symbol'], row['operator_id']
        modes = set(row['modes']) & SPOT_MODES.keys()
        if symbol not in known or operator_id not in names or not modes or not row.get('retail_account_source_url'):
            continue
        # Match each route separately; do not infer an operator's order-book
        # support from another operator's dealer documentation.
        operator = result.setdefault(operator_id, {'id': operator_id, 'name': names[operator_id], 'assets': {}})
        asset = operator['assets'].setdefault(symbol, {})
        urls = {url for key in ('source_url', 'retail_account_source_url')
                if (url := row.get(key)) and url.startswith('https://')}
        for mode in sorted(modes):
            asset[mode] = sorted(set(asset.get(mode, ())) | urls)
    return sorted(result.values(), key=lambda row: (row['name'],row['id']))


def multi_asset_matches(evidence, symbols, mode):
    symbols = tuple(dict.fromkeys(symbols))
    return [operator for operator in evidence if len(symbols) >= 2 and all(
        (bool(operator['assets'].get(symbol, {}).get('order_book'))
         if mode == 'book' else any(operator['assets'].get(symbol, {}).values()))
        for symbol in symbols)]


def multi_asset_coverage_plan(evidence,symbols,mode):
    """Coverage of selected ticker symbols only, using the same official evidence."""
    from itertools import combinations
    symbols=list(dict.fromkeys(symbols))
    if len(symbols)<2 or mode not in ('book','all'):return None
    rows=[]
    for operator in evidence:
        assets={}
        for symbol in symbols:
            modes=operator['assets'].get(symbol,{})
            urls=modes.get('order_book',[]) if mode=='book' else sorted({url for links in modes.values() for url in links})
            if urls:assets[symbol]=urls
        if assets:rows.append(dict(id=operator['id'],name=operator['name'],assets=assets))
    counts={symbol:sum(symbol in row['assets'] for row in rows) for symbol in symbols}
    complete=sum(len(row['assets'])==len(symbols) for row in rows)
    pairs=[]
    if not complete:
        for a,b in combinations(rows,2):
            if set(a['assets'])|set(b['assets'])==set(symbols):
                pairs.append((a,b))
    return dict(symbols=symbols,counts=counts,complete=complete,pair_count=len(pairs),examples=pairs[:3],
                missing=[s for s in symbols if not counts[s]])


def coverage_plan_html(plan,language):
    ja=language=='ja'
    empty='異なる2銘柄以上を選択してください。' if ja else 'Choose at least two distinct assets.'
    if plan is None:return f'<p>{empty}</p>'
    counts=' · '.join(f'{escape(s)} {n}{"社" if ja else " operators"}' for s,n in plan['counts'].items())
    result=(f'<p data-selection-coverage="{len(plan["symbols"])}" data-complete="{plan["complete"]}" data-pairs="{plan["pair_count"]}">'
            + ('各銘柄の資料数：' if ja else 'Documented operators per asset: ')+counts+'</p>')
    if plan['complete']:
        result+=f'<p>{("1社で全銘柄を確認できるため、2社の組合せ探索は不要です。" if ja else "A single operator covers the selection in the evidence; pair search is unnecessary.")}</p>'
    else:
        result+=f'<p>{("1社で揃う資料なし。2社の組合せで全銘柄を確認：" if ja else "No complete single operator in evidence. Complete two-operator combinations: ")}{plan["pair_count"]}{"組。" if ja else "."}</p>'
        if plan['missing']:
            result+=f'<p>{("この方式で資料を確認できない銘柄：" if ja else "Assets with no evidence in this mode: ")}{escape(" / ".join(plan["missing"]))}</p>'
        if plan['examples']:
            result+='<ul>' + ''.join('<li><details><summary>'+escape(a['name']+' ＋ '+b['name'])+'</summary><ul>'+
                ''.join('<li>'+escape(row['name']+' · '+symbol)+' · '+ ' · '.join(href(url,('公式資料' if ja else 'Official evidence')+f' {i}') for i,url in enumerate(urls,1))+'</li>'
                        for row in (a,b) for symbol,urls in row['assets'].items())+'</ul></details></li>' for a,b in plan['examples'])+'</ul>'
    result+=('<p class="market-meta">'+('例は業者名順で最大3組。銘柄記号・個人口座・選択した現物方式の資料のみ。未確認は取引不可を意味せず、口座開設・取引を推奨しません。'
              if ja else 'Up to three examples in operator-name order. Evidence is limited to the selected ticker symbols, individual accounts and spot mode. Missing evidence does not mean unavailable trading. No account or trading recommendations.')+'</p>')
    return result


def multi_asset_compare(reviewed, operators, slugs, language):
    """Static, indexable worked example plus optional selector for any assets."""
    ja = language == 'ja'
    symbols = sorted(set(slug.upper() for slug in slugs))
    evidence = multi_asset_evidence(reviewed, operators, slugs)
    example = [symbol for symbol in ('BTC', 'ETH', 'XRP') if symbol in symbols]
    if len(example) < 2:
        example = symbols[:3]
    if len(example) < 2 or not evidence:
        return ''
    matched = multi_asset_matches(evidence, example, 'book')
    joined = ' / '.join(example)
    heading = '複数の仮想通貨を1つの国内取引所で扱える？' if ja else 'Which Japan exchanges cover several cryptocurrencies in one account?'
    example_text = (f'{joined}の全銘柄について同じ業者の現物板取引・個人口座の資料を確認できたのは{len(matched)}業者です。'
                    if ja else f'We found individual-account spot order-book evidence for all of {joined} at {len(matched)} operators.')
    note = ('2〜3銘柄と取引方式を選び、すべての銘柄について同じ業者の公式資料が揃っているか確認できます。'
            '資料未確認は取引不可を意味しません。口座条件、現在の注文可否・手数料は最新の公式案内で確認してください。'
            '掲載順は業者名順であり、おすすめ順ではありません。' if ja else
            'Choose two or three assets and a trading mode to find operators with official evidence for every selected asset. '
            'Missing evidence does not establish unavailability. Verify current order availability, account terms and fees with each operator. '
            'Operators are ordered by name, not ranked or recommended.')
    source_label = '公式資料' if ja else 'Official evidence'
    def items(rows):
        if not rows:
            return '<li>' + ('該当資料なし' if ja else 'No matching evidence') + '</li>'
        return ''.join('<li><details><summary><strong>' + escape(row['name']) + '</strong></summary><ul>' + ''.join(
            '<li>' + escape(symbol) + ' · ' + ' · '.join(href(url, f'{source_label} {index}')
                                                        for index, url in enumerate(row['assets'][symbol]['order_book'], 1))
            + '</li>' for symbol in example) + '</ul></details></li>' for row in rows)
    options = ''.join(f'<option value="{escape(symbol, quote=True)}">{escape(symbol)}</option>'
                      for symbol in symbols)
    controls = []
    for i in range(3):
        name = f'銘柄 {i+1}' if ja else f'Asset {i+1}'
        none = f'<option value="">{("指定なし" if ja else "None")}</option>' if i == 2 else ''
        selected = example[i] if i < len(example) else ''
        opts = (none + options).replace(f'value="{escape(selected, quote=True)}"', f'value="{escape(selected, quote=True)}" selected', 1)
        controls.append(f'<label for="listing-compare-{i}">{name}</label><select id="listing-compare-{i}">{opts}</select>')
    controls.append(f'<label for="listing-compare-mode">{("取引方式" if ja else "Trading mode")}</label>'
                    f'<select id="listing-compare-mode"><option value="book">{("現物板取引" if ja else "Spot order book")}</option>'
                    f'<option value="all">{("現物取引（全方式）" if ja else "Any spot mode")}</option></select>')
    payload = escape(json.dumps(evidence, ensure_ascii=False, separators=(',', ':'),sort_keys=True), quote=True)
    return (f'<section id="listing-compare" data-evidence="{payload}"><h2>{escape(heading)}</h2><p>{escape(note)}</p>'
            f'<div id="listing-compare-controls" hidden>{"".join(controls)}</div>'
            f'<p id="listing-compare-count" role="status" aria-live="polite">{escape(example_text)}</p>'
            f'<ul id="listing-compare-results">{items(matched)}</ul>'
            f'<section id="listing-selection-plan"><h3>{"1社で揃わない場合も確認" if ja else "Check alternatives when one operator is insufficient"}</h3>'
            f'<div id="listing-selection-plan-result" aria-live="polite">{coverage_plan_html(multi_asset_coverage_plan(evidence,example,"book"),language)}</div></section></section>')


def listing_access_distribution(by_asset, slugs, language):
    """Show how independently documented spot access is distributed, not a liquidity ranking."""
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    groups = {0: [], 1: [], 2: [], 5: []}
    for slug in dict.fromkeys(slugs):
        symbol = slug.upper()
        providers = {row['operator_id'] for row in by_asset.get(symbol, ())
                     if set(row['modes']) & SPOT_MODES.keys()}
        size = len(providers)
        groups[0 if size == 0 else 1 if size == 1 else 2 if size < 5 else 5].append(slug)
    labels = {0: '資料未確認' if ja else 'No operator evidence',
              1: '1業者' if ja else '1 operator',
              2: '2〜4業者' if ja else '2–4 operators',
              5: '5業者以上' if ja else '5 or more operators'}
    total = sum(map(len, groups.values()))
    if not total:
        return ''
    title = '国内の取引先の選択肢はどれくらいある？' if ja else 'How many documented spot-access options are there?'
    explanation = (f'比較対象{total}銘柄のうち、現物取扱と個人口座の公式資料が1業者でのみ揃ったのは{len(groups[1])}銘柄、2業者以上は{len(groups[2])+len(groups[5])}銘柄です。'
                   '同じ業者の販売所と板取引は1業者として数えています。'
                   '1業者に限ることや資料未確認は、他に取扱業者がないことを意味しません。'
                   '業者数は流動性・手数料・安全性・取扱継続を示す指標ではありません。' if ja else
                   f'Of {total} assets in the directory, {len(groups[1])} have documented retail spot access at only one reviewed operator; '
                   f'{len(groups[2])+len(groups[5])} have evidence at two or more. Dealer and order-book services at the same operator count once. '
                   'A single documented operator or no collected evidence does not prove that no other operator offers the asset. '
                   'Venue count is not a measure of liquidity, fees, safety or continuity of access.')
    rows = [(escape(labels[k]), str(len(groups[k])), f'{len(groups[k])/total:.1%}') for k in groups]
    links = [href(f'{base}assets/{slug}/#spot-access', slug.upper()) for slug in groups[1]]
    if not links:
        single = ''
    else:
        label = '取扱根拠が1業者の銘柄を確認する' if ja else 'Review the assets with evidence at one operator'
        single = f'<details><summary>{label}</summary><p>' + ' · '.join(links) + '</p></details>'
    return (f'<section id="spot-access-distribution"><h2>{title}</h2><p>{escape(explanation)}</p>'
            + table(('確認業者数', '銘柄数', '構成比') if ja else ('Documented operators', 'Assets', 'Share of directory'), rows)
            + single + '</section>')


def planned_delisting_schedule(language):
    """Compare announced trading and transfer cutoffs; no claim of future completion."""
    ja = language == 'ja'
    heading = '暗号資産の取扱廃止予定：Zaif・ビットトレード（2027年）' if ja else 'Planned crypto delistings: Zaif and BitTrade (2027)'
    intro = ('2026年12月27日確認。取引停止・送金締切・取扱廃止は同じ日時とは限りません。下記は各社の発表時点の予定（日本時間）で、現時点の注文・出金を保証しません。'
             if ja else 'Reviewed December 27, 2026. Trading, transfer and delisting dates can differ. These are announced schedules (JST), not guarantees of current orders or withdrawals.')
    rows = [
        ('BitTrade COT・XYM', 'BitTrade COT / XYM', BITTRADE_DELIST,
         '2027/1/20 15:00：現物取引・入出金終了予定', 'Jan 20 2027, 15:00: spot trading and transfers scheduled to end',
         '同時刻に取扱廃止予定。残存分の円換金は2/1以降予定。', 'Delisting scheduled at same time. Residual JPY conversion planned from Feb 1.'),
        ('Zaif COT', 'Zaif COT', ZAIF_DELIST,
         '販売所は12/17から停止。板は1/22 13:00終了予定。', 'Dealer suspended since Dec 17. Order book planned to end Jan 22, 13:00.',
         '入金1/21 15:00、通常出金・取扱2/3 13:00終了予定。', 'Deposits Jan 21, 15:00; normal withdrawal and handling Feb 3, 13:00.'),
        ('Zaif MONA', 'Zaif MONA', ZAIF_DELIST,
         '販売所は8/6から停止。板は1/22 13:00終了予定。', 'Dealer suspended since Aug 6. Order book planned to end Jan 22, 13:00.',
         '入金停止中。出金は12/25 16:00以降順次再開の告知（再停止あり）。通常出金・取扱2/3 13:00終了予定。', 'Deposits suspended. Withdrawal restart announced from Dec 25, 16:00, subject to interruption. Normal withdrawal and handling Feb 3, 13:00.'),
        ('Zaif XCP', 'Zaif XCP', ZAIF_DELIST,
         '販売所対象外。板は1/22 13:00終了予定。', 'No dealer service. Order book planned to end Jan 22, 13:00.',
         '入金1/21 15:00、通常出金・取扱2/3 13:00終了予定。', 'Deposits Jan 21, 15:00; normal withdrawal and handling Feb 3, 13:00.'),
        ('Zaif SKEB', 'Zaif SKEB', ZAIF_DELIST,
         '販売所は1/21 15:00までに終了予定（確定日要確認）。板は1/22 13:00終了予定。', 'Dealer ends by Jan 21, 15:00 (exact date pending). Order book planned to end Jan 22, 13:00.',
         '入金12/24 15:00停止。出金申請1/25 14:00、処理2/1 15:00、取扱2/3 13:00終了予定。', 'Deposits stopped Dec 24, 15:00. Withdrawal requests Jan 25, 14:00; processing Feb 1, 15:00; delisting Feb 3, 13:00.'),
    ]
    labels = ('業者・対象銘柄', '売買の停止と予定', '入出金・廃止予定') if ja else ('Operator and asset', 'Trading stops and plans', 'Transfers and delisting plans')
    cells = [(href(r[2], r[0 if ja else 1]), escape(r[3 if ja else 4]), escape(r[5 if ja else 6])) for r in rows]
    note = ('Zaifは新規出金先への出金受付を停止中と12/25告知で再掲しています。期限経過は実施確認ではなく、確認済み取扱集計からは停止予定時刻以降の方式を除外します。未処理資産の扱い・変更は最新の公式告知を確認してください。'
            if ja else 'Zaif reiterated its pause on withdrawals to new destinations on Dec 25. A passed cutoff is not confirmation of completion; we exclude affected modes from documented access after the announced time pending review. Check official notices for residual assets and schedule changes.')
    return (f'<section id="planned-delisting-2027"><h2>{escape(heading)}</h2><p>{escape(intro)}</p>'+table(labels,cells)
            +f'<p>{escape(note)} {href("https://jvcea.or.jp/information/statistics-reports/20261225-001/", "JVCEAのZaif廃止告知" if ja else "JVCEA Zaif delisting notice")}</p></section>')


def year_end_withdrawal_schedule(language):
    """A dated comparison of eight official 2026–27 JPY service schedules (JST)."""
    ja = language == 'ja'
    rows = [
        ('BTCBOX', 'BTCBOX', 'https://blog.btcbox.jp/?p=18966',
         '12月28日14:00が年内最終受付、12月29日〜1月3日は日本円出金休止',
         'Last year-end request Dec 28, 14:00; JPY withdrawals paused Dec 29–Jan 3',
         '締切を過ぎた出金は1月4日以降順次反映。暗号資産出庫は1月4〜5日に順次処理',
         'Later JPY requests reflected from Jan 4; crypto withdrawals processed Jan 4–5',
         '11月25日', 'Nov 25'),
        ('SBI VCトレード', 'SBI VC Trade', 'https://www.sbivc.co.jp/newsview/u4icihgqhg',
         '12月30日 07:00までに申請完了', 'Complete request by Dec 30, 07:00',
         '以降は1月4日から順次対応', 'Later requests handled from Jan 4',
         '12月15日', 'Dec 15'),
        ('Coincheck', 'Coincheck', 'https://corporate.coincheck.com/news/Ms9AIDAC',
         '12月30日 09:00を境に振込日が変わる', 'Dec 30, 09:00 is the transfer cutoff',
         '締切までの申請は12月30日から振込、以降は1月4日から。銀行や確認状況により遅延あり',
         'Transfers start Dec 30 for requests by the cutoff; later requests from Jan 4. Bank and account checks can delay receipt.',
         '12月16日', 'Dec 16'),
        ('bitFlyer', 'bitFlyer', 'https://bitflyer.com/pub/20261218-Year-end-and-New-Year-Holiday-Operating-Schedule-ja.pdf',
         '12月28〜30日は通常処理、12月31日〜1月3日は受付のみ', 'Normal processing Dec 28–30; request-only Dec 31–Jan 3',
         '休止中の申請は1月4日以降、混雑によっては翌営業日以降になる',
         'Requests during the pause are reflected from Jan 4; delays may extend to later bank business days.',
         '12月18日', 'Dec 18'),
        ('GMOコイン', 'GMO Coin', 'https://coin.z.com/jp/news/2026/12/16905/',
         '通常・大口出金とも通常営業（1月2日09:00〜11:00に定期メンテ予定）', 'Normal and large withdrawals generally operate as usual; scheduled maintenance Jan 2, 09:00–11:00',
         '12月31日〜1月3日は銀行により1月4日着金の場合あり。大口の1振込は1億円未満',
         'Dec 31–Jan 3 receipts may be delayed until Jan 4 depending on the receiving bank. Large withdrawals are limited to less than JPY100m per transfer during the holiday.',
         '12月18日', 'Dec 18'),
        ('bitbank', 'bitbank', 'https://bitbank.cc/blog/articles/544215134',
         '12月29日〜1月3日も日本円の出金手続きは通常営業',
         'Normal JPY withdrawal service Dec 29–Jan 3',
         '受取銀行の稼働状況次第で1月4日の着金。サポート窓口は12月29日〜1月3日休業',
         'Receipt may be Jan 4 depending on the bank; customer support closed Dec 29–Jan 3',
         '12月21日', 'Dec 21'),
        ('Zaif', 'Zaif', 'https://corp.zaif.jp/info/-new-year-schedule-2026-2027',
         '12月29日23:59までの申請は原則12月30日処理', 'Requests through Dec 29, 23:59 are generally processed Dec 30',
         '12月30日〜1月3日の申請は1月4日以降。前日までの申請も確認状況で年明けとなる場合あり',
         'Requests on Dec 30–Jan 3 are handled Jan 4 or later. Even earlier requests can be delayed pending checks.',
         '12月22日', 'Dec 22'),
        ('ビットトレード', 'BitTrade', 'https://support.bittrade.co.jp/hc/ja/articles/64655471932185-2026-12-18-%E5%B9%B4%E6%9C%AB%E5%B9%B4%E5%A7%8B%E3%81%AE%E5%96%B6%E6%A5%AD%E3%81%AB%E3%81%A4%E3%81%84%E3%81%A6',
         '12月25日09:00〜1月4日09:00の申請は金額にかかわらず1日1回。1,000万円未満は原則即時処理。1,000万円以上は12月30日09:00より前が年内処理対象',
         'One request per day from Dec 25, 09:00 to Jan 4, 09:00. Below JPY10m generally processed immediately; JPY10m or more must be requested before Dec 30, 09:00 for year-end processing.',
         '1,000万円以上の12月30日09:00以降は1月4日から。確認や銀行都合により少額でも年明けとなる場合あり',
         'JPY10m+ requests at or after Dec 30, 09:00 are processed from Jan 4. Checks and receiving bank hours can delay even smaller withdrawals.',
         '12月18日', 'Dec 18'),
    ]
    heading = '仮想通貨取引所の年末年始の日本円出金比較（2026–2027）' if ja else 'Japan crypto exchanges: year-end JPY withdrawals (2026–2027)'
    intro = ('取引ができても銀行口座に円が届くとは限りません。8社の公式発表（6社は12月27日、BTCBOX・bitbankは12月31日確認）を比較。申請・処理・着金は別です。時刻は日本時間です。'
             if ja else 'Trading availability does not guarantee yen will reach a bank account. Eight operator announcements (six reviewed Dec 27, BTCBOX and bitbank reviewed Dec 31, 2026). Requests, processing and bank receipt are distinct. All times are JST.')
    holiday_answer = ('12月31日〜1月3日：GMOコインとbitbankは通常処理予定、ビットトレードは1,000万円未満で原則即時処理。BTCBOX・SBI VCトレード・Coincheck・bitFlyer・Zaifは年明け対応。受取銀行や審査、メンテナンスによる遅れは別に確認してください。'
                      if ja else 'Dec 31–Jan 3: GMO Coin and bitbank plan normal processing; BitTrade generally processes requests below JPY10m immediately. BTCBOX, SBI VC Trade, Coincheck, bitFlyer and Zaif resume processing in January. Bank hours, checks and maintenance may delay receipt.')
    labels = ('取引所・発表日', '申請・営業日程', '処理・着金の注意') if ja else ('Exchange and announcement date', 'Request and operating schedule', 'Processing and receipt')
    cells = [(href(row[2], row[0] if ja else row[1]) + ' (' + row[7 if ja else 8] + ')',
              escape(row[3 if ja else 4]), escape(row[5 if ja else 6])) for row in rows]
    note = ('年内に必要な資金がある場合は、各社の最新案内と銀行の営業状況を確認し、境界時刻には余裕を持ってください。上表は銀行着金の保証ではなく、暗号資産そのものの送付日程とも異なります。'
            if ja else 'For funds needed before year-end, check the latest operator notice and receiving bank hours before the cutoff. These schedules do not guarantee bank receipt and do not cover crypto transfers.')
    return (f'<section id="year-end-withdrawals-2026"><h2>{escape(heading)}</h2><p>{escape(intro)}</p>'
            + f'<p class="research-answer">{escape(holiday_answer)}</p>' + table(labels, cells) + f'<p>{escape(note)}</p></section>')


def operator_identity_cell(operator, language):
    """Match the service to an exact FSA legal entity, not a similar brand."""
    label = '法人番号' if language == 'ja' else 'Corporate number'
    cell = href(operator.get('official_url'), operator['name'])
    identifier = str(operator.get('id', ''))
    if len(identifier) == 13 and identifier.isascii() and identifier.isdigit():
        cell += f'<br><small>{label} {identifier}</small>'
    return cell


def operator_verification_guide(registry, language):
    ja = language == 'ja'
    heading = '暗号資産交換業者の登録・取扱・サービス終了を確認する方法' if ja else 'How to check a Japan crypto operator, its services and service closures'
    register = href(registry['source_url'], '金融庁の登録一覧' if ja else 'FSA register')
    actions = href('https://www.fsa.go.jp/policy/virtual_currency02/index.html',
                   '金融庁の行政処分・無登録業者関連情報' if ja else 'FSA enforcement and unregistered operator notices')
    advice = href('https://www.fsa.go.jp/receipt/soudansitu/advice05.html',
                  '金融庁の相談事例・相談先' if ja else 'FSA consumer guidance and contacts')
    members = href('https://jvcea.or.jp/member/', 'JVCEA会員一覧' if ja else 'JVCEA member directory')
    if ja:
        steps = [
            f'契約書・口座の事業者名を、下表の法人番号と{register}で照合する。同じブランドでも海外法人とは別の場合があります。登録は資産の安全や返還の保証ではありません。',
            f'取引できない場合、業者公式のお知らせで対象サービス・通貨・停止日時・円出金・暗号資産出庫の取扱を確認する。メンテナンス、取扱終了、資産流出、法的な破綻手続は異なる事象です。検索の見出しや届出銘柄数0だけでは区別できません。{actions}も確認する。',
            f'口座や資産の個別の問い合わせは、契約先の公式窓口へ。解決しない会員業者とのトラブルは{members}から確認し、協会に相談できます。{advice}も参照。金融庁は個別紛争の仲介や返金手続を行いません。',
        ]
        note = '参照先確認：2026年12月25日。下表の銘柄数0は収録登録一覧に届出銘柄がない状態、—は当サイトで現物取扱の資料を確認できていない状態です。現在の注文可否、財務状態、資産保全の評価ではありません。'
    else:
        steps = [
            f'Match your contracting entity with the corporate number in the table and the {register}. A similar international brand can use a different legal entity. Registration does not guarantee asset safety or recovery.',
            f'If trading is unavailable, read the operator’s official notice for the affected service, asset, effective date, yen withdrawal and crypto transfer terms. Maintenance, service closure, loss of assets and formal insolvency are distinct events. A headline or zero reported assets cannot identify the cause. Check the {actions} as well.',
            f'Contact the operator through its official channel about your individual account or assets. If a dispute with a member operator remains unresolved, confirm membership in the {members} and contact the association. See the {advice}; the FSA does not mediate individual disputes or process refunds.',
        ]
        note = 'References reviewed December 25, 2026. Zero reported assets means none in the register snapshot; a dash marks missing spot-access evidence. Neither measures current order availability, solvency or asset protection.'
    edition = registry.get('observed_at')
    snapshot = ('登録一覧の収録版：' if ja else 'Register edition (as published): ') + str(edition) if edition else ''
    return (f'<section id="operator-verification"><h2>{escape(heading)}</h2><ol>'
            + ''.join(f'<li>{step}</li>' for step in steps)
            + f'</ol><p>{escape(snapshot)}</p><p>{escape(note)}</p></section>')


def dated_operator_notices(operators, language, edition=None):
    """Examples are attributed to dated operator disclosures, not a live safety watch."""
    ja = language == 'ja'
    cases = {
        '4010401125234': ('service_ended', '2026-04-24', '2026-05-29',
            '2026年4月24日にc0ban取引所の同年5月29日終了を発表。期限後の残存RYOは円に換価し、終了日から少なくとも5年間は払戻申請を受け付けると案内しています。現在の個別残高は公式窓口で確認してください。',
            'On April 24, 2026, Gate Japan announced that its c0ban exchange would close on May 29. It described conversion of remaining RYO to yen and a refund-request period of at least five years from closure. Verify individual balances through the official contact.'),
        '4010001173138': ('halt_announced', '2023-01-18', None,
            '2023年1月18日に日本事業の取引停止を発表。2月16日までの資産引出しと、その後の残存暗号資産の円転・残存円の供託手続を説明しています。現在の個別の回収方法は公式案内で確認してください。',
            'On January 18, 2023, Coinbase announced a halt to Japanese operations, describing withdrawals through February 16, conversion of remaining crypto to yen, and the legal-deposit process for remaining yen. Check the official guidance for individual recovery.'),
    }
    rows = []
    for op in operators:
        notice = op.get('historical_notice') or {}
        case = cases.get(op.get('id'))
        if not case or notice.get('kind') != case[0] or notice.get('published_date') != case[1] or notice.get('event_date') != case[2] or notice.get('source_url') != HISTORICAL_NOTICES[op['id']]['source_url']:
            continue
        rows.append(f'<div data-operator-notice="{op['id']}"><h4>{operator_identity_cell(op, language)}</h4>'
                    f'<p>{"登録一覧の届出銘柄数" if ja else "Reported assets in the register"}: {len(op.get('assets', {}))}</p>'
                    f'<p>{escape(case[3 if ja else 4])} {href(notice['source_url'], "当時の公式発表" if ja else "Original announcement")}</p></div>')
    if not rows:
        return ''
    heading = '過去の公式発表と登録一覧の読み合わせ' if ja else 'Historical operator notices compared with the register'
    caution = ('過去のサービス終了・取引停止の案内であり、倒産や資産流出を示す根拠ではありません。現在の返還実績、財務状態、将来のサービス再開は未確認です。'
               if ja else 'These historical closure and trading-halt notices are not evidence of insolvency or asset loss. Current refund outcomes, financial condition and reopening have not been verified.')
    note = ('発表原文の確認日：2026年12月25日。' if ja else 'Original notices reviewed December 25, 2026.')
    if edition:
        note += (' 届出銘柄数の収録版：' if ja else ' Register edition (as published): ') + str(edition)
    return (f'<section id="operator-notice-history"><h3>{escape(heading)}</h3><p>{escape(caution)}</p>'
            + ''.join(rows) + f'<p>{escape(note)}</p></section>')


def operator_breadth_report(registry, slugs, language):
    reviewed=[row for row in registry['venue_notices'] if row.get('retail_account_source_url')]
    last_review=max((max(row.get('reviewed_at',''),row.get('retail_account_reviewed_at','')) for row in reviewed),default='')
    return listing_breadth_render(multi_asset_evidence(reviewed,registry['operators'],slugs),language,last_review)


def japan_listing_report(registry, slugs, language, observed_at=None):
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    evidence = registry['retail_evidence']
    by_operator = evidence['by_operator']
    reviewed = [notice for notice in registry['venue_notices'] if notice.get('retail_account_source_url')]
    last_review = max((max(notice['reviewed_at'], notice['retail_account_reviewed_at']) for notice in reviewed), default='')
    operators = registry['operators']
    documented = evidence['documented_symbols']
    pairs = evidence['documented_reported_pairs']
    total = evidence['reported_pairs']
    if ja:
        intro = (f'日本の個人口座での現物取扱を公式資料から確認できたのは{documented}銘柄です。'
                 f'金融庁の登録{len(operators)}業者を対象に、届出の{total}組のうち{pairs}組で取扱資料と口座条件の両方が揃いました。')
        mode_explanation = ('販売所では業者が提示する価格で売買し、現物板取引では注文が取引板で照合されます。'
                            '販売停止・廃止・保管のみ、対象が限定されたサービスは資料確認の集計から除外します。'
                            '「—」は該当資料が未収録であることを示します。'
                            '注文の可否・手数料・口座条件は、取引前に各業者の最新の案内をご確認ください。')
        asset_heading = '銘柄別の国内現物取扱'
        operator_heading = '国内登録業者別の取扱件数'
        labels = ('銘柄', '確認業者数', '取扱方式')
        operator_labels = ('登録業者', '届出銘柄数', '確認銘柄数', '現物の方式別件数')
        date_label, retrieved_label, source_label = '業者資料の最終確認', '登録一覧の取得', '金融庁 暗号資産交換業者登録一覧'
    else:
        intro = (f'We found official evidence of spot access for individuals in Japan for {documented} crypto assets. '
                 f'Across {len(operators)} registered operators, {pairs} of {total} reported operator–asset pairs had both '
                 f'spot listings and individual account terms.')
        mode_explanation = ('Dealer services quote a price. Order books match orders. Suspended and delisted assets, '
                            'custody-only services and restricted offers are excluded from the evidence counts. '
                            'A dash marks evidence we have yet to collect. '
                            'Check each operator for current order availability, fees and account terms.')
        asset_heading = 'Spot access in Japan by asset'
        operator_heading = 'Reported asset counts by registered operator'
        labels = ('Asset', 'Operators with evidence', 'Documented spot modes')
        operator_labels = ('Registered operator', 'Reported assets', 'Assets with evidence', 'Spot access by mode')
        date_label, retrieved_label, source_label = 'Latest operator evidence check', 'Register retrieved', 'Japan FSA register of crypto operators'
    by_asset = defaultdict(list)
    by_venue_mode = defaultdict(lambda: defaultdict(set))
    asset_modes = defaultdict(set)
    same_operator = set()
    for notice in reviewed:
        by_asset[notice['symbol']].append(notice)
        modes = SPOT_MODES.keys() & set(notice['modes'])
        if {'order_book', 'dealer'} <= modes:
            same_operator.add(notice['symbol'])
        for mode in modes:
            by_venue_mode[notice['operator_id']][mode].add(notice['symbol'])
            asset_modes[mode].add(notice['symbol'])
    order_book = asset_modes['order_book']
    dealer = asset_modes['dealer']
    both = len(order_book & dealer)
    access_summary = (f'現物板取引を{len(order_book)}銘柄、販売所を{len(dealer)}銘柄で確認し、'
                      f'{both}銘柄は業者横断で両方式の根拠が揃っています。'
                      f'同じ業者で両方を確認できたのは{len(same_operator)}銘柄です。' if ja else
                      f'Official sources document order books for {len(order_book)} assets and dealer quotes for '
                      f'{len(dealer)}. Both modes are documented for {both} assets across the reviewed operators. '
                      f'For {len(same_operator)} assets, at least one operator documents both modes.')
    rows = []
    focus_rows = {}
    asset_names = {symbol: name for operator in operators for symbol, name in operator['assets'].items()}
    for slug in slugs:
        symbol = slug.upper()
        entries = by_asset[symbol]
        mode_counts = spot_mode_counts(entries)
        count = len({notice['operator_id'] for notice in entries})
        asset_link = href(f'{base}assets/{slug}/#spot-access', symbol)
        mode_text = ' · '.join(f'{SPOT_MODES[mode][int(not ja)]} {n}' for mode, n in mode_counts.items() if n)
        details = documented_operator_details(entries, operators, symbol, language)
        rows.append((symbol + ' ' + asset_names.get(symbol, ''), symbol, listing_mode_group(mode_counts),
                     asset_link, str(count) if count else '—', (mode_text or '—') + details))
        if symbol in FOCUS_ASSETS and count:
            focus_rows[symbol] = (asset_link, str(mode_counts['order_book']), str(mode_counts['dealer']))
    providers = []
    for operator in operators:
        identifier = operator['id']
        evidence_by_mode = by_venue_mode.get(identifier, {})
        modes = ' · '.join(f'{label[int(not ja)]} {len(evidence_by_mode[mode])}'
                           for mode, label in SPOT_MODES.items() if evidence_by_mode.get(mode))
        providers.append((operator_identity_cell(operator, language), str(len(operator['assets'])),
                          str(by_operator.get(identifier, '—')), modes or '—'))
    focus_title = '主要銘柄の方式別比較' if ja else 'Spot modes for major assets'
    focus_columns = ('銘柄', '現物板取引', '販売所') if ja else ('Asset', 'Spot order book', 'Dealer')
    focus_note = ('数字は公式資料を確認した業者数です。両方を提供する業者は両列に含まれます。'
                  if ja else 'Numbers count operators with official evidence. An operator may appear in both columns.')
    focus = (f'<h2 id="spot-modes">{focus_title}</h2><p>{focus_note}</p>'
             + table(focus_columns, [focus_rows[symbol] for symbol in FOCUS_ASSETS if symbol in focus_rows])
             if focus_rows else '')
    download_label='銘柄別の確認データ（無料CSV）' if ja else 'Download the spot-access evidence (CSV)'
    download_note=('銘柄ごとの確認業者数、方式別件数、資料の確認日と公式資料へのリンクを収録。未確認の件数は空欄です。現在価格・注文可否・手数料は収録していません。'
                   if ja else 'Includes documented operator and mode counts, review dates and original source links. Empty counts mark missing evidence. Does not contain current prices, execution status or fee quotes.')
    download=(f'<section id="listing-data"><h2>{download_label}</h2><p>{escape(download_note)}</p>'
              f'<p><a href="{LISTING_CSV}" download>{download_label}</a></p></section>')
    historical = dated_operator_notices(operators, language, registry.get('observed_at'))
    comparison = multi_asset_compare(reviewed, operators, slugs, language)
    operator_evidence = multi_asset_evidence(reviewed, operators, slugs)
    breadth_report = operator_breadth_report(registry,slugs,language)
    jumps = ((href('#listing-compare', '複数銘柄を1つの取引所で比較' if ja else 'Compare several assets in one exchange') + ' · ') if comparison else '') + (href('#assets-in-japan', '銘柄名・業者名・取扱方式で検索' if ja else 'Search assets, operators and modes') + ' · ' +
             href('#listing-data', '確認資料のCSV' if ja else 'Evidence CSV') + ' · ' +
             href('#listing-mode-summary', '現物方式別の銘柄数' if ja else 'Asset counts by spot mode') + ' · ' +
             href('#registered-operators', '業者別一覧・登録確認' if ja else 'Operator list and registration checks') + ' · ' +
             (href('#operator-notice-history', '過去の取引停止・終了発表' if ja else 'Historical service notices') + ' · ' if historical else '') +
             href('#planned-delisting-2027', '2027年の取扱廃止予定・送金締切' if ja else '2027 delisting and transfer deadlines') + ' · ' +
             (href('#planned-access-projection', '停止予定後に残る国内取扱資料' if ja else 'Hypothetical remaining spot evidence') + ' · ' if planned_access_projection(registry,observed_at,language) else '') +
             href('#year-end-withdrawals-2026', '2026–27年末年始の日本円出金8社比較' if ja else '2026–27 year-end JPY withdrawals: eight exchanges') + ' · ' +
             href(base + 'guides/japan-crypto-spot-check/#annual-trade-records', '2026年分の年間取引報告書・履歴の取得方法' if ja else 'Where to find 2026 annual transaction records') + ' · ' +
             href(base + 'guides/japan-crypto-spot-check/#stablecoin-transfers', 'USDC・RLUSD・JPYSCの送金比較' if ja else 'USDC, RLUSD and JPYSC transfer comparison') + ' · ' +
             href('#spot-access-distribution', '国内取扱の集中度' if ja else 'Spot listing concentration') + ' · ' +
             href(base + 'guides/japan-crypto-spot-check/#jpy-bank-withdrawal-fees', '日本円出金手数料4社比較' if ja else 'JPY withdrawal fees at four operators') + ' · ' +
             href(base + 'guides/japan-crypto-spot-check/#official-spot-fees', '国内4社の現物手数料比較' if ja else 'Spot fees at four operators') + ' · ' +
             href(base + 'guides/japan-crypto-spot-check/#crypto-transfer-fees','BTC・ETH・XRP送付手数料・最小数量' if ja else 'BTC/ETH/XRP transfer fees and minimums'))
    # A reader searching for a coin or exchange should encounter the actual
    # filter immediately, not after the long analytical and seasonal reports.
    result = (f'{breadth_report}<p class="research-answer">{escape(intro)}</p><p>{escape(access_summary)}</p>'
              f'<p>{date_label} {timestamp(last_review, language)}</p><p>{jumps}</p>'
              f'{comparison}<h2 id="assets-in-japan">{asset_heading}</h2>{searchable_listing_table(labels, rows, language, operator_evidence)}'
              f'{download}{focus}{listing_mode_distribution((row[2] for row in rows), language)}'
              f'<h2 id="registered-operators">{operator_heading}</h2>{operator_verification_guide(registry, language)}'
              f'{table(operator_labels, providers)}{historical}'
              f'<div id="listing-research-context">{planned_delisting_schedule(language)}{planned_access_projection(registry, observed_at, language)}{year_end_withdrawal_schedule(language)}{listing_access_distribution(by_asset, slugs, language)}</div>'
              f'<h2>{"集計方法" if ja else "Method"}</h2><p>{escape(mode_explanation)}</p>'
              f'<p>{retrieved_label} {timestamp(registry.get("retrieved_at"), language)}</p>')
    result += crosslinks(language, (2, 1), '取扱を調べたら、次は価格の見方' if ja else 'Once you find a venue, read its prices')
    return (result + sources([(registry['source_url'], source_label)])
            + research_footer(language, 'ci/operators.py', 'japan-crypto-listings'))


def write_news_pages(output, origin, public, market, index):
    now = instant(market['built_at'])
    records = {}
    for feed in market['news'].get('official_feeds', []):
        for row in index.get('sources', {}).get(feed['id'], {}).get('items', []):
            if row.get('change') and row.get('why') and row.get('title_ja'):
                records[row['url']] = dict(row, title=[row['title_ja'], row['title']], publisher=row.get('publisher', feed['name']),
                                           symbols=[*row.get('symbols', []), *([feed['asset']] if feed['asset'] else [])])
    for row in market['news']['items']:
        if row.get('change') and row.get('why') and row.get('date_kind') != 'observed':
            records[row['url']] = row
    recent = {}
    for url, row in records.items():
        try:
            date = row['published_at'][:10] if row.get('date_kind') == 'date' else row['published_at']
            published = instant(date)
            if published.tzinfo is None:
                published = published.replace(tzinfo=now.tzinfo)
        except (KeyError, TypeError, ValueError):
            continue
        if now - timedelta(days=14) <= published <= now:
            recent[url] = (date, published, row)
    articles = sorted(recent.values(), key=lambda item: item[1], reverse=True)[:12]
    for language, base in (('ja', '/'), ('en', '/en/')):
        ja = language == 'ja'
        lang = int(not ja)
        title = '仮想通貨・暗号資産ニュース｜公式発表・規制・取引所' if ja else 'Crypto News: Verified Announcements, Japan Exchanges and Regulation'
        description = ('仮想通貨ニュースを一次情報URL、発表日・確認日時とともに日英で解説。取引所の取扱・送金制限、海外規制、技術更新。自動収集と独立編集確認を区別し、24時間市場データも確認できます。'
                       if ja else 'Crypto news with primary sources and original publication dates: exchange listings, transfer restrictions, regulation and network updates. Separate review times and market data.')
        rows = []
        for date, _, row in articles:
            reported = row.get('date_kind') == 'reported'
            label = ('データ・公式資料' if ja else 'Data and official sources') if reported else ('公式発表' if ja else 'Original announcement')
            independent=row.get('independent_review') is True
            date_label = ('報道 ' if ja else 'Reported ') if reported else (('発表日（時刻未確認） ' if ja else 'Published date (time unconfirmed) ') if independent and row.get('date_kind')=='date' else '')
            reviewed=timestamp(row.get('reviewed_at'),language) if row.get('reviewed_at') else ''
            review=((' · 独立確認 ' if ja else ' · Independent review ') if independent else (' · 編集確認 ' if ja else ' · Reviewed '))+reviewed if reviewed else ''
            publication=row.get('publisher') or []
            issuer=' · '+escape(publication[lang]) if isinstance(publication,(tuple,list)) and len(publication)>lang else ''
            credit = f' · {href(row["credit"], "Bitminer.io")}' if row.get('credit') else ''
            references = ''.join(' · ' + href(ref['url'], ref['label']) for ref in row.get('references', []))
            symbols = ' · ' + escape(' / '.join(sorted(set(row['symbols'])))) if row.get('symbols') else ''
            rows.append(f'<section data-news-date="{escape(date)}" data-news-url="{escape(row["url"])}">'
                        f'<h2>{escape(row["title"][lang])}</h2><p>{date_label}{timestamp(date, language)}{symbols} · '
                        f'{href(row["url"], label)}{issuer}{credit}{references}{review}</p><p>{escape(row["change"][lang])} '
                        f'{escape(row["why"][lang])}</p></section>')
        if not rows:
            rows.append('<p>直近14日間に解説を確認できた記事はありません。</p>' if ja else
                        '<p>No explained announcements were verified for the past 14 days.</p>')
        links = ((base + '#news', '銘柄別のニュース一覧' if ja else 'Browse news by asset'),
                 (base + 'assets/', '暗号資産の銘柄一覧・解説' if ja else 'Cryptocurrency directory and asset guides'),
                 (base + '#market-table', '仮想通貨の参考円価格一覧' if ja else 'Indicative JPY crypto price list'),
                 (JAPAN_LISTING_PAGES[language], '国内取扱の比較' if ja else 'Compare Japan spot listings'),
                 (base + 'quantum-readiness/', '仮想通貨の量子耐性比較' if ja else 'Compare crypto quantum readiness'),
                 (PRICE_MOVE_PAGES[language], '過去の値動きを検証' if ja else 'Historical price-move research'),
                 (base + 'terms/#research-policy', '出典と編集方針' if ja else 'Sources and editorial policy'))
        checked=index.get('checked_at');all_sources=index.get('sources',{});success=sum(source.get('status')=='observed' for source in all_sources.values())
        source_count=(f' · {"自動収集成功" if ja else "Automatic sources retrieved"}: {success}/{len(all_sources)}' if all_sources else '')
        latest=articles[0][0] if articles else None
        independent=[row for _,_,row in articles if row.get('independent_review') is True]
        independent_label=(f' · {"独立一次情報確認" if ja else "Independently reviewed primary sources"}: {len(independent)} ({timestamp(max(row["reviewed_at"] for row in independent),language)})' if independent else '')
        status=(f'<p class="research-answer" id="news-editorial-health">{"保存された自動収集確認" if ja else "Saved automatic collection check"}: {timestamp(checked,language)}{source_count} · {"掲載記事の最新発表日" if ja else "Latest article publication"}: {timestamp(latest,language)}{independent_label}</p>')
        body = (f'<p class="research-answer">{escape(description)}</p><p>{href(*links[0])} · '
                f'{href(NEWS_PAGES[language] + "?format=rss", "RSSで新着を購読" if ja else "Subscribe to news via RSS")} · '
                f'{href(base+"#market-pulse","24時間の市場観測（ニュースとは別）" if ja else "24h market observations (separate from news)")}</p>'
                + '<!-- editorial-health -->'+status+'<!-- /editorial-health --><!-- news-edition -->' + ''.join(rows) + '<!-- /news-edition -->' + sources(links[1:]))
        body += crosslinks(language, (0, 2), '公式発表の後に価格を見るとき' if ja else 'When a release moves the market')
        write_page(output, origin, public, language, NEWS_PAGES, title, description, 'Crypto Intelligence',
                   body, search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                   breadcrumb_title='ニュース' if ja else 'Crypto news', page_type='CollectionPage',
                   updated=articles[0][0] if articles else None)
        page_path = output / NEWS_PAGES[language].strip('/') / 'index.html'
        page = page_path.read_text(encoding='utf-8')
        rss = f'<link rel="alternate" type="application/rss+xml" title="Crypto Intelligence RSS" href="{origin}{NEWS_PAGES[language]}?format=rss">'
        page_path.write_text(page.replace('</head>',rss+'\n</head>',1),encoding='utf-8')
    return list(NEWS_PAGES.values())


def write_search_pages(output, origin, public, market, slugs):
    registry = market['registry']
    if registry.get('retail_evidence'):
        write_listing_evidence_csv(output,registry,slugs,origin)
    for language in ('ja', 'en'):
        ja = language == 'ja'
        title = '仮想通貨の急騰・急落の前兆は？出来高・利用急増・回復の過去検証' if ja else 'Crypto Surge Signals: Volume, Network Usage and Recovery Backtest'
        description = price_report_description(market,language)
        write_page(output, origin, public, language, PRICE_MOVE_PAGES, title, description, 'Crypto Intelligence',
                   price_move_report(market, language, slugs), search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                   breadcrumb_title='急騰・急落の検証' if ja else 'Price move research')
        if registry.get('retail_evidence'):
            title = '国内仮想通貨取引所の取扱銘柄数比較｜現物板取引・販売所' if ja else 'Japan Crypto Exchange Asset Coverage: Spot Order Books and Dealers'
            description = ('国内仮想通貨取引所の取扱銘柄数を1社・2社の重複を除いて比較。現物板取引・販売所別の根拠を確認し、BTC・ETH・XRPなど複数銘柄を業者別に検索。金融庁登録と一次資料つきCSVを公開。'
                           if ja else 'Compare which Japan exchanges document spot access for all your selected assets, or search by name, operator and mode. Check FSA corporate numbers and historical service notices; download the source-linked evidence CSV.')
            if market.get('built_at') and '2026-12-20' <= instant(market['built_at']).astimezone(JST).date().isoformat() <= '2027-01-04':
                description += (' 2026–27年末年始の日本円出金8社比較。' if ja else ' Compare eight year-end 2026–27 JPY withdrawal schedules.')
            write_page(output, origin, public, language, JAPAN_LISTING_PAGES, title, description, 'Crypto Intelligence',
                       japan_listing_report(registry, slugs, language, market.get('built_at')), search=f'{title} | Crypto Intelligence',
                       guide_breadcrumb=False, breadcrumb_title='国内取扱銘柄' if ja else 'Japan listings',
                       extra_schema=(listing_dataset(registry,language,origin),))
    return [*PRICE_MOVE_PAGES.values(), *(JAPAN_LISTING_PAGES.values() if registry.get('retail_evidence') else ()),
            *write_explainers(output, origin, public, bool(registry.get('retail_evidence')),
                              turnover=market.get('rolling_turnover'),
                              reference_fx=json.loads((output / 'reference-fx.json').read_text())
                              if (output / 'reference-fx.json').is_file() else {}, slugs=slugs, market=market)]
