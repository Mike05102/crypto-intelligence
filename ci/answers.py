"""Citation-ready answers from the same observations as the public dashboard."""
from html import escape

from ci.briefing import analysis_url, href, instant, timestamp
from ci.policy import RESEARCH_CORRECTIONS


def market_answers(market, brief, language):
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    registry = market['registry']
    coverage = market['data_coverage']
    documented = coverage['retail']
    candidates = coverage['candidates']
    updated = timestamp(registry['retrieved_at'], language)
    source = href(registry['source_url'], '金融庁の登録資料' if ja else 'FSA registry')
    access = (f'{candidates}候補のうち、国内の現物取扱と個人口座の公式資料を確認できたのは{documented}銘柄です。業者別の現行注文可否には各社の案内が必要です。'
              if ja else f'Of {candidates} tracked candidates, {documented} have official evidence of domestic spot handling and individual account access. Check the operator for current order availability.')
    result = [('retail-answer', '日本で個人が現物購入できる暗号資産は？' if ja else 'Which crypto assets have documented retail spot access in Japan?',
               f'{escape(access)} {href(base + "assets/", "銘柄・業者別の資料" if ja else "Asset and operator evidence")} · {source} · '
               f'{"登録資料の取得" if ja else "Registry retrieved"} {updated}')]

    rankings = brief['rankings']
    turnover = rankings['reference_turnover']
    if turnover:
        head = turnover[0]
        values = '、'.join(f'{row["symbol"]} {row["values"]["ratio"]:.2f}×' for row in turnover) if ja else ', '.join(
            f'{row["symbol"]} {row["values"]["ratio"]:.2f}×' for row in turnover)
        count = rankings['reference_turnover_assets']
        text = (f'同じ時刻に観測した{count}銘柄の上位は{values}です。公表24時間出来高を提供元の30日中央値と比較した参考値です。'
                if ja else f'The highest ratios among {count} assets observed at the same time were {values}. These reference ratios compare reported 24-hour turnover with the provider’s 30-day median.')
        observed = timestamp(head['observed_at'], language)
        expires = timestamp(head['expires_at'], language)
        turnover_answer = (f'{escape(text)} {observed} · {"投稿への使用期限" if ja else "Sharing expiry"} {expires} · '
                           f'{href(head["source"], "CoinSpectrum")} · {href(head["chart" if ja else "chart_en"], "出来高のグラフ" if ja else "Turnover chart")}')
    else:
        turnover_answer = ('この観測時点に、参考順位を作れる同時刻データがありません。' if ja else
                           'This snapshot has no aligned observations for a reference ranking.')

    whale_groups = rankings['CI-S02']
    if whale_groups and whale_groups[0]['items']:
        first = whale_groups[0]['items'][0]
        symbol, delta = first['symbol'], first['values']['increase']
        summary = (f'{symbol}の固定アドレス群で観測した7日間の残高変化は{delta:+.2%}です。残高変化は購入、保有者の意図、全市場の動きを示す指標ではありません。'
                   if ja else f'The observed seven-day balance change for the fixed {symbol} address cohort was {delta:+.2%}. This measure covers the named cohort’s balance. It cannot determine purchases, holder intent or the wider market.')
        whale_answer = (f'{escape(summary)} {timestamp(first["observed_at"], language)} · '
                        f'{href(first["source"], "観測元" if ja else "Source")} · '
                        f'{href(first["chart" if ja else "chart_en"], "固定群の条件と推移" if ja else "Cohort rules and history")}')
    else:
        whale_answer = ('直近7日以内の適格な固定大口群の判定値は未取得です。' if ja else
                        'No eligible fixed large-holder cohort result is available from the past seven days.')

    today = instant(brief['built_at']).date().isoformat()
    upcoming = []
    for symbol, row in market['signals']['coverage']['CI-S05'].items():
        if row['matched']:
            upcoming.extend((day, symbol, row) for day in row['values'].get('release_days', []) if day >= today)
    if upcoming:
        day, symbol, row = min(upcoming, key=lambda item: (item[0], item[1]))
        summary = (f'公開情報で収録した次の該当日は{symbol}の{day}です。判定基準は、今後7日以内の新規流通が観測流通量の1%以上となる公表済み予定です。'
                   if ja else f'The next qualifying date in the collected records is {day} for {symbol}. The rule uses publicly scheduled new circulation of at least 1% of observed circulating supply within seven days.')
        supply_answer = (f'{escape(summary)} {timestamp(row["latest"], language)} · '
                         f'{href(row["sources"][0], "公表資料" if ja else "Public disclosure")}')
    else:
        supply_answer = ('このスナップショットのCI-S05には、基準を満たす今後の供給予定が収録されていません。公開日・日時・数量・流通量が揃う範囲で判定しています。'
                         if ja else 'This snapshot has no qualifying upcoming CI-S05 entries. The rule requires a dated disclosure, release schedule, quantity and comparable circulating supply.')
    result.extend([
        ('turnover-answer', '出来高が普段より増えた銘柄は？' if ja else 'Which assets had unusually high turnover?', turnover_answer),
        ('holder-answer', '大口アドレスの残高はどう変わった？' if ja else 'How did large-address balances change?', whale_answer),
        ('supply-answer', '確認済みのトークン供給予定は？' if ja else 'Which upcoming token supply events are confirmed?',
         f'{supply_answer} {href(analysis_url("ARB", language, "CI-S05"), "供給の判定・履歴" if ja else "Supply rules and history")}'),
    ])
    parts = [f'<section id="{anchor}"><h4>{escape(title)}</h4><p>{answer}</p></section>'
             for anchor, title, answer in result]
    return ('<section id="market-answers"><h3>' + ('市場データで答える' if ja else 'Answers from market data') +
            '</h3>' + ''.join(parts) + '</section>')


def quantum_comparison(market, language, *, as_table=False):
    ja = language == 'ja'
    index = 0 if ja else 1
    base = '/' if ja else '/en/'
    topic = next((row for row in market['news']['topics'] if row['id'] == 'post-quantum'), None)
    if topic is None:
        return ''
    heading = '暗号資産の量子耐性対応はどこまで進んだ？' if ja else 'How far have crypto networks progressed toward post-quantum signatures?'
    review = ('各プロジェクトの公表段階と目標。表の更新日' if ja else 'Published stages and targets. Table updated')
    checked = '出典確認' if ja else 'Sources checked'
    rows = []
    for row in topic['rows']:
        symbol = row['symbol']
        guide = href(f'{base}assets/{symbol.lower()}/#quantum', symbol)
        source = href(row['url'], '公式資料' if ja else 'Official source')
        if row.get('roadmap_url'):
            source += ' · ' + href(row['roadmap_url'], '現行ロードマップ' if ja else 'Current roadmap')
        if row.get('priority_url'):
            source += ' · ' + href(row['priority_url'], '優先方針の表明' if ja else 'Priority announcement')
        if row.get('engineering_url'):
            source += ' · ' + href(row['engineering_url'], '開発状況の報告' if ja else 'Engineering update')
        stage = escape(row['stage'][index])
        target = escape(row['target'][index])
        reviewed = timestamp(row.get('reviewed_on', topic['reviewed_on']), language)
        if as_table:
            rows.append(f'<tr id="{escape(symbol.lower(), quote=True)}"><th scope="row">{guide}</th>'
                        f'<td>{stage}</td><td>{target}</td><td>{reviewed}<br>{source}</td></tr>')
        else:
            rows.append(f'<li>{guide} · {stage} {target} · {checked} {reviewed} · {source}</li>')
    content = '<ul>' + ''.join(rows) + '</ul>'
    level = 3
    if as_table:
        level = 2
        columns = (('ネットワーク', '確認できた段階', '目標と鍵移行', '出典と確認日') if ja
                   else ('Network', 'Documented stage', 'Targets and key migration', 'Source and date checked'))
        header = ''.join(f'<th scope="col">{label}</th>' for label in columns)
        content = (f'<div class="world-scroll" role="region" aria-labelledby="quantum-comparison-title" tabindex="0">'
                   f'<table class="quantum-table"><thead><tr>{header}</tr></thead>'
                   f'<tbody>{"".join(rows)}</tbody></table></div>')
    context = topic['context']
    methods = href(base + 'terms/#research-policy', '編集・検証方針' if ja else 'Editorial and verification methods')
    corrections = href(RESEARCH_CORRECTIONS, '訂正を報告（公開）' if ja else 'Report a correction (public)')
    return (f'<section id="quantum-comparison"><h{level} id="quantum-comparison-title">{heading}</h{level}><p>{review} · '
            f'{timestamp(topic["reviewed_on"], language)}.</p>{content}'
            f'<p>{escape(context["text"][index])} {href(context["url"], context["label"])}</p>'
            f'<p>{methods} · {corrections}</p></section>')
