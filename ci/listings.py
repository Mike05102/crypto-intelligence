"""Reconcile confirmed dates with licensed daily closes without guessing an opening time."""
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ci.sources import (BITFLYER_SEPT_LISTING, COINCHECK_LISTINGS, GMO_MNT_NOTICE, GMO_NEWS, SBLOX_LISTING, TON_NATIVE_IDENTITY, ZAIF_NEWS,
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
        if actual_notice:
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
        price_symbol = symbol
        if source == BITFLYER_SEPT_LISTING and symbol == 'GRAM':
            price_symbol = 'TON'
            row.update(price_symbol=price_symbol, instrument='Native GRAM on TON')
        if source == SBLOX_LISTING and symbol == 'NIGHT':
            row['instrument'] = 'cNIGHT (Cardano)'
        elif (series := histories.get(price_symbol)) and series['currency'] == 'USD':
            closes = {item['end']: item['close'] for item in series['rows']}
            if before in closes and after in closes:
                row['daily_prices'] = dict(before=before, after=after,
                                           before_close=closes[before], after_close=closes[after])
                row['source_urls'].append(series['source_url'])
                row['retrieved_at'] = max(row['retrieved_at'], series['retrieved_at'])
        if price_symbol != symbol:
            row['source_urls'].append(TON_NATIVE_IDENTITY)
        records.append(row)
    return records
