"""Generate crawlable asset guides from the same content as the market dashboard."""
import json
import re
import subprocess
from html import escape
from urllib.parse import quote, urlsplit
from PIL import Image, ImageDraw, ImageFont
from ci.briefing import (DISCOVERY, JST, TOPICS, analysis_url, candidate_snapshot, discovery_topic, href, instant, quantum_row, rank_gainers,
                         signed, spot_symbols, timestamp)
from ci.research_context import FOCUS_ASSETS, SPOT_MODES, spot_mode_counts
from ci.sources import MARKET_TICKERS, SPECTRUM_LIVE
from ci.share_art import paste_portrait
from ci.asset_compare import CARDS, comparison as purpose_comparison, staking_release_link
from ci.asset_price_reference import render as price_reference
from ci.asset_data_status import status as asset_data_status
from ci.asset_cases import case_study, review_date as case_review_date
from ci.network_fee_compare import matched_rows as network_fee_rows, asset_summary as network_fee_summary
from ci.asset_visual_use import render as visual_use, REVIEWED as USE_REVIEWED, ENJ_REVIEWED
from ci.asset_risk import compute as risk_study, report as asset_risk_report, description as asset_risk_description
from ci.btc_coinlore_daily import report as btc_daily_report
from ci.turnover_position import turnover_rank_rows, ranked_asset_link
from ci.transfer_cost import asset_summary as transfer_fee_summary


SYMBOL = re.compile(r'[A-Z0-9][A-Z0-9.-]*')
CORE_NAMES = dict(BTC='Bitcoin', ETH='Ethereum', SOL='Solana', XRP='XRP', ADA='Cardano', DOGE='Dogecoin')
LABELS = {
    'ja': ('暗号資産の通貨解説', '日本の暗号資産市場', '公式資料・出典（外部）', 'キャラクター・取扱情報・ニュースを見る',
           ('歴史', '技術と合意方式', '用途と供給', '強みとリスク')),
    'en': ('Crypto asset guides', 'Japan crypto markets', 'Official sources (external)', 'See character, availability and news',
           ('History', 'Technology and consensus', 'Utility and supply', 'Strengths and risks')),
}


def catalog():
    command = ('import {guides} from "./web/guides.mjs"; '
               'process.stdout.write(JSON.stringify(guides));')
    return json.loads(subprocess.check_output(['node', '--input-type=module', '--eval', command]))


def routes(slug=''):
    return {'ja': f'/assets/{slug}', 'en': f'/en/assets/{slug}'}


def social_previews(output, market, registry, records):
    if not market:
        return {}
    eligible = spot_symbols(registry.get('venue_notices', []))
    ranked = rank_gainers(market['latest_tickers'], eligible, instant(market['built_at']))
    result = {}
    for rank, (symbol, ticker) in enumerate(ranked, 1):
        slug = symbol.lower()
        original = output / 'art' / f'{slug}.webp'
        if symbol not in records or not original.is_file():
            continue
        image = Image.new('RGB', (1200, 630), '#101b29')
        paste_portrait(image, original, (25, 20, 560, 590))
        draw = ImageDraw.Draw(image)
        for y, size, label, color in (
            (91, 38, 'Crypto Intelligence', '#d3e7fa'),
            (170, 65, f'{symbol}  |  #{rank}', '#eff7ff'),
            (263, 90, signed(ticker['change_24h']), '#62dfb6'),
            (385, 30, '24-hour USD change', '#eff7ff'),
            (451, 25, instant(ticker['time']).astimezone(JST).strftime('%Y-%m-%d %H:%M JST'), '#d3e7fa'),
            (494, 25, 'Source: Alternative.me', '#d3e7fa'),
        ):
            draw.text((610, y), label, font=ImageFont.load_default(size=size), fill=color)
        path = f'/art/share/{slug}.webp'
        target = output / path.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, quality=84)
        result[symbol] = path
    return result


def priority_asset_intro(market, symbol, access, details, language):
    ja = language == 'ja'
    i = int(not ja)
    links = []
    parts = []
    if quantum := quantum_row(market, symbol):
        links.append(href('#quantum', '量子対応の詳細' if ja else 'Quantum readiness'))
        stage = escape(quantum.get('short_stage', quantum['stage'])[i])
        primary = href(quantum['url'], '一次資料' if ja else 'Primary source')
        parts.append(f'<p><strong>{symbol}</strong> · {stage} · {primary} · {timestamp(quantum.get("reviewed_on"), language)}</p>')
    if access:
        links.append(href('#asset-access-quick', '国内業者の資料' if ja else 'Japan spot sources'))
    if 'id="price-moves"' in details:
        links.append(href('#price-moves', '価格変動・出典' if ja else 'Price moves and sources'))
    if not parts and not links:
        return ''
    return f'<div class="research-answer">{"".join(parts)}<p>{" · ".join(links)}</p></div>'



# Registry membership is not a promise of trading availability. Preserve the
# service and the dated notice, including stops and unverified modalities.
ACCESS_EXCEPTIONS = {
    'cutoff_passed': ('告知された取扱終了日を経過', 'Announced trading cutoff passed'),
    'delisted': ('取扱廃止の告知', 'Delisting notice'),
    'spot_paused': ('現物売買停止の告知', 'Spot trading suspended'),
    'order_book_paused': ('板取引停止の告知', 'Order book suspended'),
    'web_exchange_paused': ('Web取引所停止の告知', 'Web exchange suspended'),
    'dealer_paused': ('販売所停止の告知', 'Dealer service suspended'),
    'custody_only': ('保管のみ', 'Custody only'),
    'modes_unverified': ('取扱方式は未確認', 'Spot modes not verified'),
    'institutional_provider': ('法人向けサービスの資料', 'Institutional service disclosure'),
    'not_in_spot_disclosure': ('現物取扱の資料には未記載', 'Not in the spot disclosure'),
    'not_started_in_disclosure': ('資料の対象時点では未開始', 'Not started as of the disclosure'),
    'atm_locations_unverified': ('ATM設置・利用条件は未確認', 'ATM availability not verified'),
    'uses_jasmy': ('業者資料の記号はJASMY', 'Operator uses the JASMY symbol'),
    'uses_pol': ('業者資料の記号はPOL', 'Operator uses the POL symbol'),
}


def asset_access_receipts(registry, symbol):
    operators={row['id']:row for row in registry.get('operators',[])}
    registered={key for key,row in operators.items() if symbol in row.get('assets',{})}
    evidence=[row for row in registry.get('venue_notices',[]) if row.get('symbol')==symbol
              and row.get('state')=='spot_modes_listed' and row.get('operator_id') in operators
              and row.get('source_url') and row.get('retail_account_source_url')
              and set(row.get('modes',())) & SPOT_MODES.keys()]
    return operators,registered,evidence


def asset_access_search_metadata(registry, symbol, title, language, *, has_moves):
    """A narrowly scoped search-snippet experiment for observed BAT/ELF queries."""
    if symbol not in {'BAT','ELF'} or not registry.get('source_url'):
        return None
    _,_,evidence=asset_access_receipts(registry,symbol)
    confirmed=len({row['operator_id'] for row in evidence})
    if not confirmed:return None
    ja=language=='ja';i=int(not ja)
    counts=spot_mode_counts(evidence)
    modes='、'.join(f'{label[i]}{counts[mode]}社' for mode,label in SPOT_MODES.items() if counts[mode]) if ja else ', '.join(f'{label[i]}: {counts[mode]}' for mode,label in SPOT_MODES.items() if counts[mode])
    if ja:
        focus='価格動向と国内取扱取引所' if has_moves else '国内取扱取引所と通貨解説'
        detail=f'{symbol}の個人向け現物取扱を{confirmed}社の公式資料で確認（{modes}）。業者名・方式・確認日・取扱状況を掲載。'
        detail+=('価格変動は観測日・出典付き。' if has_moves else '')+'現在の注文可否は各社公式案内で確認してください。'
        return f'{title}の{focus} | Crypto Intelligence',detail
    focus='Price Moves and Japan Spot Listings' if has_moves else 'Japan Spot Listings and Asset Guide'
    operator_word='operator' if confirmed==1 else 'operators'
    detail=f'Individual spot access for {symbol} documented at {confirmed} {operator_word} ({modes}). See operator names, modes and source dates. '
    detail+=('Dated price moves and their sources. ' if has_moves else '')+'Check current availability with each operator.'
    return f'{title}: {focus} | Crypto Intelligence',detail


def asset_access_quick(registry, symbol, language):
    """A concise, crawlable answer to the asset-specific Japan access question."""
    ja=language=='ja'; i=int(not ja)
    source=registry.get('source_url')
    if not source:return ''
    operators,registered,evidence=asset_access_receipts(registry,symbol)
    by_operator={row['operator_id'] for row in evidence}
    counts=spot_mode_counts(evidence)
    count_text=(f'金融庁届出記載 {len(registered)}社 · 個人の現物取扱資料 確認{len(by_operator)}社' if ja else
                f'FSA register: {len(registered)} operators · documented individual spot access: {len(by_operator)}')
    count=(f'<p data-access-summary><strong>{count_text}</strong></p>')
    modes=' · '.join(f'{label[i]} {counts[mode]}' for mode,label in SPOT_MODES.items())
    date=escape(str(registry.get('observed_at') or '—'))
    date_link=href(source,'金融庁届出原本' if ja else 'FSA register source')
    detail=[]
    for key in sorted(by_operator,key=lambda key:(operators[key]['name'],key)):
        rows=[row for row in evidence if row['operator_id']==key]
        # Keep each mode bound to the actual notice that establishes it.
        per_mode=[]
        for mode,label in SPOT_MODES.items():
            receipts=sorted({(row['source_url'],str(row.get('reviewed_at') or ''))
                          for row in rows if mode in row.get('modes',[])})
            if receipts:
                per_mode.append(' / '.join(href(url,label[i])+(f' · {timestamp(checked,language)}' if checked else '') for url,checked in receipts))
        detail.append(f'<li data-operator-id="{escape(key,quote=True)}">{escape(operators[key]["name"])}：'+ ' · '.join(per_mode)+'</li>')
    disclaimer=('資料で確認した件数であり、現時点の注文可否ではありません。未確認は取扱なしを意味しません。' if ja else
                'These are documented disclosures, not live order availability. Unverified does not mean unavailable.')
    if detail:
        toggle='方式別の業者名・根拠を見る' if ja else 'See operators and evidence by spot mode'
        details=f'<details class="source-details"><summary>{toggle}</summary><ul>{"".join(detail)}</ul></details>'
    else:
        details='<p>'+('個人口座の現物取扱資料は未収録。' if ja else 'No individual spot-access documents collected.')+'</p>'
    links=href('#spot-access','個人口座の条件' if ja else 'Individual account terms')
    if registered:links+=' · '+href('#access-evidence','取扱停止・終了予定等' if ja else 'Suspensions, cutoffs and access context')
    title=f'{symbol}の国内取扱・取引方式' if ja else f'{symbol}: Japan spot access and trading modes'
    return (f'<section class="research-answer" id="asset-access-quick" data-registered="{len(registered)}" data-confirmed="{len(by_operator)}">'
            f'<h2>{title}</h2>{count}<p data-access-modes>{modes}</p>{details}'
            f'<p>{date_link} · {date} · {timestamp(registry.get("retrieved_at"),language)}<br>{disclaimer} {links}</p></section>')


def asset_access_context(registry, symbol, access, language, market=None):
    """Actual register/notice reconciliation and limits of market observations."""
    ja = language == 'ja'
    i = int(not ja)
    base = '/' if ja else '/en/'
    registered = [operator for operator in registry.get('operators', []) if symbol in operator.get('assets', {})]
    source = registry.get('source_url')
    if not source or not registered:
        return ''
    by_id = {operator['id']: operator for operator in registry['operators']}
    confirmed = {row['operator_id'] for row in access} & {row['id'] for row in registered}
    mode_counts = spot_mode_counts([row for row in access if row['operator_id'] in confirmed])
    names = '、'.join(row['name'] for row in registered) if ja else '; '.join(row['name'] for row in registered)
    if ja:
        opening = f'金融庁の届出一覧に{symbol}が記載される業者は{len(registered)}社。そのうち現物取扱と個人口座条件を公式資料で確認できたのは{len(confirmed)}社です。'
        register_label = '届出業者'
        source_label = '金融庁の登録一覧（原本）'
        disclaimer = '届出記載は現在の売買可否の証明ではありません。資料にない業者を「取扱なし」とは判定していません。'
    else:
        opening = f'{len(registered)} operators report {symbol} in the Japan FSA register. For {len(confirmed)} of them we found both spot-access and individual-account disclosures.'
        register_label = 'Reporting operators'
        source_label = 'Original Japan FSA register'
        disclaimer = 'A register entry does not prove that orders are currently available. Missing documents do not mean that a venue does not offer the asset.'
    mode_text = ' / '.join(f'{SPOT_MODES[mode][i]} {count}' for mode, count in mode_counts.items() if count)
    if mode_text:
        opening += (' 確認内訳：' + mode_text + '。') if ja else (' Documented modes: ' + mode_text + '.')
    edition = str(registry.get('observed_at') or '')
    when = timestamp(registry.get('retrieved_at'), language)
    body = f'<p>{escape(opening)}</p><p>{escape(register_label)}：{escape(names)}。{href(source, source_label)} · {escape(edition)} · {when}</p>'
    entries = []
    for row in registry.get('venue_notices', []):
        if row.get('symbol') != symbol or row.get('operator_id') not in by_id:
            continue
        state = row.get('state')
        label = ACCESS_EXCEPTIONS.get(state)
        if not label and row.get('institutional_only'):
            label = ('法人限定の取扱資料', 'Institutional-only listing')
        if row.get('paused_modes'):
            labels = ' / '.join(SPOT_MODES[mode][i] for mode in row['paused_modes'] if mode in SPOT_MODES)
            entries.append(f'<li>{escape(by_id[row["operator_id"]]["name"])}：{escape(labels)} {("停止中" if ja else "Suspended")} · {href(row["source_url"], "公式告知" if ja else "Official notice")}</li>')
        for mode, end_at in row.get('planned_mode_ends', {}).items():
            mode_label = SPOT_MODES[mode][i]
            entries.append(f'<li>{escape(by_id[row["operator_id"]]["name"])}：{escape(mode_label)} {("発表された終了予定" if ja else "Announced cutoff")} {timestamp(end_at, language)} · {href(row["planned_mode_source_url"], "公式告知" if ja else "Official notice")}</li>')
        if not label or not row.get('source_url'):
            continue
        name = by_id[row['operator_id']]['name']
        if row.get('service'):
            name += ' / ' + row['service']
        date = f' · {timestamp(row.get("date"), language)}' if row.get('date') else ''
        entries.append(f'<li>{escape(name)}：{escape(label[i])}{date} · {href(row["source_url"], "公式告知" if ja else "Official notice")} · {timestamp(row.get("reviewed_at"), language)}</li>')
    if entries:
        heading = '取扱停止・終了予定・表記差・未確認の内訳' if ja else 'Suspensions, announced cutoffs, symbol differences and unverified access'
        body += f'<h3>{heading}</h3><ul>{"".join(dict.fromkeys(entries))}</ul>'
    if symbol == 'BCC':
        note = ('bitbankのBCCと、他の登録業者が使うBCHはBitcoin Cashの取扱記号です。価格データはBCHのページで別に確認し、BCCという記号だけで別資産の価格を混ぜないでください。'
                if ja else 'bitbank uses BCC for Bitcoin Cash; other registered operators use BCH. Check the BCH asset page for separately documented market observations; do not match price feeds solely by the BCC ticker.')
        body += f'<p>{escape(note)} {href(base + "assets/bch/", "BCHの取扱・市場資料" if ja else "BCH market and access evidence")}</p>'
    if market is not None and not ((market.get('indicative_jpy', {}).get(symbol) or {}).get('amount_jpy') or (market.get('latest_tickers', {}).get(symbol) or {}).get('value') or (market.get('reference_jpy', {}).get(symbol) or {}).get('rows')):
        note = ('当サイトの市場データにはこの記号に対応する参考価格が未収録です。0円や値動きなしという意味ではなく、価格・騰落率に関する判定は行いません。'
                if ja else 'The market dataset contains no reference price mapped to this symbol. This does not mean a zero price or no movement; no price-move conclusion is drawn.')
        body += f'<p>{escape(note)}</p>'
    body += f'<p>{escape(disclaimer)}</p>'
    return f'<section id="access-evidence"><h2>{"国内取扱の根拠と確認状況" if ja else "Japan access: register and evidence status"}</h2>{body}</section>'


def asset_signal_coverage_links(market, symbol, language, price_report):
    """Point readers of sparse asset guides to the full assessment evidence."""
    if not market or not price_report:
        return ''
    signals = market.get('signals', {})
    rules = signals.get('rules', {})
    if not signals.get('coverage_path') or not rules or symbol not in market.get('quote_audit', {}).get('by_asset', {}):
        return ''
    assessed = sum(signals.get('coverage', {}).get(rule, {}).get(symbol, {}).get('checks', 0) > 0
                   for rule in rules)
    ja = language == 'ja'
    text = (f'{symbol}では{len(rules)}種類の条件のうち、これまでに正式な判定記録があるのは{assessed}種類です。'
            '判定記録がないことは、値動きや取引の有無を示しません。' if ja else
            f'{symbol} has formal assessment records for {assessed} of {len(rules)} rules. '
            'A missing assessment does not establish whether prices moved or trades occurred.')
    guide = href(price_report[language] + '#current-rule-coverage',
                 '他銘柄との判定範囲の比較' if ja else 'Compare assessment coverage across assets')
    download = href('/signal-evidence.csv', '銘柄・条件別の判定データ（CSV）' if ja else 'Asset-by-rule evidence (CSV)')
    return f'<p id="assessment-coverage">{escape(text)} {guide} · {download}</p>'


def reference_coverage_metrics(market):
    """Count retained six-hour slots; absent observations are not zero prices."""
    archive = (market or {}).get('reference_archive', {})
    if (archive.get('source_url') != SPECTRUM_LIVE or archive.get('path') != 'reference-observations.json'
            or archive.get('slot_hours') != 6 or type(archive.get('slots')) is not int
            or archive['slots'] <= 0 or not isinstance(archive.get('by_asset'), dict)):
        return None
    try:
        first, latest = (instant(archive[key]) for key in ('first', 'latest'))
        if first.utcoffset() is None or latest.utcoffset() is None:
            return None
        expected = int(latest.timestamp() // 21600 - first.timestamp() // 21600) + 1
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        return None
    saved = archive['slots']
    counts = archive['by_asset']
    if (latest < first or not 0 < saved <= expected <= 360
            or any(type(count) is not int or not 0 < count <= saved for count in counts.values())):
        return None
    return first, latest, expected, saved, counts


def reference_archive_count(market, symbol, language):
    metrics = reference_coverage_metrics(market)
    if not metrics:
        return ''
    _, _, _, saved, counts = metrics
    count = counts.get(symbol, 0)
    label = (f'観測 {count}/{saved}枠' if count else '観測未収録') if language == 'ja' else (
        f'{count}/{saved} saved slots' if count else 'No saved observations')
    return f' <small class="market-meta" data-reference-slots="{count}">{label}</small>'


def reference_directory_summary(market, symbols, language):
    metrics = reference_coverage_metrics(market)
    if not metrics:
        return ''
    first, latest, expected, saved, counts = metrics
    universe = set(symbols)
    covered = len(universe & counts.keys())
    complete = sum(counts.get(symbol) == saved for symbol in universe)
    ja = language == 'ja'
    title = '価格履歴はどこまで確認できる？' if ja else 'How complete are the reference price histories?'
    general = (f'この一覧の{len(universe)}銘柄中、{covered}銘柄に保存済みのUSD参考価格があり、'
               f'{complete}銘柄は保存された{saved}枠すべてに観測があります。期間内の6時間枠は{expected}枠、'
               f'アーカイブ保存なしは{expected-saved}枠です。'
               if ja else f'Of the {len(universe)} assets in this directory, {covered} have saved indicative USD prices; '
               f'{complete} of them are represented in all {saved} retained slots. The period spans {expected} six-hour slots, '
               f'of which {expected-saved} have no archive record.')
    note = ('一覧の「観測」は、全期間に保存できた枠のうちその銘柄の価格が記録された枠数です。'
            '全銘柄共通の保存なしと、保存された枠での銘柄別欠測は別です。'
            '未収録・欠測は価格0、取引なし、取引所の休止を意味しません。'
            'この履歴は複数市場の参考価格であり、日足終値・国内の約定価格・連続6時間足ではありません。'
            if ja else 'The count beside each asset is its observed slots out of the retained archive, not the total calendar slots. '
            'A missing archive slot and a missing asset within a retained slot are different. '
            'Neither means zero price, no trading or a venue suspension. These are multi-venue indicative quotes, '
            'not daily closes, Japanese execution prices or continuous six-hour candles.')
    source = href(SPECTRUM_LIVE, 'CoinSpectrum · CC BY 4.0')
    download = href('/reference-observations.json', '保存した観測データ（JSON）' if ja else 'Saved observations (JSON)')
    return (f'<section id="reference-archive-coverage"><h2>{title}</h2><p class="research-answer">{escape(general)}</p>'
            f'<p>{timestamp(first.isoformat(), language)} – {timestamp(latest.isoformat(), language)}</p><p>{escape(note)}</p>'
            f'<p>{source} · {download}</p></section>')


def asset_reference_coverage(market, symbol, language):
    metrics = reference_coverage_metrics(market)
    if not metrics:
        return ''
    first, latest, expected, saved, counts = metrics
    count = counts.get(symbol, 0)
    ja = language == 'ja'
    heading = '参考価格の観測履歴' if ja else 'Indicative price observation history'
    note = (f'{symbol}は、期間内{expected}枠のうち保存された{saved}枠中{count}枠でUSD参考価格が記録されました。'
            f'アーカイブ全体の保存なし{expected-saved}枠、保存枠内での銘柄別欠測{saved-count}枠。'
            if ja else f'{symbol} has indicative USD prices in {count} of {saved} retained slots out of {expected} calendar slots. '
            f'{expected-saved} slots lack an archive record; {saved-count} retained slots lack this asset.')
    if not count:
        note += (' この観測方式では未収録です。' if ja else ' No observations for this asset are retained by this method.')
    explanation = ('6時間ごとの保存枠であり、連続した日足や国内約定価格ではありません。欠測・未収録は価格0や取引休止を意味しません。'
                   if ja else 'These are six-hour storage slots, not daily candles or domestic executions. Missing observations do not mean zero price or a trading suspension.')
    overview = href(routes()[language] + '#reference-archive-coverage', '全銘柄の観測比較' if ja else 'Compare all assets')
    chart = (' · ' + href(analysis_url(symbol, language), '保存価格のグラフ' if ja else 'Saved-price chart')) if count else ''
    data = href('/reference-observations.json', '保存データ（JSON）' if ja else 'Saved data (JSON)')
    return (f'<section id="reference-history-coverage"><h2>{heading}</h2><p>{escape(note)}</p>'
            f'<p>{timestamp(first.isoformat(), language)} – {timestamp(latest.isoformat(), language)} · {href(SPECTRUM_LIVE, "CoinSpectrum · CC BY 4.0")}</p>'
            f'<p>{escape(explanation)} {overview}{chart} · {data}</p></section>')


# First-party migration disclosures, reviewed 27 December 2026 JST. Keep
# the current network state distinct from historical prices and venue access.
MIGRATION_ASSETS = {
    'LSK': ('L2終了・Ethereumトークンへの転換', 'L2 closure and Ethereum token',
            '2026年11月9日にLisk Chain終了。LSKはEthereum上で存続し、旧ステーキングは終了。',
            'Lisk Chain closed November 9, 2026. LSK remains on Ethereum; legacy staking ended.'),
    'ZIL': ('旧チェーン停止・Ethereumへの移行', 'Legacy chain freeze and Ethereum migration',
            'Zilliqa 2は2026年12月18日UTCに停止。ZILの1対1移行申請は2027年1月4日頃の予定。',
            'Zilliqa 2 froze December 18, 2026 UTC. One-for-one migration claims are expected around January 4, 2027.'),
}


def write_pages(output, origin, public, registry, *, market=None, news=None, listing_report=None, price_report=None):
    names = {}
    operators = {operator['id']: operator['name'] for operator in registry['operators']}
    evidence = {}
    for notice in registry.get('venue_notices', []):
        if notice.get('retail_account_source_url') and notice['operator_id'] in operators:
            evidence.setdefault(notice['symbol'], []).append(notice)
    for operator in registry['operators']:
        for symbol, name in operator['assets'].items():
            names.setdefault(symbol, name)
    for symbol, source in registry.get('supplemental_assets', {}).items():
        names.setdefault(symbol, source['name'])
    records = {}
    modified = {}
    for symbol, guide in sorted(catalog().items()):
        if symbol not in names or not SYMBOL.fullmatch(symbol):
            continue
        parsed = urlsplit(guide['source'])
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None:
            raise ValueError(f'Unexpected official guide URL for {symbol}')
        if any(len(guide[language]) != 4 or any(not text.strip() for text in guide[language]) for language in LABELS):
            raise ValueError(f'Incomplete guide for {symbol}')
        records[symbol] = guide

    previews = social_previews(output, market, registry, records)
    measured_network_fees = {r["symbol"]:r for r in network_fee_rows(market)}
    risk = risk_study(market) if market and price_report else None
    symbols = list(records)
    turnover_positions = turnover_rank_rows(market, {s.lower() for s in symbols})
    for language, (index_title, home_label, sources, view, sections) in LABELS.items():
        lang_index = 0 if language == 'ja' else 1
        base = '/' if language == 'ja' else '/en/'
        directory = routes()[language]
        analysis_label = '銘柄分析を開く' if language == 'ja' else 'Open asset analysis'
        index = []
        for position, (symbol, guide) in enumerate(records.items()):
            name = names[symbol] if language == 'ja' else guide.get('name', CORE_NAMES.get(symbol, symbol))
            if language == 'ja':
                name = {'BTC': 'ビットコイン', 'ETH': 'イーサリアム', 'XRP': 'リップル（XRP）', 'SOL': 'ソラナ', 'ADA': 'カルダノ', 'DOGE': 'ドージコイン'}.get(symbol, name)
            title = name if name == symbol or f'（{symbol}）' in name else f'{name} ({symbol})'
            slug = symbol.lower() + '/'
            path = routes(slug)[language]
            aliases={symbol,names[symbol],guide.get('name') or CORE_NAMES.get(symbol,symbol),name}
            aliases.update((market or {}).get('asset_search_names',{}).get(symbol,[]))
            alias_json=escape(json.dumps(sorted(alias for alias in aliases if isinstance(alias,str) and alias),ensure_ascii=False,separators=(',', ':')),quote=True)
            index.append(f'<li data-directory-symbol="{escape(symbol,quote=True)}" data-directory-names="{alias_json}"><a href="{path}">{escape(title)}</a>' + reference_archive_count(market, symbol, language) + '</li>')
            heading = title
            search = None
            description = guide[language][0]
            access = evidence.get(symbol, [])
            intro = ''
            body = ''.join(f'<section><h2>{heading}</h2><p>{escape(text)}</p></section>'
                           for heading, text in zip(sections, guide[language]))
            if symbol == 'XRP':
                tag_href = base + 'guides/japan-crypto-spot-check/#xrp-destination-tag'
                tag_label = ('XRP宛先タグを忘れた・間違えた場合：国内4社の公式案内比較' if language == 'ja'
                             else 'Missing or incorrect XRP destination tags: four Japanese operator policies')
                body = f'<p class="research-answer" id="xrp-destination-tag-link">{href(tag_href,tag_label)}</p>' + body
            if market:
                details, day = candidate_snapshot(market, symbol, language, (news or {}).get(symbol, []))
                if details:
                    relative_position=ranked_asset_link(turnover_positions,symbol,language)
                    if relative_position and 'id="turnover"' in details:
                        # A single reciprocal link, inside the existing data disclosure.
                        start=details.index('id="turnover"')
                        end=details.index('</details>',start)
                        details=details[:end]+relative_position+details[end:]
                    body = '<section class="asset-evidence">' + details + '</section>' + body
                    body += ('<details class="source-details" id="cite"><summary>引用・共有</summary><p>引用には銘柄ページ、観測時刻、元データの出典を添えてください。'
                             'データ・グラフの再利用は出典ごとの許諾条件をご確認ください。</p>' if language == 'ja' else
                             '<details class="source-details" id="cite"><summary>Cite and share</summary><p>Include this asset URL, observation time and the original source. Follow the source’s terms when reusing charts or data.</p>')
                    body += ('<p><a href="/market-brief.json">' + ('投稿・引用用の市場データとグラフ（JSON）' if language == 'ja' else
                             'Market data and charts for citation and posts (JSON)') + '</a> · '
                             f'<a href="{base}terms/#research-policy">'
                             + ('出典・編集方針' if language == 'ja' else 'Sources and editorial policy') + '</a></p></details>')
                # A specific reciprocal link lets readers of individual currency
                # guides discover the source-backed comparison, without a new URL.
                if symbol in CARDS:
                    comparison_href = base + 'assets/#asset-purpose-compare'
                    comparison_label = ('ビットコイン・ETH・XRPなど主要銘柄の用途・合意・供給を比較' if language == 'ja'
                                        else 'Compare Bitcoin, ETH, XRP and other major assets by use, consensus and supply')
                    body = f'<p class="research-answer" id="major-asset-comparison-link">{href(comparison_href,comparison_label)}</p>' + body
                if day:
                    modified[path] = day
                if stake_link := staking_release_link(records,symbol,language):
                    body = stake_link + body
                    modified[path] = max(modified.get(path,''),'2027-01-03')
                topics = [topic for asset, topic in DISCOVERY if asset == symbol and discovery_topic(market, symbol, topic)]
                has_moves = 'id="price-moves"' in details
                if symbol in FOCUS_ASSETS:
                    intro = priority_asset_intro(market, symbol, access, details, language)
                    if intro:
                        topics_shown = []
                        if quantum_row(market, symbol):
                            topics_shown.append('量子耐性' if language == 'ja' else 'Quantum Readiness')
                        if access:
                            topics_shown.append('日本の現物取扱' if language == 'ja' else 'Japan Spot Access')
                        phrase = ('・' if language == 'ja' else ' and ').join(topics_shown)
                        search = (f'{title}の{phrase} | Crypto Intelligence' if language == 'ja'
                                  else f'{title}: {phrase} | Crypto Intelligence')
                        description = (f'{title}の{phrase}を、確認日と公式出典を添えて掲載します。'
                                       if language == 'ja' else f'Check {phrase.lower()} for {title}, with dates and first-party sources.')
                        if has_moves:
                            description += (' 日付と出典付きの騰落率も掲載。' if language == 'ja' else ' Includes dated price moves and their sources.')
                if topics and not intro:
                    subject = TOPICS[topics[0]][lang_index]
                    heading = f'{title}の{subject}' if language == 'ja' else f'{title}: {subject}'
                    search = heading + ('・銘柄分析 | Crypto Intelligence' if language == 'ja' else ' and Asset Analysis | Crypto Intelligence')
                    description = (f'{title}の{subject}を、観測日時、確認方法、出典とともに掲載。価格、関連ニュース、国内取扱情報も確認できます。'
                                   if language == 'ja' else f'{subject} for {title}, with observation dates, methods and sources. See price data, related news and documented spot access in Japan.')
                elif has_moves and not intro:
                    focus = ('価格変動・出来高' if symbol in market.get('rolling_turnover', {}) else '価格変動の分析') if language == 'ja' else (
                        'Price Moves and Volume' if symbol in market.get('rolling_turnover', {}) else 'Price Move Analysis')
                    search = f'{title}の{focus} | Crypto Intelligence' if language == 'ja' else f'{title}: {focus} | Crypto Intelligence'
                    description = (f'{title}の騰落率、観測日と出典を確認。国内取扱の資料と技術・用途も掲載。'
                                   if language == 'ja' else f'See dated {title} price changes and their sources, alongside Japan spot documentation, technology and uses.')
                elif access and not intro:
                    search = (f'{title}の国内取扱・通貨解説 | Crypto Intelligence' if language == 'ja' else
                              f'{title}: Japan Spot Listings and Asset Guide | Crypto Intelligence')
                    description = (f'{title}の国内現物取扱と個人口座条件を公式資料で確認。通貨の用途、供給とリスクも解説します。'
                                   if language == 'ja' else f'Find official Japan spot listings and individual account evidence for {title}, plus its uses, supply and risks.')
                elif not intro:
                    search = (f'{title}の仕組み・用途・リスク | Crypto Intelligence' if language == 'ja' else
                              f'{title}: Technology, Uses and Risks | Crypto Intelligence')
            if market and (reference:=price_reference(market,symbol,language)):
                intro += reference
                # Search wording is conditional on a visible, reconciled quote.
                search = (f'{title}の参考円価格・推移と国内取扱 | Crypto Intelligence' if language=='ja' else
                          f'{title} Indicative JPY Price, History and Japan Access | Crypto Intelligence')
                description = ('観測日・出典・公表為替を明記した保存参考円価格、数量換算、価格推移と国内個人口座取扱の根拠。現在値・約定価格とは異なります。' if language=='ja' else
                               'Saved indicative JPY price with source time, published FX, quantity conversion, price history and Japan individual-access evidence. Not a current or executable quote.') + ' ' + description
            if market:
                intro += asset_access_quick(registry,symbol,language)
            if market and (coverage_status:=asset_data_status(market,symbol,language)):
                intro += coverage_status
            if migration := MIGRATION_ASSETS.get(symbol):
                status = migration[lang_index]
                description = migration[lang_index + 2]
                search = f'{title} · {status} | Crypto Intelligence'
                heading = f'{title}：{status}' if language == 'ja' else f'{title}: {status}'
                checked = '2026年12月27日確認' if language == 'ja' else 'Reviewed December 27, 2026 JST'
                source = href(guide['source'], '公式移行・状況資料' if language == 'ja' else 'Official migration or status disclosure')
                migration_note = (f'<div id="migration-status" class="research-answer"><p><strong>{escape(description)}</strong></p>'
                                  f'<p><time datetime="2026-12-27">{checked}</time> · {source}</p></div>')
                intro = migration_note + intro
                modified[path] = max(modified.get(path, ''), '2026-12-27')
            if case := case_study(symbol, language):
                body = case + body
                modified[path] = max(modified.get(path, ''), case_review_date(symbol))
                if symbol not in {'BAT','LINK'}:
                    case_subject = {'GALA': ('発行量・ガラの追加発行案', 'GALA supply and issuance proposal'),
                                    'IOST': ('IOST 3.0・BNB Chain L2', 'IOST 3.0 and BNB Chain L2'),
                                    'DEP': ('DEAPcoinのゲーム用途', 'DEAPcoin gaming use case'),
                                    'XRP': ('エスクロー解除と売却', 'Escrow release and sales')}[symbol][lang_index]
                    search = f'{title} · {case_subject} | Crypto Intelligence'
                    description = guide[language][2]
            if risk and (risk_body:=asset_risk_report(risk,symbol,language)):
                description += asset_risk_description(risk,symbol,language)
                evidence_section='<section class="asset-evidence">'+details+'</section>'
                body=body.replace(evidence_section,evidence_section+risk_body,1) if details and evidence_section in body else risk_body+body
            if symbol=='BTC' and market and (btc_context:=btc_daily_report(market,language)):
                description += (' 別配信のBTC確定UTC日足による7・30・60日騰落率も比較。' if language=='ja' else ' Includes independent BTC daily 7-, 30- and 60-day returns.')
                evidence_section='<section class="asset-evidence">'+details+'</section>'
                body=body.replace(evidence_section,evidence_section+btc_context,1) if details and evidence_section in body else btc_context+body
            if access:
                h2 = '国内の個人取扱資料' if language == 'ja' else 'Official disclosures for individual access in Japan'
                count = len({notice['operator_id'] for notice in access})
                hint = (f'現物取扱と個人口座条件を公式資料で確認できたのは{count}業者です。注文の可否は業者の案内でご確認ください。'
                        if language == 'ja' else f'Official spot handling and individual account terms are documented for {count} operators. Confirm current order availability with the operator.')
                links = {(operators[notice['operator_id']], notice['source_url'],
                          notice['retail_account_source_url'], notice.get('reviewed_at') or '')
                         for notice in access}
                account_label = '個人口座の条件' if language == 'ja' else 'Individual account terms'
                listed = ''.join(f'<li>{href(url, operator)} · {href(account, account_label)}'
                                 + (f' · {timestamp(checked, language)}' if checked else '') + '</li>'
                                 for operator, url, account, checked in sorted(links))
                body += f'<section id="spot-access"><h2>{h2}</h2><p>{hint}</p><details class="source-details"><summary>{("業者別の出典" if language == "ja" else "Sources by operator")}</summary><ul>{listed}</ul></details></section>'
            elif market:
                body += ('<section id="spot-access"><h2>国内の個人取扱資料</h2><p>現物取扱と個人口座条件を併せて確認できた資料は未収録です。</p></section>'
                         if language == 'ja' else '<section id="spot-access"><h2>Individual access in Japan</h2><p>No documentation for both spot handling and individual account access has been collected for this asset.</p></section>')
            body += asset_access_context(registry, symbol, access, language, market)
            if listing_report:
                label = '国内取引所・販売所の取扱比較' if language == 'ja' else 'Compare Japan spot listings'
                body += f'<p><a href="{listing_report[language]}">{label}</a></p>'
            if price_report and market.get('history', {}).get(symbol):
                label = '仮想通貨の急騰・急落の過去検証' if language == 'ja' else 'Historical research on sharp gains and losses'
                body += f'<p><a href="{price_report[language]}">{label}</a></p>'
            if market:
                body += asset_reference_coverage(market, symbol, language)
                body += asset_signal_coverage_links(market, symbol, language, price_report)
                body += f'<p>{href(base + "news/", "仮想通貨の公式ニュースと解説" if language == "ja" else "Crypto news from official sources")}</p>'
            body += (f'<p><a href="{escape(guide["source"], quote=True)}">{sources}</a></p>'
                     f'<p><a href="{base}#profiles/{quote(symbol)}">{view}</a> · '
                     f'<a href="{directory}">{index_title}</a></p>')
            image = previews.get(symbol, f'/art/{symbol.lower()}.webp')
            actions = (f'<nav class="asset-share" aria-label="{"銘柄の共有と分析" if language == "ja" else "Asset sharing and analysis"}">'
                       f'<a href="{base}#signals/{quote(symbol)}/chart">{analysis_label}</a>'
                       f'<button id="asset-share" type="button" hidden>{"共有" if language == "ja" else "Share"}</button>'
                       f'<button id="asset-copy" type="button" hidden>{"リンクをコピー" if language == "ja" else "Copy link"}</button>'
                       '<span id="asset-shared" role="status"></span></nav>')
            if market and (targeted_metadata:=asset_access_search_metadata(registry,symbol,title,language,has_moves=has_moves)):
                search,description=targeted_metadata
            if lesson := visual_use(symbol, language, market):
                intro = lesson + intro
                modified[path] = max(modified.get(path, ''), ENJ_REVIEWED if symbol=='ENJ' else USE_REVIEWED)
                has_reference = bool(market and reference)
                if symbol == 'ETH':
                    search = (('イーサリアム（ETH）とは？ガス代・手数料と参考円価格' if has_reference else 'イーサリアム（ETH）とは？ガス代と手数料')
                              if language == 'ja' else
                              ('What is Ethereum? ETH Gas Fees and Indicative Price' if has_reference else 'What is Ethereum? ETH Gas Fees')) + ' | Crypto Intelligence'
                    description = ('ETHの使い道とガス代の仕組み、基本料金の焼却を図解。' if language == 'ja' else
                                   'Learn what ETH does, how gas fees work and why the base fee is burned. ')
                elif symbol == 'ENJ':
                    observed='id="enj-market-observation"' in lesson
                    search = (('エンジンコイン（ENJ）とは？使い道・価格変動と出来高' if observed else 'エンジンコイン（ENJ）とは？使い道とゲームNFT') if language=='ja' else ('What is Enjin Coin (ENJ)? Uses, Price Moves and Turnover' if observed else 'What is Enjin Coin (ENJ)? Uses and Gaming NFTs')) + ' | Crypto Intelligence'
                    description = ('ゲームNFTの取引手数料を運営が肩代わりするFuel Tankと、ENJをアイテムに組み込む仕組みを解説。' if language=='ja' else 'Understand Fuel Tanks that sponsor game NFT transactions and ENJ infusion. ')
                    if observed: description+=('出典付き価格変動・出来高も掲載。' if language=='ja' else 'Includes dated market price and turnover observations. ')
                elif symbol == 'SOL':
                    search = (('ソラナ（SOL）の送金手数料はいくら？ 基本・優先料金と参考円価格' if has_reference else 'ソラナ（SOL）の送金手数料はいくら？ 基本・優先料金')
                              if language == 'ja' else
                              ('Solana (SOL) Transfer Fees: Base, Priority and Indicative JPY' if has_reference else 'Solana (SOL) Transfer Fees: Base and Priority')) + ' | Crypto Intelligence'
                    description = ('SOL送金の基本手数料は1署名で0.000005 SOL。優先手数料の計算例とネットワーク料金・取引所出庫料金の違いを解説。' if language == 'ja' else
                                   'One signature costs a base fee of 0.000005 SOL. Compare worked priority-fee examples and network versus exchange withdrawal charges. ')
                else:
                    search = (('リップル（XRP）とは？送金・エスクロー解除・参考円価格' if has_reference else 'リップル（XRP）とは？送金とエスクロー解除')
                              if language == 'ja' else
                              ('What is XRP? Payments, Escrow and Indicative Price' if has_reference else 'What is XRP? Payments and Escrow')) + ' | Crypto Intelligence'
                    description = ('XRPを使う送金と直接交換・中継の違いを図解。エスクロー解除と売却の違いをRipple公式の2022年実績で解説。' if language == 'ja' else
                                   'See XRP bridge payments and the distinction between escrow release and sales using Ripple’s historical Q1 2022 figures. ')
                if has_reference:
                    description += ('参考円価格も出典付きで掲載。' if language == 'ja' else 'Includes sourced indicative prices. ')
                if access:
                    description += ('国内取扱の公式資料も確認できます。' if language == 'ja' else 'See documented Japan spot access.')
            if symbol in measured_network_fees:
                intro += network_fee_summary(measured_network_fees[symbol],language)
                modified[path] = max(modified.get(path,''),'2026-12-31')
            transfer_summary = transfer_fee_summary(symbol,language) if market else ''
            if transfer_summary:
                intro += transfer_summary
                modified[path] = max(modified.get(path,''),'2027-01-02')
            social_description = description
            ticker = (market or {}).get('latest_tickers', {}).get(symbol, {})
            if 'change_24h' in ticker and ticker['source_url'] == MARKET_TICKERS:
                when = re.sub('<[^>]+>', '', timestamp(ticker['time'], language))
                change = signed(ticker['change_24h'])
                social_description = (f'{title} USD建て24時間変動率 {change} · {when}観測 · Alternative.me' if language == 'ja' else
                                      f'{title} 24h USD move {change} · observed {when} · Alternative.me')
            neighbors = []
            for offset, ja, en in ((-1, '前の銘柄', 'Previous asset'), (1, '次の銘柄', 'Next asset')):
                adjacent = position + offset
                if 0 <= adjacent < len(symbols):
                    neighbor = symbols[adjacent]
                    neighbors.append(f'<li>{href(directory + neighbor.lower() + "/", (en if lang_index else ja) + " " + neighbor)}</li>')
            if neighbors:
                label = 'Browse asset guides' if lang_index else 'ほかの銘柄を読む'
                body += f'<nav aria-label="{label}"><ul class="search-reports">{"".join(neighbors)}</ul></nav>'
            write_page(output, origin, public, language, routes(slug), heading, description, home_label, body,
                       search=search, image=image if (output / image.lstrip('/')).is_file() else None,
                       actions=actions, social_description=social_description, intro=intro)
        description = ('国内登録銘柄の日英解説。歴史、技術、用途、供給の仕組み、リスクと公式資料を掲載。'
                       if language == 'ja' else
                       'Browse crypto asset guides for Japan, with each asset’s history, technology, supply, risks and official sources.')
        compare = purpose_comparison(market, registry, records, language)
        if compare:
            description += (' BTC・ETH・XRP・SOL・ADA・DOGEの用途、合意方式、供給上限の違いを比較。' if language == 'ja' else
                            ' Compare the utility, technology and supply of major assets such as BTC, ETH and XRP.')
        if 'id="staking-release-comparison"' in compare:
            description += (' ETH・SOL・ADAのステーキング解除条件も公式資料で比較。' if language=='ja' else ' Compare native staking exit conditions for ETH, SOL and ADA.')
            modified[routes()[language]] = max(modified.get(routes()[language],''),'2027-01-03')
        directory_heading = '全銘柄の通貨解説一覧' if language == 'ja' else 'All crypto asset guides'
        directory_title = ('ビットコイン・イーサリアム・リップルなど仮想通貨の違い' if language == 'ja' else 'Crypto asset differences: Bitcoin, Ethereum, XRP and more') if compare else index_title
        search_label='名前・銘柄記号を検索' if language=='ja' else 'Search by name or ticker'
        search_placeholder='例：リップル、XRP、びっとこいん' if language=='ja' else 'e.g. XRP, Bitcoin, Solana'
        search_controls=(f'<div id="asset-directory-search" hidden><label for="asset-directory-query">{search_label}</label>'
                         f'<div class="directory-search-row"><input type="search" id="asset-directory-query" autocomplete="off" spellcheck="false" maxlength="80" placeholder="{search_placeholder}" aria-controls="asset-directory-list">'
                         f'<button type="button" id="asset-directory-clear" hidden>{"解除" if language=="ja" else "Clear"}</button></div>'
                         '<p id="asset-directory-count" role="status" aria-live="polite"></p></div>')
        write_page(output, origin, public, language, routes(), directory_title, description, home_label,
                   compare + f'<section id="all-assets"><h2>{directory_heading}</h2>' + search_controls +
                   reference_directory_summary(market, symbols, language) + f'<ul class="market-directory" id="asset-directory-list">{"".join(index)}</ul><script type="module" src="/asset-directory-search.mjs"></script></section>',
                   search=f'{directory_title} | Crypto Intelligence' if compare else None)

    slugs = [symbol.lower() for symbol in records]
    return [*routes().values(), *(route for slug in slugs for route in routes(slug + '/').values())], slugs, modified


def write_page(output, origin, public, language, paths, title, description, home_label, body, *,
               search=None, image=None, actions='', social_description=None, guide_breadcrumb=True,
               breadcrumb_title=None, intro='', updated=None, page_type='WebPage', extra_schema=()):
    path = paths[language]
    alternate = 'en' if language == 'ja' else 'ja'
    base = '/' if language == 'ja' else '/en/'
    privacy = 'プライバシーポリシー' if language == 'ja' else 'Privacy policy'
    terms = '利用規約・免責' if language == 'ja' else 'Terms and disclaimer'
    noindex = '' if public else '<meta name="robots" content="noindex,nofollow">'
    search_title = search or ((f'{title}の価格・ニュース・通貨解説 | Crypto Intelligence' if language == 'ja'
                    else f'{title}: Price, News and Asset Guide | Crypto Intelligence') if path != routes()[language] else (
                        '仮想通貨・暗号資産の銘柄一覧・解説 | Crypto Intelligence' if language == 'ja'
                        else 'Cryptocurrency Directory and Asset Guides | Crypto Intelligence'))
    preview = (f'<meta property="og:image" content="{origin}{image}">\n'
               f'<meta name="twitter:image" content="{origin}{image}">\n'
               f'<meta property="og:image:alt" content="{escape(title, quote=True)}">' if image else '')
    directory = routes()[language]
    crumbs = [('ホーム' if language == 'ja' else 'Home', base)]
    if guide_breadcrumb and path != directory:
        crumbs.append((LABELS[language][0], directory))
    crumbs.append((breadcrumb_title or title, path))
    crumb_links = ''.join(f'<li><a href="{link}">{escape(label)}</a></li>' for label, link in crumbs[:-1])
    crumb_label = 'パンくずリスト' if language == 'ja' else 'Breadcrumb'
    crumb_nav = (f'<nav class="ci-breadcrumb" aria-label="{crumb_label}"><ol>{crumb_links}'
                 f'<li aria-current="page">{escape(crumbs[-1][0])}</li></ol></nav>')
    crumb_id = origin + path + '#breadcrumb'
    page = {'@type':page_type, '@id':origin + path + '#webpage', 'name':search_title, 'description':description, 'url':origin + path,
            'inLanguage':language, 'isPartOf':{'@id':origin + '/#website'}, 'breadcrumb':{'@id':crumb_id}}
    if updated:
        page.update(dateModified=updated, publisher={'@type':'Organization', 'name':'Crypto Intelligence', 'url':origin + '/'})
    breadcrumb = {'@type':'BreadcrumbList', '@id':crumb_id, 'itemListElement':[
        {'@type':'ListItem', 'position':number, 'name':name, 'item':origin + item}
        for number,(name,item) in enumerate(crumbs, 1)]}
    schema = json.dumps({'@context':'https://schema.org','@graph':[page,breadcrumb,*extra_schema]},
                        ensure_ascii=True).replace('<', '\\u003c')
    social = escape(social_description or description, quote=True)
    share_script = '<script type="module" src="/asset-share.mjs"></script>' if actions else ''
    content = f'''<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{noindex}
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="description" content="{escape(description, quote=True)}">
<title>{escape(search_title)}</title>
<link rel="icon" type="image/x-icon" sizes="64x64" href="/favicon.ico">
<meta property="og:title" content="{escape(search_title, quote=True)}">
<meta property="og:description" content="{social}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Crypto Intelligence">
<meta property="og:url" content="{origin}{path}">
<meta property="og:locale" content="{'ja_JP' if language == 'ja' else 'en_US'}">
<meta name="twitter:card" content="{'summary_large_image' if image and image.startswith('/art/share/') else 'summary'}">
<meta name="twitter:title" content="{escape(search_title, quote=True)}">
<meta name="twitter:description" content="{social}">
{preview}
<script type="application/ld+json">{schema}</script>
<link rel="canonical" href="{origin}{path}">
<link rel="alternate" hreflang="ja" href="{origin}{paths['ja']}">
<link rel="alternate" hreflang="en" href="{origin}{paths['en']}">
<link rel="alternate" hreflang="x-default" href="{origin}{paths['ja']}">
<link rel="stylesheet" href="/site.css">
{share_script}
</head>
<body>
<header class="world-header"><a href="{base}">{home_label}</a>
<a lang="{alternate}" href="{paths[alternate]}">{'English' if alternate == 'en' else '日本語'}</a></header>
<main class="world-main world-article">{crumb_nav}<h1>{escape(title)}</h1>{intro}{actions}{body}</main>
<footer class="world-footer"><a href="{base}privacy/">{privacy}</a><a href="{base}terms/">{terms}</a></footer>
</body></html>
'''
    target = output / path.strip('/') / 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8')
