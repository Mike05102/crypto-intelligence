"""Publish quotable, time-stamped observations from the existing market model."""
import json
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.error import URLError
from urllib.parse import quote, urlencode, urlsplit

from ci.market import get
from ci.signals import DAY
from ci.sources import ALTERNATE_NEWS_INDEX, MARKET_TICKERS, PUBLIC_NEWS_INDEX

JST = timezone(timedelta(hours=9))
POST_TIMES = ('06:00', '12:00', '21:00')
POST_CHANNELS = ('x', 'reddit', 'note', 'substack')
POST_ASSETS = ('BTC', 'ETH', 'SOL', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'BNB', 'DOT')
SECTIONS = {'CI-S01': 'chart', 'CI-S02': 'fundamentals', 'CI-S03': 'fundamentals',
            'CI-S04': 'fundamentals', 'CI-S05': 'fundamentals', 'CI-S06': 'chart',
            'CI-S07': 'chart', 'CI-S08': 'news'}
MEASURES = {
    'CI-S01': (('volume_ratio','×'), ('close_change','%')),
    'CI-S02': (('current_balance','asset'), ('increase','%')),
    'CI-S03': (('active_addresses','×'), ('transactions','×')),
    'CI-S04': (('multiple','USD'), ('peer_median','USD')),
    'CI-S05': (('scheduled','asset'), ('ratio','%')),
    'CI-S06': (('close','USD'), ('trigger','USD')),
    'CI-S07': (('net_spread','%'), ('quantity','asset')),
    'CI-S08': (('observed_change','%'),),
}
DISCOVERY = (('BTC', 'turnover'), ('ETH', 'CI-S03'), ('XRP', 'quantum'), ('SOL', 'turnover'),
             ('ARB', 'CI-S05'), ('APE', 'CI-S04'), ('GRAM', 'CI-S02'))
TOPICS = {
    'turnover': ('出来高倍率', 'Spot turnover'),
    'quantum': ('量子耐性', 'Quantum readiness'),
    'CI-S02': ('大口残高', 'Large-holder balances'),
    'CI-S03': ('ネットワーク利用', 'Network activity'),
    'CI-S04': ('利用当たりの評価額', 'Valuation relative to activity'),
    'CI-S05': ('トークンの権利確定', 'Token unlocks'),
}


def instant(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc)
    return datetime.fromisoformat(value)


def href(url, label):
    parsed = urlsplit(url or '')
    if not (parsed.scheme == 'https' and parsed.hostname and not parsed.username) and not (
            url and url.startswith(('/', '#')) and not url.startswith('//')):
        return escape(label)
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def timestamp(value, language):
    if not value:
        return '—'
    if isinstance(value, str) and len(value) == 10:
        return f'<time datetime="{escape(value, quote=True)}">{escape(value)}</time>'
    moment = instant(value)
    zone = JST if language == 'ja' else timezone.utc
    return (f'<time datetime="{moment.isoformat()}">'
            f'{moment.astimezone(zone):%Y-%m-%d %H:%M} {"JST" if language == "ja" else "UTC"}</time>')


def public_index():
    latest = {}
    latest_time = datetime.min.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    for url in (PUBLIC_NEWS_INDEX, ALTERNATE_NEWS_INDEX):
        try:
            body, _ = get(url, 300)
            data = json.loads(body)
            checked = instant(data['checked_at'])
            if data['version'] == 1 and isinstance(data['sources'], dict) and latest_time < checked <= now:
                latest, latest_time = data, checked
                if now - checked < timedelta(minutes=15):
                    break
        except (KeyError, ValueError, TypeError, URLError, TimeoutError):
            continue
    return latest


def linked_news(market, index):
    items = {}
    for feed in market['news']['official_feeds']:
        for row in index.get('sources', {}).get(feed['id'], {}).get('items', []):
            if feed.get('asset'):
                symbols = {feed['asset']}
            else:
                symbols = set(row.get('symbols', []))
            for symbol in symbols:
                title = row.get('title_ja') or row['title']
                items.setdefault(symbol, {})[row['url']] = dict(row, title=[title,row['title']])
    for row in market['news']['items']:
        if row.get('date_kind') == 'observed' or not row.get('published_at'):
            continue
        for symbol in {row.get('symbol'), *row.get('symbols', [])} - {None, ''}:
            items.setdefault(symbol, {})[row['url']] = row
    return {symbol: sorted(rows.values(), key=lambda row: row['published_at'], reverse=True)[:5]
            for symbol, rows in items.items()}


def name_map(registry):
    result = {symbol:name for operator in registry['operators'] for symbol,name in operator['assets'].items()}
    result.update({symbol:row['name'] for symbol,row in registry.get('supplemental_assets', {}).items()})
    return result


def analysis_url(symbol, language, rule=None):
    page = '/' if language == 'ja' else '/en/'
    section = SECTIONS.get(rule, 'chart')
    return f'{page}#signals/{quote(symbol)}/{section}' + (f'/{rule}' if rule else '')


def signed(value):
    return f'{value:+.2%}'


def spot_symbols(notices):
    return {row['symbol'] for row in notices if row.get('retail_account_source_url')
            and row['state'] == 'spot_modes_listed'
            and set(row.get('modes', [])) & {'dealer', 'order_book', 'brokered_dealer'}}


def rank_gainers(table, eligible, now):
    ranked = [(symbol, row) for symbol, row in table.items() if symbol in eligible
              and row.get('source_url') == MARKET_TICKERS and row.get('change_24h', 0) > 0
              and now - timedelta(hours=1) < instant(row['time']) <= instant(row['retrieved_at']) <= now]
    return sorted(ranked, key=lambda item: (-item[1]['change_24h'], item[0]))[:3]


def share_urls(urls, content, anchor=''):
    return {channel: {language: address + '?' + urlencode(dict(utm_source=channel,
            utm_medium='social' if channel in ('x', 'reddit') else 'referral',
            utm_campaign='market_brief', utm_content=content)) + anchor
            for language, address in urls.items()} for channel in POST_CHANNELS}


def hourly_post_material(table, now, origin):
    """Independent hourly material using the same verified ticker ingestion as the market list."""
    items = []
    for symbol in POST_ASSETS:
        row = table.get(symbol, {})
        if 'change_24h' not in row or row.get('source_url') != MARKET_TICKERS:
            continue
        observed = instant(row['time'])
        expires = observed + timedelta(hours=1)
        if not observed <= instant(row['retrieved_at']) <= now < expires:
            continue
        urls = {'ja':origin + f'/assets/{symbol.lower()}/', 'en':origin + f'/en/assets/{symbol.lower()}/'}
        change = signed(row['change_24h'])
        items.append(dict(symbol=symbol, change_24h=row['change_24h'], observed_at=observed.isoformat(),
            retrieved_at=row['retrieved_at'], expires_at=expires.isoformat(), source=MARKET_TICKERS,
            summary={'ja':f'{symbol}のUSD建て24時間変動率は{change}。{observed.astimezone(JST):%m/%d %H:%M} JST観測。出典 Alternative.me',
                     'en':f'{symbol} moved {change} in USD over 24 hours. Observed {observed.astimezone(timezone.utc):%b %d %H:%M} UTC. Source Alternative.me'},
            share_urls=share_urls(urls, symbol.lower()),
            chart={language:origin + analysis_url(symbol, language) for language in urls}))
    return dict(time_slots_jst=POST_TIMES, generated_at=now.isoformat(), items=items,
                fallback=dict(data_url=origin + '/market-brief.json', field='spike_study',
                              study=origin + '/spike-research.json'))


def quantum_row(market, symbol):
    return next((row for theme in market['news'].get('topics', []) if theme['id'] == 'post-quantum'
                 for row in theme['rows'] if row['symbol'] == symbol), None)


def discovery_topic(market, symbol, topic):
    if topic == 'turnover':
        return market.get('rolling_turnover', {}).get(symbol, {}).get('volume_median_usd_30d', 0) > 0
    if topic == 'quantum':
        return bool(quantum_row(market, symbol))
    return symbol in market['signals']['coverage'].get(topic, {})


def price_move_context(market, symbol, language):
    """Use matching units and timestamps for BTC comparisons."""
    ja = language == 'ja'
    feed = market.get('latest_tickers', {})
    ticker, benchmark = feed.get(symbol, {}), feed.get('BTC', {})
    notes = []
    dates = []
    if ticker.get('source_url') == MARKET_TICKERS and ticker.get('change_24h') is not None:
        observed = instant(ticker['time'])
        dates.append(observed)
        label = '24時間の騰落率（USD）' if ja else '24-hour change (USD)'
        comparison = ''
        if (symbol != 'BTC' and benchmark.get('source_url') == MARKET_TICKERS
                and benchmark.get('change_24h') is not None and observed == instant(benchmark['time'])):
            change = benchmark['change_24h']
            gap = (ticker['change_24h'] - change) * 100
            comparison = (f' · BTC {signed(change)} · 差 {gap:+.2f}ポイント' if ja else
                          f' · BTC {signed(change)} · gap {gap:+.2f} percentage points')
        notes.append(f'<p>{label} <strong>{signed(ticker["change_24h"])}</strong>{comparison} · '
                     f'{timestamp(observed.isoformat(), language)} · {href(MARKET_TICKERS, "Alternative.me")}</p>')
    history = market.get('history', {})
    current, reference = history.get(symbol) or {}, history.get('BTC') or {}
    dates_and_closes = {row['end']: row['close'] for row in current.get('rows', []) if row['close'] > 0}
    btc_closes = {row['end']: row['close'] for row in reference.get('rows', []) if row['close'] > 0}
    if dates_and_closes and current.get('currency') == 'USD':
        end = max(dates_and_closes)
        beginning = end - 7 * DAY
        previous = dates_and_closes.get(beginning)
        if previous:
            dates.append(instant(end))
            change = dates_and_closes[end] / previous - 1
            label = '日足終値の7日騰落率（USD）' if ja else 'Seven-day close-to-close return (USD)'
            comparison = ''
            if (symbol != 'BTC' and reference.get('currency') == 'USD'
                    and end in btc_closes and beginning in btc_closes):
                btc_change = btc_closes[end] / btc_closes[beginning] - 1
                comparison = f' · BTC {signed(btc_change)} · {href(reference["source_url"], "BTCの出典" if ja else "BTC source")}'
            start_day, end_day = (instant(point - DAY).date().isoformat() for point in (beginning, end))
            notes.append(f'<p>{label} <strong>{signed(change)}</strong>{comparison} · {start_day} – {end_day} UTC · '
                         f'{href(current["source_url"], "日足の出典" if ja else "Daily source")}</p>')
    if not notes:
        return '', []
    label = '価格変動とビットコイン比較' if ja and symbol != 'BTC' else (
        '価格変動' if ja else 'Price moves vs Bitcoin' if symbol != 'BTC' else 'Price moves')
    explanation = ('出来高や公式発表は値動きの背景を調べる手がかりです。時刻の一致だけでは因果関係は特定できません。'
                   if ja else 'Turnover and official releases provide context. Timing alone cannot establish what caused a price move.')
    return f'<h2 id="price-moves">{label}</h2>{"".join(notes)}<p class="market-meta">{explanation}</p>', dates


def candidate_snapshot(market, symbol, language, news):
    ja = language == 'ja'
    i = 0 if ja else 1
    prices = market['indicative_jpy'].get(symbol) or {}
    ticker = market['latest_tickers'].get(symbol, {})
    usd = market['indicative_usd'].get(symbol, {})
    options = []
    if prices.get('amount_jpy') and usd.get('time'):
        options.append((usd['time'], prices['amount_jpy'], usd['source_url']))
    if ticker.get('value'):
        options.append((ticker['time'], ticker['value'], ticker['source_url']))
    daily = market['reference_jpy'].get(symbol)
    if daily and daily['rows']:
        last = daily['rows'][-1]
        options.append((instant(last['end']).isoformat(), last['close'], daily['source_urls'][0]))
    changed = []
    section = ''
    headings = ('市場観測', 'Market observations')
    if options:
        date, price, source = max(options, key=lambda item: instant(item[0]))
        changed.append(instant(date))
        price_label = ('参考円価格 ' if ja else 'Indicative JPY price ') + f'¥{price:,.7g}'
        point = '<data value="' + str(price) + '">' + escape(price_label) + '</data>'
        section += f'<h2>{headings[i]}</h2><p>{point} · {timestamp(date, language)} · {href(source, "価格出典" if ja else "Price source")}</p>'
        section += ('<p class="market-meta">保存時点の参考値。現在値・約定価格ではありません。</p>' if ja else
                    '<p class="market-meta">Saved indicative observation, not a current or executable quote.</p>')
    moves, move_dates = price_move_context(market, symbol, language)
    section += moves
    changed.extend(move_dates)
    if volume := market['rolling_turnover'].get(symbol):
        changed.append(instant(volume['time']))
        label = ('参考24時間出来高 ' if ja else 'Reference 24-hour turnover ') + f'${volume["volume_usd_24h"]:,.0f}'
        if baseline := volume.get('volume_median_usd_30d'):
            label += (' · 提供元30日中央値比 ' if ja else ' · Ratio to provider 30-day median ') + f'{volume["volume_usd_24h"]/baseline:.2f}×'
        section += (f'<details id="turnover" class="source-details"><summary>{escape(label)}</summary><p>{timestamp(volume["time"], language)} · '
                    f'{href(volume["source_url"], "CoinSpectrum · CC BY 4.0")} · '
                    f'{href(analysis_url(symbol, language, "CI-S01"), "出来高グラフ" if ja else "Turnover charts")}</p></details>')
    if ticker.get('reported_circulating'):
        changed.append(instant(ticker['time']))
        label = ('提供元の参考流通量 ' if ja else 'Provider-reported circulating supply ') + f'{ticker["reported_circulating"]:,.7g} {symbol}'
        section += f'<p>{escape(label)} · {timestamp(ticker["time"], language)} · {href(MARKET_TICKERS, "Alternative.me")}</p>'
    rows = []
    for rule, by_asset in market['signals']['coverage'].items():
        row = by_asset.get(symbol)
        if not row:
            continue
        label = market['signals']['rules'][rule][i]
        changed.append(instant(row['latest']))
        values = [signed(row['values'][key]) if unit == '%' else
                  (f'{row["values"][key]:,.4g}' if abs(row['values'][key]) < .001 else f'{row["values"][key]:,.5g}') +
                  (' ' + (symbol if unit == 'asset' else unit))
                  for key,unit in MEASURES[rule] if row['values'].get(key) is not None]
        if rule == 'CI-S08' and row['values'].get('listing_day'):
            values.insert(0,row['values']['listing_day'])
        if rule == 'CI-S05':
            values.extend(row['values'].get('release_days', []))
        result = ('検出' if row['matched'] else '未検出') if ja else ('Detected' if row['matched'] else 'No detection')
        performance = [' · '.join((str(item['hours']) + 'h', 'n=' + str(item['count']), signed(item['mean'])))
                       for item in row.get('settled', []) if item['hours'] in (24,72,168,720)]
        citation = row['values'].get('notice_url') or next(iter(row['sources']), '')
        rows.append(f'<li><details id="{rule}" class="source-details"><summary>{escape(label)} · {result}</summary><p>' +
                    href(analysis_url(symbol, language, rule), '分析グラフ' if ja else 'Analysis chart') + ' · ' +
                    escape(' / '.join(values)) + '<br>' + timestamp(row['latest'], language) + ' · ' +
                    href(citation, '出典' if ja else 'Source') +
                    '<br>' + escape(market['signals']['rules'][rule][2 + i]) +
                    ('<br>' + ('過去の平均騰落率 ' if ja else 'Historical mean return ') +
                     escape(' / '.join(performance)) if performance else '') + '</p></details></li>')
    if rows:
        section += ('<h2>銘柄別シグナル</h2>' if ja else '<h2>Asset signals</h2>') + '<ul>' + ''.join(rows) + '</ul>'
    if quantum := quantum_row(market, symbol):
        theme = next(item for item in market['news']['topics'] if item['id'] == 'post-quantum')
        quantum_sources = href(quantum['url'], '公式資料' if ja else 'Official source')
        if quantum.get('roadmap_url'):
            quantum_sources += ' · ' + href(quantum['roadmap_url'], '現行ロードマップ' if ja else 'Current roadmap')
        base = '/' if ja else '/en/'
        section += (f'<h2 id="quantum">{escape(theme["title"][i])}</h2><p>{escape(quantum.get("short_stage", quantum["stage"])[i])} · '
                    f'{escape(quantum.get("short_target", quantum["target"])[i])}</p>'
                    f'<p>{href(base + "quantum-readiness/", "チェーン別比較" if ja else "Compare networks")} · '
                    f'{href(analysis_url(symbol, language).replace("/chart", "/fundamentals"), "銘柄別ファンダメンタルズ" if ja else "Asset fundamentals")}</p>'
                    f'<details class="source-details"><summary>{"確認日・出典" if ja else "Date checked and sources"}</summary>'
                    f'<p>{escape(quantum["stage"][i])} {escape(quantum["target"][i])}</p><p>'
                    f'{timestamp(quantum.get("reviewed_on", theme["reviewed_on"]), language)} · {quantum_sources} · '
                    f'{href(base + "quantum-readiness/#quantum-evidence", "比較の根拠" if ja else "Comparison evidence")}</p></details>')
    if news:
        rows = []
        for row in news[:3]:
            changed.append(instant(row['published_at']).replace(tzinfo=timezone.utc)
                           if len(row['published_at']) == 10 else instant(row['published_at']))
            note = row.get('change')
            published = (row['published_at'] if len(row['published_at']) == 10 else
                         timestamp(row['published_at'], language))
            rows.append('<li>' + href(row['url'],row['title'][i]) + ' · ' + published +
                        ('<br>' + escape(note[i]) if note else '') + '</li>')
        section += ('<h2>公式発表とニュース</h2>' if ja else '<h2>Official releases and news</h2>') + '<ul>' + ''.join(rows) + '</ul>'
    return section, max(changed).date().isoformat() if changed else None


def export(output, market, origin, index):
    now = instant(market['built_at'])
    names = name_map(market['registry'])
    ranked = rank_gainers(market['latest_tickers'], spot_symbols(market['registry']['venue_notices']), now)

    def entry(symbol, title, values, at, source, rule=None):
        observed = instant(at)
        amount = (' · ' + signed(values['change_24h']) if 'change_24h' in values else
                  f' · {values["ratio"]:.2f}×' if 'ratio' in values and rule == 'CI-S01' else '')
        urls = {'ja':origin + f'/assets/{symbol.lower()}/', 'en':origin + f'/en/assets/{symbol.lower()}/'}
        anchor = '#turnover' if 'baseline_days' in values else '#' + rule if rule else ''
        attribution = market['sources'].get(source, {})
        return dict(symbol=symbol, name_ja=names.get(symbol,symbol), title={'ja':title[0],'en':title[1]},
                    summary={'ja':f'{symbol}の{title[0]}{amount}。{observed.astimezone(JST):%m/%d %H:%M} JST観測。',
                             'en':f'{symbol} {title[1]}{amount}. Observed {observed:%b %d %H:%M} UTC.'},
                    values=values, observed_at=observed.isoformat(), source=source,
                    url=urls['ja'], url_en=urls['en'], share_urls=share_urls(urls, symbol.lower(), anchor),
                    attribution={key:attribution[key] for key in ('publisher','license','terms','attribution') if key in attribution},
                    chart=origin + analysis_url(symbol, 'ja', rule), chart_en=origin + analysis_url(symbol, 'en', rule),
                    portrait=origin + '/#profiles/' + quote(symbol))

    moves = [entry(symbol, ('USD建て24時間変化', '24-hour move in USD'),
                   {'change_24h':row['change_24h'],'retrieved_at':row['retrieved_at']}, row['time'], MARKET_TICKERS)
             for symbol,row in ranked[:3]]
    records = {}
    for rule in ('CI-S01','CI-S02','CI-S03','CI-S04','CI-S05','CI-S06','CI-S08'):
        source = market['signals']['coverage'][rule]
        candidates = sorted((row['latest'], symbol, row) for symbol,row in source.items()
                            if row['matched'] and instant(row['latest']) >= now - timedelta(seconds=3 * DAY))
        records[rule] = [entry(symbol, market['signals']['rules'][rule][:2], row['values'],
                               when, row['sources'][0], rule) for when,symbol,row in candidates[-3:][::-1]]
    turnover = [(row['volume_usd_24h']/row['volume_median_usd_30d'],symbol,row)
                for symbol,row in market['rolling_turnover'].items()
                if row.get('volume_median_usd_30d') and instant(row['time']) >= now - timedelta(hours=1)]
    latest_turnover = max((instant(row['time']) for _,_,row in turnover), default=None)
    turnover = sorted((item for item in turnover if instant(item[2]['time']) == latest_turnover),
                      key=lambda item:(-item[0], item[1]))
    records['rolling_turnover'] = [entry(symbol, ('出来高の公表30日中央値比', 'Turnover vs provider 30-day median'),
                                         {'ratio':ratio, 'volume_usd_24h':row['volume_usd_24h'],
                                          'baseline_usd':row['volume_median_usd_30d'], 'baseline_days':30},
                                         row['time'],row['source_url'],'CI-S01') for ratio,symbol,row in turnover[:3]]
    for item in records['rolling_turnover']:
        item.update(evaluation='reference', expires_at=(instant(item['observed_at']) + timedelta(hours=1)).isoformat())
    rankings = {'reference_turnover': records['rolling_turnover'], 'reference_turnover_assets':len(turnover)}
    if latest := (market.get('payment_peers') or {}).get('latest_aligned'):
        rankings['payment_reference'] = dict(observed_at=latest['end'], comparable_assets=latest['paired'],
            scope='payment_pow_reference', source=market['payment_peers']['source_url'],
            status='historical' if instant(latest['end']) < now - timedelta(days=7) else 'recent',
            items=sorted((row | {'value_per_address':row['cap_usd']/row['addresses']} for row in latest['rows']
                          if row['cap_usd'] and row['addresses']), key=lambda row:row['value_per_address']))
    for rule, field, asc in (('CI-S01','volume_ratio',False),('CI-S02','increase',False),('CI-S04','multiple',True)):
        comparable = {}
        for symbol, row in market['signals']['coverage'][rule].items():
            if instant(row['latest']) < now - timedelta(days=7):
                continue
            values = row['values']
            if rule == 'CI-S01' and values.get('window_scope') != 'reference_turnover':
                continue  # Other volume windows refer to a different market.
            key = values.get('scope') or rule, row['latest']
            comparable.setdefault(key, []).append((symbol, row))
        groups = []
        for (scope, when), rows in sorted(comparable.items(), key=lambda item: item[0][1], reverse=True):
            def rank_value(item):
                values = item[1]['values']
                ratio = values[field] / values['peer_median'] if rule == 'CI-S04' else values[field]
                return (ratio if asc else -ratio), item[0]
            items = []
            for symbol, row in sorted(rows, key=rank_value)[:5]:
                values = row['values']
                item = entry(symbol, market['signals']['rules'][rule][:2], values, when, row['sources'][0], rule)
                item.update(evaluation='formal', detected=row['matched'], condition=dict(zip(('ja','en'), market['signals']['rules'][rule][2:])),
                            expires_at=(instant(when) + timedelta(days=7)).isoformat())
                if rule == 'CI-S04':
                    amount = values['multiple'] / values['peer_median']
                    detail = (f'同種中央値の {amount:.2f} 倍', f'{amount:.2f}× the peer median')
                elif rule == 'CI-S02':
                    detail = (f'固定群の7日残高変化 {signed(values[field])}', f'Fixed-cohort 7-day balance change {signed(values[field])}')
                else:
                    detail = (f'直前20観測の中央値の {values[field]:.2f} 倍', f'{values[field]:.2f}× the median of the preceding 20 observations')
                for language, label in zip(('ja','en'), detail):
                    item['summary'][language] += ' ' + label
                items.append(item)
            groups.append(dict(scope=scope, observed_at=instant(when).isoformat(), comparable_assets=len(rows), items=items))
        rankings[rule] = groups
    research = market['signals']['spike_research']
    recovery = next(pattern for pattern in research['patterns'] if tuple(pattern['rules']) == ('CI-S06',))
    example = next(row for row in recovery['horizons'] if row['hours'] == 168)
    usage = next(pattern for pattern in research['patterns'] if tuple(pattern['rules']) == ('CI-S03',))
    usage_example = next(row for row in usage['horizons'] if row['hours'] == 168)
    def sample(period, group):
        row = usage_example[period][group]
        return f'{row["spikes"]}/{row["count"]}'
    early, late = [[sample(period, group) for group in ('matched','comparison')] for period in ('early','late')]
    editorial = dict(ja=f'利用急増後7日で終値が10%以上上昇した件数は、分割前に該当群{early[0]}、比較群{early[1]}、分割後に該当群{late[0]}、比較群{late[1]}。',
                     en=f'At least 10% gains over seven days after a usage surge: before the split, {early[0]} matched vs {early[1]} comparison; after the split, {late[0]} vs {late[1]}.')
    down = [[f'{group["tails"][20]["down"]["hits"]}/{group["count"]}'
             for group in (usage_example[period]['matched'],usage_example[period]['comparison'])]
            for period in ('early','late')]
    risk_editorial = dict(ja=f'利用急増後7日で終値が20%以上下落した件数は、分割前に該当群{down[0][0]}、比較群{down[0][1]}、分割後に該当群{down[1][0]}、比較群{down[1][1]}。',
                          en=f'At least 20% losses over seven days after a usage surge: before the split, {down[0][0]} matched vs {down[0][1]} comparison; after the split, {down[1][0]} vs {down[1][1]}.')
    contrasts = [usage_example[period]['contrasts'][20]['down'] for period in ('early','late')]
    if all(contrast and contrast['difference_adjusted_interval'][0] <= 0 <= contrast['difference_adjusted_interval'][1]
           for contrast in contrasts):
        risk_editorial['ja'] += ' 多重比較補正後の割合差の区間は両期間ともゼロを含みます。'
        risk_editorial['en'] += ' Both multiplicity-adjusted intervals for the rate difference include zero.'
    doc = dict(version=1, built_at=market['built_at'], time_slots_jst=POST_TIMES,
               latest_hourly_index=PUBLIC_NEWS_INDEX, hourly_post_material=dict(url=PUBLIC_NEWS_INDEX, field='post_material'),
               hourly_top3=PUBLIC_NEWS_INDEX.removesuffix('official-news.json') + 'market-posts.json',
               alternate_hourly_top3=ALTERNATE_NEWS_INDEX.removesuffix('official-news.json') + 'market-posts.json',
               movers=moves, signals=records, quantum=index.get('quantum'),
               rankings=rankings, exploratory_recovery=market['signals']['joint_recovery'],
               spike_study=dict(url=origin + '/spike-research.json', ja=origin + '/#spike-study', en=origin + '/en/#spike-study',
                   threshold=research['spike_return'], split=research['split'], cutoff=research['cutoff'],
                   replication=research['replication'], rule='CI-S06', example=example,
                   usage_example=usage_example, reference_benchmark=research['reference_benchmark'],
                   editorial=editorial, risk_editorial=risk_editorial, use_when_market_expired=True))
    doc['movers_expires_at'] = ((min(instant(row['observed_at']) for row in moves) + timedelta(hours=1)).isoformat()
                               if moves else None)
    doc['movers_kind'] = 'gainers' if moves else 'unavailable'
    doc['large_transfers'] = market.get('large_transfers')
    doc['quantum_readiness'] = next((row for row in market['news']['topics'] if row['id'] == 'post-quantum'), None)
    (output / 'market-brief.json').write_text(json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n', encoding='utf-8')
    return doc
