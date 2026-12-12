"""Reconcile confirmed dates with licensed daily closes without guessing an opening time."""
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ci.sources import (BINANCE_JP_LISTING, BINANCE_JP_TAO, BITFLYER_SEPT_LISTING, COINCHECK_LISTINGS, GMO_MNT_NOTICE, GMO_NEWS, SBI_APT_HBAR_ZPG_SPOT, SBI_CC_BERA_SPOT, SBI_DMM_SPOT, SBI_NEAR_SPOT, SBI_TON_SUI_SPOT, SBLOX_LISTING, TON_NATIVE_IDENTITY, ZAIF_NEWS,
                        SNPT_LISTED_AT, SNPT_LISTING_REVIEWED_AT, ZAIF_SNPT_LISTING)

DAY = 86400
JST = timezone(timedelta(hours=9))
ARCHIVE = Path('data/official-listings.json')
FEEDS = {'GMO': ('GMO Coin', 'coin.z.com', GMO_NEWS), 'ZAIF': ('Zaif', 'corp.zaif.jp', ZAIF_NEWS)}
COMPLETED = re.compile(r'(?P<year>20\d\d)年(?P<month>\d{1,2})月(?P<day>\d{1,2})日.{0,80}'
                       r'現物(?:取引所|取引|販売所)?(?:での|の)?(?:取扱い?|上場)(?:を)?開始(?:しました|いたしました)')
TICKER = re.compile(r'[（(]([A-Z][A-Z0-9]{1,11})[）)]')


# Retrieval of the reviewed notices was verified before these timestamps.
RECENTLY_REVIEWED_AT = '2026-12-03T00:00:00+00:00'
COINCHECK_REVIEWED_AT = '2026-12-02T22:47:07+00:00'
BINANCE_OPENINGS = (
    (('GIGGLE','MEME','TRB'), '2026-06-26', BINANCE_JP_LISTING, '2026-06-23T08:00:00+00:00', '2026-12-11T22:37:49+00:00'),
    (('TAO',), '2026-01-09', BINANCE_JP_TAO, '2026-01-06T08:00:00+00:00', '2026-12-11T22:38:39+00:00'),
)
SBI_OPENINGS = (
    (('ALGO','APE','AXS','BAT','CHZ','ENJ','ETC','FCR','MKR','MONA','NIDT','OMG','SAND','TRX'),
     '2025-02-26', '2025-02-26', SBI_DMM_SPOT, None),
    (('TON','SUI'), '2026-03-11', '2026-03-11', SBI_TON_SUI_SPOT, 'dealer'),
    (('CC','BERA'), '2026-03-25', '2026-03-25', SBI_CC_BERA_SPOT, 'dealer'),
    (('APT','HBAR','ZPG'), '2024-05-15', '2024-05-13', SBI_APT_HBAR_ZPG_SPOT, 'dealer'),
    (('NEAR',), '2024-10-02', '2024-10-02', SBI_NEAR_SPOT, 'dealer'),
)
SBI_REVIEWED_AT = '2026-12-12T00:26:02+00:00'
SBI_EARLIER_OPENINGS_REVIEWED_AT = '2026-12-12T01:30:55+00:00'


def listing_news(symbols):
    for affected, day, url, published, retrieved in BINANCE_OPENINGS:
        assets = sorted(symbols.intersection(affected))
        if not assets:
            continue
        label = '・'.join(assets)
        yield dict(symbol=assets[0], symbols=assets, url=url, event_date=day, state='published',
                   category='listing', published_at=published, retrieved_at=retrieved,
                   title=[f'Binance Japanが{label}の円建て現物取扱を公表',
                          f'Binance Japan announces JPY spot access for {", ".join(assets)}'],
                   change=[f'公式告知で現物と円建てペアの開始日を{day}と確認。',
                           f'The official notice gives {day} as the opening date for spot trading and JPY pairs.'],
                   why=['国内取扱開始日の前後で、許諾済みの日足を比較する基準になります。',
                        'The opening date anchors a comparison using licensed daily closes.'],
                   next=['最新の取扱条件と、前後の価格系列に欠測がないかを確認する。',
                         'Check current venue terms and price observations on either side of the opening.'])
    for affected, day, published, url, mode in SBI_OPENINGS:
        assets = sorted(symbols.intersection(affected))
        if not assets:
            continue
        ja, en = '・'.join(assets), ', '.join(assets)
        change = (['DMM Bitcoinからの資産移管に伴い、SBI VCトレードでこれらの銘柄の現物取扱いが始まった。',
                   'SBI VC Trade introduced spot access to these assets as part of the DMM Bitcoin asset transfer.'] if mode is None else
                  ['SBI VCトレードの販売所で現物の取扱いが始まった。', 'SBI VC Trade opened access on its spot dealer service.'])
        retrieved = SBI_EARLIER_OPENINGS_REVIEWED_AT if day < '2025-01-01' else SBI_REVIEWED_AT
        yield dict(symbol=assets[0], symbols=assets, url=url, event_date=day, state='published',
                   category='listing', published_at=published, retrieved_at=retrieved,
                   title=[f'SBI VCトレードが{ja}の現物取扱いを開始', f'SBI VC Trade opens spot access for {en}'],
                   change=change, why=['国内の購入先が増えた時点として、許諾済み日足で市場の変化を追える。',
                                       'The opening adds a domestic buying venue and a date for comparing licensed price observations.'],
                   next=['現在の取扱方式と、分析欄にある前後の日足の有無を確認する。',
                         'Check current trading modes and whether the analysis has daily prices around the opening.'])


def announcement(title, item, feed):
    match = COMPLETED.search(title)
    symbols = sorted(set(TICKER.findall(title)))
    if not match or not symbols or re.search(r'予定|延期|訂正|先物|廃止|再開|取扱終了|デリバティブ', title):
        return None
    try:
        day = date(*(int(match[field]) for field in ('year', 'month', 'day')))
        published = datetime.fromisoformat(item['published_at']).astimezone(JST).date()
    except ValueError:
        return None
    if day > published:
        return None
    return dict(feed=feed, day=day.isoformat(), symbols=symbols, **{field: item[field]
                for field in ('url', 'published_at', 'retrieved_at')})


def read(path=ARCHIVE):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


def save(path, incoming):
    found = {item['url']: item for item in read(path)}
    for item in incoming:
        found.setdefault(item['url'], item)
    rows = sorted(found.values(), key=lambda row: (row['published_at'], row['url']))
    payload = json.dumps(rows, separators=(',', ':'), allow_nan=False) + '\n'
    if len(payload.encode()) > 1024 * 1024:
        raise ValueError('Listing archive exceeds its storage budget')
    temp = path.with_suffix('.tmp')
    temp.write_text(payload, encoding='utf-8')
    temp.replace(path)
    return rows


def collect(symbols, histories, official=()):
    records = []
    if 'SNPT' in symbols:
        records.append(dict(
            symbol='SNPT', market_kind='spot', first_spot_at=SNPT_LISTED_AT,
            published_at=SNPT_LISTED_AT, observed_at=SNPT_LISTED_AT, operator='Zaif',
            retrieved_at=SNPT_LISTING_REVIEWED_AT, source_urls=[ZAIF_SNPT_LISTING]))
    notices = [
        *((symbol, day, source, 'Coincheck', None, None,
           RECENTLY_REVIEWED_AT if symbol in ('SOL', 'NAC') else COINCHECK_REVIEWED_AT)
          for symbol, (day, source) in COINCHECK_LISTINGS.items()),
        ('MNT', '2026-10-31', GMO_MNT_NOTICE, 'GMO Coin', '2026-11-18', None, RECENTLY_REVIEWED_AT),
        *((symbol, '2026-08-24', SBLOX_LISTING, 'S.BLOX', '2026-09-10', 'dealer',
           '2026-12-03T09:38:00+00:00') for symbol in ('NIGHT', 'ADA')),
        *((symbol, '2026-09-29', BITFLYER_SEPT_LISTING, 'bitFlyer', None, 'dealer',
           '2026-12-03T03:30:00+00:00') for symbol in ('TRX', 'GRAM', 'ATOM', 'XDC')),
        *((symbol, day, source, 'Binance Japan', published, 'order_book', retrieved)
          for affected, day, source, published, retrieved in BINANCE_OPENINGS for symbol in affected),
        *((symbol, day, source, 'SBI VC Trade', published, mode,
           SBI_EARLIER_OPENINGS_REVIEWED_AT if day < '2025-01-01' else SBI_REVIEWED_AT)
          for affected, day, published, source, mode in SBI_OPENINGS for symbol in affected),
    ]
    reviewed = {(symbol, day, operator) for symbol, day, _, operator, *_ in notices}
    for item in official:
        operator, host, feed_url = FEEDS[item['feed']]
        url = urlsplit(item['url'])
        if url.scheme != 'https' or url.netloc != host:
            continue
        for symbol in item['symbols']:
            key = symbol, item['day'], operator
            if key in reviewed:
                continue
            reviewed.add(key)
            notices.append((symbol, item['day'], (feed_url, item['url']), operator,
                            item['published_at'], None, item['retrieved_at']))
    for symbol, day, source, operator, publication_day, mode, reviewed_at in notices:
        if symbol not in symbols:
            continue
        start = int(datetime.combine(date.fromisoformat(day), time.min, JST).timestamp())
        end = start + DAY
        # Nearest daily closes outside the stated Japanese calendar day.
        before = start // DAY * DAY
        after = (end + DAY - 1) // DAY * DAY
        available = after
        actual_notice = source[1] if isinstance(source, tuple) else None
        if publication_day and 'T' in publication_day:
            available = max(available, datetime.fromisoformat(publication_day).timestamp())
        elif publication_day:
            published_end = int(datetime.combine(date.fromisoformat(publication_day), time.min, JST).timestamp()) + DAY
            available = max(available, (published_end + DAY - 1) // DAY * DAY)
        anchor = datetime.fromtimestamp(available, timezone.utc).isoformat()
        row = dict(symbol=symbol, market_kind='spot', listing_day=day, day_start=start, day_end=end,
                   observed_at=anchor, retrieved_at=reviewed_at, operator=operator, mode=mode,
                   source_urls=[source[0] if actual_notice else source])
        if actual_notice:
            row.update(notice_url=actual_notice, published_at=publication_day)
        elif publication_day:
            row.update(notice_url=source, published_at=publication_day)
        price_symbol = symbol
        if source == BITFLYER_SEPT_LISTING and symbol == 'GRAM':
            price_symbol = 'TON'
            row.update(price_symbol=price_symbol, instrument='Native GRAM on TON')
        if source == SBLOX_LISTING and symbol == 'NIGHT':
            row['instrument'] = 'cNIGHT (Cardano)'
        elif (series := histories.get(price_symbol)) and series['currency'] == 'USD':
            early = series.get('outcome_rows', [])
            closes = {item['end']: item['close'] for item in (*early, *series['rows'])}
            if before in closes and after in closes:
                row['daily_prices'] = dict(before=before, after=after,
                                           before_close=closes[before], after_close=closes[after])
                if early and before < series['rows'][0]['end']:
                    row['daily_prices']['price_window'] = [dict(end=point['end'], close=point['close'])
                        for point in (*early, *series['rows']) if abs(point['end'] - start) <= 7 * DAY]
                row['source_urls'].append(series['source_url'])
                row['retrieved_at'] = max(row['retrieved_at'], series['retrieved_at'])
        if price_symbol != symbol:
            row['source_urls'].append(TON_NATIVE_IDENTITY)
        records.append(row)
    return records
