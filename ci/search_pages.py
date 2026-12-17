"""Bilingual, crawlable reports generated from the published market datasets."""
from collections import defaultdict
from html import escape

from ci.asset_pages import write_page
from ci.briefing import href, timestamp
from ci.policy import SOURCE_LEDGER

PRICE_MOVE_PAGES = {'ja': '/price-move-research/', 'en': '/en/price-move-research/'}
JAPAN_LISTING_PAGES = {'ja': '/japan-crypto-listings/', 'en': '/en/japan-crypto-listings/'}


def table(headers, rows):
    columns = ''.join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = ''.join(f'<tr><th scope="row">{first}</th>'
                   + ''.join(f'<td>{cell}</td>' for cell in cells) + '</tr>'
                   for first, *cells in rows)
    return f'<table class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table>'


def sources(language, base, links):
    heading = '出典・編集方針' if language == 'ja' else 'Sources and editorial policy'
    links = [*links, (base + 'terms/#research-policy', heading)]
    return '<p>' + ' · '.join(href(url, label) for url, label in links) + '</p>'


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
        summary = (f'両期間で標本数の基準を満たした{passed}組の条件と期間について、上昇・下落の{comparisons}比較を検証しました。'
                   f'多重比較の補正後も、両期間で同じ方向に差が出た比較は{repeated}件でした。')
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
        summary = (f'We tested {comparisons} gain and loss comparisons across {passed} rule-window pairs '
                   f'with enough observations in both periods. After correcting for multiple comparisons, '
                   f'{repeated} showed a difference in the same direction in both periods.')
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
    result = f'<p data-replicated="{repeated}">{escape(summary)}</p>'
    result += f'<p>{folio} {timestamp(study["split"], language)} · {cutoff} {timestamp(study["cutoff"], language)}</p>'
    rule = market['signals']['rules'].get('CI-S01')
    if rule and len(rule) > 3:
        question = '出来高急増は急騰の前兆になるか' if ja else 'Does a volume surge precede a jump?'
        definition = ('検証した出来高急増の条件' if ja else 'Volume-surge rule tested')
        result += f'<h2>{question}</h2><p>{definition} · {escape(rule[2 if ja else 3])}</p>'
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
    result += (f'<h2>{"検証方法と限界" if ja else "Method and limitations"}</h2>'
               f'<p>{escape(method)}</p><p>{escape(limitation)}</p>')
    return result + sources(language, base, zip(('/spike-research.json', SOURCE_LEDGER), data_labels))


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
    modes = {
        'dealer': '販売所' if ja else 'Dealer',
        'order_book': '現物板取引' if ja else 'Order book',
        'brokered_dealer': '仲介販売' if ja else 'Brokered dealer',
    }
    if ja:
        intro = (f'金融庁の登録一覧にある{len(operators)}業者の取扱銘柄を比較できます。'
                 f'公式の現物取扱資料と個人口座の条件を両方確認できたのは{documented}銘柄で、'
                 f'届出上の業者・銘柄の組み合わせでは{total}組中{pairs}組です。')
        mode_explanation = ('販売所では業者が提示する価格で売買し、現物板取引では注文が取引板で照合されます。'
                            '販売停止・廃止・保管のみ、対象が限定されたサービスは資料確認の集計から除外します。'
                            '「—」は該当資料が未収録であることを示します。'
                            '注文の可否・手数料・口座条件は、取引前に各業者の最新の案内をご確認ください。')
        asset_heading = '銘柄別の国内現物取扱'
        operator_heading = '国内登録業者別の取扱件数'
        labels = ('銘柄', '確認業者数', '取扱方式')
        operator_labels = ('登録業者', '届出銘柄数', '確認銘柄数')
        date_label, retrieved_label, source_label = '業者資料の最終確認', '登録一覧の取得', '金融庁 暗号資産交換業者登録一覧'
    else:
        intro = (f'Compare reported assets across {len(operators)} crypto operators on Japan’s FSA register. '
                 f'We found both official spot documents and individual account terms for {documented} assets. '
                 f'That covers {pairs} of {total} reported operator–asset pairs.')
        mode_explanation = ('Dealer services quote a price. Order books match orders. Suspended and delisted assets, '
                            'custody-only services and restricted offers are excluded from the evidence counts. '
                            'A dash marks evidence we have yet to collect. '
                            'Check each operator for current order availability, fees and account terms.')
        asset_heading = 'Spot access in Japan by asset'
        operator_heading = 'Reported asset counts by registered operator'
        labels = ('Asset', 'Operators with evidence', 'Documented spot modes')
        operator_labels = ('Registered operator', 'Reported assets', 'Assets with evidence')
        date_label, retrieved_label, source_label = 'Latest operator evidence check', 'Register retrieved', 'Japan FSA register of crypto operators'
    by_asset = defaultdict(list)
    for notice in reviewed:
        by_asset[notice['symbol']].append(notice)
    rows = []
    for slug in slugs:
        symbol = slug.upper()
        entries = by_asset[symbol]
        documented_modes = {mode for notice in entries for mode in notice['modes']}
        count = len({notice['operator_id'] for notice in entries})
        rows.append((href(f'{base}assets/{slug}/#spot-access', symbol), str(count) if count else '—',
                     ' · '.join(label for mode, label in modes.items() if mode in documented_modes) or '—'))
    providers = [(href(operator.get('official_url'), operator['name']), str(len(operator['assets'])),
                  str(by_operator.get(operator['id'], '—'))) for operator in operators]
    quick_links = ' · '.join(href(f'{base}assets/{slug}/#spot-access', slug.upper())
                             for slug in ('btc', 'eth', 'xrp', 'sol', 'sui') if slug in slugs)
    find = '日本で購入できるかを銘柄別に調べる' if ja else 'Check whether an asset is available in Japan'
    jump = f'<p>{find} · {quick_links}</p>' if quick_links else ''
    result = (f'<p>{escape(intro)}</p><p>{date_label} {timestamp(last_review, language)}</p>{jump}'
              f'<h2 id="assets-in-japan">{asset_heading}</h2>{table(labels, rows)}'
              f'<h2>{operator_heading}</h2>{table(operator_labels, providers)}'
              f'<h2>{"集計方法" if ja else "Method"}</h2><p>{escape(mode_explanation)}</p>'
              f'<p>{retrieved_label} {timestamp(registry.get("retrieved_at"), language)}</p>')
    return result + sources(language, base, [(registry['source_url'], source_label)])


def write_search_pages(output, origin, public, market, slugs):
    registry = market['registry']
    for language in ('ja', 'en'):
        ja = language == 'ja'
        title = '仮想通貨の急騰・急落前の兆候｜出来高などを検証' if ja else 'Crypto Surge and Crash Signals: A Historical Test'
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
