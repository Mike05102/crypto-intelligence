"""Bilingual, crawlable reports generated from the published market datasets."""
from collections import defaultdict
from datetime import timedelta
from html import escape

from ci.asset_pages import write_page
from ci.briefing import href, instant, signed, timestamp
from ci.policy import SOURCE_LEDGER
from ci.research_context import FOCUS_ASSETS, SPOT_MODES, research_footer, spot_mode_counts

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


def benchmark_tables(study, forward, labels, language):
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
    forward_rows = []
    for rule in settings['rules']:
        windows = forward.get('statuses', {}).get(rule, {})
        status = windows.get(168, windows.get('168'))
        if status is not None:
            forward_rows.append((escape(labels[rule]), *(str(status[key]) for key in
                                ('registered', 'waiting', 'missing_prices', 'evaluated'))))
    if forward_rows:
        heading = '登録後の7日成績を評価できた件数' if ja else 'Seven-day results from forward tracking'
        headers = ('条件', '登録', '観測待ち', '価格欠測', '評価済み') if ja else (
            'Rule', 'Registered', 'Pending', 'Missing prices', 'Evaluated')
        sections.append(f'<h3>{heading}</h3>' + table(headers, forward_rows))
    return f'<details class="source-details" id="price-baseline"><summary>{title}</summary><p>{note}</p>{"".join(sections)}</details>'


def price_move_report(market, language):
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
    result += f'<h2>{question}</h2><p>{answer}</p>'
    result += holdout_chart(study, rule_labels, language)
    rule = market['signals']['rules'].get('CI-S01')
    if rule and len(rule) > 3:
        question = '出来高急増は急騰の前兆になるか' if ja else 'Does a volume surge precede a jump?'
        definition = ('検証した出来高急増の条件' if ja else 'Volume-surge rule tested')
        result += f'<h2 id="volume-surge">{question}</h2><p>{definition} · {escape(rule[2 if ja else 3])}</p>'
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
    result += benchmark_tables(study, market['signals'].get('forward', {}), rule_labels, language)
    result += (f'<h2>{"検証方法と限界" if ja else "Method and limitations"}</h2>'
               f'<p>{escape(method)}</p><p>{escape(limitation)}</p>')
    return (result + sources(zip(('/spike-research.json', SOURCE_LEDGER), data_labels))
            + research_footer(language, 'ci/spike_research.py', 'price-move-research'))


def japan_listing_report(registry, slugs, language):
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
    for notice in reviewed:
        by_asset[notice['symbol']].append(notice)
        for mode in SPOT_MODES.keys() & set(notice['modes']):
            by_venue_mode[notice['operator_id']][mode].add(notice['symbol'])
    rows = []
    focus_rows = {}
    for slug in slugs:
        symbol = slug.upper()
        entries = by_asset[symbol]
        mode_counts = spot_mode_counts(entries)
        count = len({notice['operator_id'] for notice in entries})
        asset_link = href(f'{base}assets/{slug}/#spot-access', symbol)
        mode_text = ' · '.join(f'{SPOT_MODES[mode][int(not ja)]} {n}' for mode, n in mode_counts.items() if n)
        rows.append((asset_link, str(count) if count else '—', mode_text or '—'))
        if symbol in FOCUS_ASSETS and count:
            focus_rows[symbol] = (asset_link, str(mode_counts['order_book']), str(mode_counts['dealer']))
    providers = []
    for operator in operators:
        identifier = operator['id']
        evidence_by_mode = by_venue_mode.get(identifier, {})
        modes = ' · '.join(f'{label[int(not ja)]} {len(evidence_by_mode[mode])}'
                           for mode, label in SPOT_MODES.items() if evidence_by_mode.get(mode))
        providers.append((href(operator.get('official_url'), operator['name']), str(len(operator['assets'])),
                          str(by_operator.get(identifier, '—')), modes or '—'))
    focus_title = '主要銘柄の方式別比較' if ja else 'Spot modes for major assets'
    focus_columns = ('銘柄', '現物板取引', '販売所') if ja else ('Asset', 'Spot order book', 'Dealer')
    focus_note = ('数字は公式資料を確認した業者数です。両方を提供する業者は両列に含まれます。'
                  if ja else 'Numbers count operators with official evidence. An operator may appear in both columns.')
    focus = (f'<h2 id="spot-modes">{focus_title}</h2><p>{focus_note}</p>'
             + table(focus_columns, [focus_rows[symbol] for symbol in FOCUS_ASSETS if symbol in focus_rows])
             if focus_rows else '')
    result = (f'<p class="research-answer">{escape(intro)}</p><p>{date_label} {timestamp(last_review, language)}</p>{focus}'
              f'<h2 id="assets-in-japan">{asset_heading}</h2>{table(labels, rows)}'
              f'<h2>{operator_heading}</h2>{table(operator_labels, providers)}'
              f'<h2>{"集計方法" if ja else "Method"}</h2><p>{escape(mode_explanation)}</p>'
              f'<p>{retrieved_label} {timestamp(registry.get("retrieved_at"), language)}</p>')
    return (result + sources([(registry['source_url'], source_label)])
            + research_footer(language, 'ci/operators.py', 'japan-crypto-listings'))


def write_news_pages(output, origin, public, market, index):
    now = instant(market['built_at'])
    records = {}
    for feed in market['news'].get('official_feeds', []):
        for row in index.get('sources', {}).get(feed['id'], {}).get('items', []):
            if row.get('change') and row.get('why') and row.get('title_ja'):
                records[row['url']] = dict(row, title=[row['title_ja'], row['title']], publisher=feed['name'])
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
        title = '仮想通貨ニュース｜公式発表と市場への影響' if ja else 'Crypto News for Japan and Global Markets'
        description = ('国内取引所の取扱、規制、暗号資産の技術更新を、公式の発表日と出典付きで解説。何が起き、投資家の確認事項がどう変わるかを掲載します。'
                       if ja else 'Read dated official releases on Japan crypto listings, regulatory moves and global protocol updates, with short explanations and links to the original announcements.')
        rows = []
        for date, _, row in articles:
            label = '公式発表' if ja else 'Original announcement'
            rows.append(f'<section><h2>{escape(row["title"][lang])}</h2><p>{timestamp(date, language)} · '
                        f'{href(row["url"], label)}</p><p>{escape(row["change"][lang])} '
                        f'{escape(row["why"][lang])}</p></section>')
        if not rows:
            rows.append('<p>直近14日間に解説を確認できた記事はありません。</p>' if ja else
                        '<p>No explained announcements were verified for the past 14 days.</p>')
        links = ((base + '#news', 'ニュース一覧（毎時の公式索引）' if ja else 'News dashboard and hourly official index'),
                 (JAPAN_LISTING_PAGES[language], '国内取扱の比較' if ja else 'Compare Japan spot listings'),
                 (PRICE_MOVE_PAGES[language], '過去の値動きを検証' if ja else 'Historical price-move research'),
                 (base + 'terms/#research-policy', '出典と編集方針' if ja else 'Sources and editorial policy'))
        body = (f'<p class="research-answer">{escape(description)}</p><p>{href(*links[0])}</p>'
                + ''.join(rows) + sources(links[1:]))
        write_page(output, origin, public, language, NEWS_PAGES, title, description, 'Crypto Intelligence',
                   body, search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                   breadcrumb_title='ニュース' if ja else 'Crypto news', page_type='CollectionPage',
                   updated=articles[0][0] if articles else None)
    return list(NEWS_PAGES.values())


def write_search_pages(output, origin, public, market, slugs):
    registry = market['registry']
    for language in ('ja', 'en'):
        ja = language == 'ja'
        title = '仮想通貨が急騰・急落する前の兆候｜実データ検証' if ja else 'Crypto Signals Before Surges and Crashes: A Backtest'
        description = ('出来高急増、ネットワーク利用、回復初動などの条件を、急騰・急落の頻度、標本数、時系列分割で比較します。'
                       if ja else 'Compare crypto volume spikes, network activity and recovery signals with sharp gains and losses, sample counts and an out-of-time comparison.')
        write_page(output, origin, public, language, PRICE_MOVE_PAGES, title, description, 'Crypto Intelligence',
                   price_move_report(market, language), search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                   breadcrumb_title='急騰・急落の検証' if ja else 'Price move research')
        if registry.get('retail_evidence'):
            title = '日本で買える仮想通貨は？国内取引所の取扱比較' if ja else 'Which Crypto Assets Can You Buy in Japan?'
            description = ('金融庁の登録業者と公式資料をもとに、暗号資産の国内取扱、販売所、現物板取引、個人口座の確認状況を銘柄別に比較します。'
                           if ja else 'Compare Japan’s registered crypto operators, reported listings and documented spot markets for individuals by asset.')
            write_page(output, origin, public, language, JAPAN_LISTING_PAGES, title, description, 'Crypto Intelligence',
                       japan_listing_report(registry, slugs, language), search=f'{title} | Crypto Intelligence',
                       guide_breadcrumb=False, breadcrumb_title='国内取扱銘柄' if ja else 'Japan listings')
    return [*PRICE_MOVE_PAGES.values(), *(JAPAN_LISTING_PAGES.values() if registry.get('retail_evidence') else ())]
