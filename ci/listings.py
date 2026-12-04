"""Reconcile confirmed dates with licensed daily closes without guessing an opening time."""
from datetime import date, datetime, time, timedelta, timezone

from ci.sources import (BITFLYER_SEPT_LISTING, COINCHECK_LISTINGS, GMO_MNT_NOTICE, SBLOX_LISTING, TON_NATIVE_IDENTITY,
                        SNPT_LISTED_AT, SNPT_LISTING_REVIEWED_AT, ZAIF_SNPT_LISTING)

DAY = 86400
JST = timezone(timedelta(hours=9))


# Retrieval of the reviewed notices was verified before these timestamps.
RECENTLY_REVIEWED_AT = '2026-12-03T00:00:00+00:00'
COINCHECK_REVIEWED_AT = '2026-12-02T22:47:07+00:00'


def collect(symbols, histories):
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
    for symbol, day, source, operator, publication_day, mode, reviewed_at in notices:
        if symbol not in symbols:
            continue
        start = int(datetime.combine(date.fromisoformat(day), time.min, JST).timestamp())
        end = start + DAY
        # Nearest daily closes outside the stated Japanese calendar day.
        before = start // DAY * DAY
        after = (end + DAY - 1) // DAY * DAY
        available = after
        if publication_day:
            published_end = int(datetime.combine(date.fromisoformat(publication_day), time.min, JST).timestamp()) + DAY
            available = max(available, (published_end + DAY - 1) // DAY * DAY)
        anchor = datetime.fromtimestamp(available, timezone.utc).isoformat()
        row = dict(symbol=symbol, market_kind='spot', listing_day=day, day_start=start, day_end=end,
                   observed_at=anchor, retrieved_at=reviewed_at, operator=operator, mode=mode,
                   source_urls=[source])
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
