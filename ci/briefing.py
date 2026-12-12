"""Publish quotable, time-stamped observations from the existing market model."""
import json
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.error import URLError
from urllib.parse import quote, urlsplit

from ci.market import get
from ci.signals import DAY
from ci.sources import MARKET_TICKERS, PUBLIC_NEWS_INDEX

JST = timezone(timedelta(hours=9))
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
    try:
        body, _ = get(PUBLIC_NEWS_INDEX, 300)
        data = json.loads(body)
        if data['version'] == 1 and isinstance(data['sources'], dict):
            return data
    except (KeyError, ValueError, TypeError, URLError, TimeoutError):
        pass
    return {}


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
        section += f'<h2>{headings[i]}</h2><p>{point} · {timestamp(date, language)} · {href(source, "出典" if ja else "Source")}</p>'
    if volume := market['rolling_turnover'].get(symbol):
        changed.append(instant(volume['time']))
        label = ('参考24時間出来高 ' if ja else 'Reference 24-hour turnover ') + f'${volume["volume_usd_24h"]:,.0f}'
        if baseline := volume.get('volume_median_usd_30d'):
            label += (' · 提供元30日中央値比 ' if ja else ' · Ratio to provider 30-day median ') + f'{volume["volume_usd_24h"]/baseline:.2f}×'
        section += f'<p>{escape(label)} · {timestamp(volume["time"], language)} · {href(volume["source_url"], "CoinSpectrum")}</p>'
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
        rows.append('<li>' + href(analysis_url(symbol, language, rule), label) + ' · ' + result + ' · ' +
                    escape(' / '.join(values)) + '<br>' + timestamp(row['latest'], language) + ' · ' +
                    href(citation, '出典' if ja else 'Source') +
                    ('<br>' + ('過去の平均騰落率 ' if ja else 'Historical mean return ') +
                     escape(' / '.join(performance)) if performance else '') + '</li>')
    if rows:
        section += ('<h2>銘柄別シグナル</h2>' if ja else '<h2>Asset signals</h2>') + '<ul>' + ''.join(rows) + '</ul>'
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
    available = {row['symbol'] for row in market['registry']['venue_notices'] if row.get('retail_account_source_url')
                 and row['state'] == 'spot_modes_listed'
                 and set(row.get('modes', [])) & {'dealer', 'order_book', 'brokered_dealer'}}
    ranked = [(symbol, row) for symbol,row in market['latest_tickers'].items()
              if symbol in available and row.get('change_24h', 0) > 0 and
              now - timedelta(hours=1) <= instant(row['time']) <= instant(row['retrieved_at']) <= now]
    ranked.sort(key=lambda item: (-item[1]['change_24h'],item[0]))

    def entry(symbol, title, values, at, source, rule=None):
        observed = instant(at)
        amount = (' · ' + signed(values['change_24h']) if 'change_24h' in values else
                  f' · {values["ratio"]:.2f}×' if 'ratio' in values and rule == 'CI-S01' else '')
        return dict(symbol=symbol, name_ja=names.get(symbol,symbol), title={'ja':title[0],'en':title[1]},
                    summary={'ja':f'{symbol}の{title[0]}{amount}。{observed.astimezone(JST):%m/%d %H:%M} JST観測。',
                             'en':f'{symbol} {title[1]}{amount}. Observed {observed:%b %d %H:%M} UTC.'},
                    values=values, observed_at=observed.isoformat(), source=source,
                    url=origin + f'/assets/{symbol.lower()}/', url_en=origin + f'/en/assets/{symbol.lower()}/',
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
    turnover = sorted((row['volume_usd_24h']/row['volume_median_usd_30d'],symbol,row)
                      for symbol,row in market['rolling_turnover'].items()
                      if row.get('volume_median_usd_30d') and instant(row['time']) >= now - timedelta(hours=1))
    records['rolling_turnover'] = [entry(symbol, ('出来高の公表30日中央値比', 'Turnover vs provider 30-day median'),
                                         {'ratio': ratio,'volume_usd_24h':row['volume_usd_24h']},
                                         row['time'],row['source_url'],'CI-S01') for ratio,symbol,row in turnover[-3:][::-1]]
    doc = dict(version=1, built_at=market['built_at'], time_slots_jst=['08:00','12:00','20:00'],
               latest_hourly_index=PUBLIC_NEWS_INDEX, movers=moves, signals=records, quantum=index.get('quantum'),
               exploratory_recovery=market['signals']['joint_recovery'])
    doc['movers_expires_at'] = ((min(instant(row['observed_at']) for row in moves) + timedelta(hours=1)).isoformat()
                               if moves else None)
    doc['movers_kind'] = 'gainers' if moves else 'unavailable'
    (output / 'market-brief.json').write_text(json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n', encoding='utf-8')
