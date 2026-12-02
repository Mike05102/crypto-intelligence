"""Reconcile confirmed dates with licensed daily closes without guessing an opening time."""
from datetime import date, datetime, time, timedelta, timezone

from ci.sources import COINCHECK_LISTINGS, SNPT_LISTED_AT, SNPT_LISTING_REVIEWED_AT, ZAIF_SNPT_LISTING

DAY = 86400
JST = timezone(timedelta(hours=9))


# Retrieval of both Coincheck notices was verified before this timestamp.
COINCHECK_REVIEWED_AT = '2026-12-02T22:47:07+00:00'


def collect(symbols, histories):
    records = []
    if 'SNPT' in symbols:
        records.append(dict(
            symbol='SNPT', market_kind='spot', first_spot_at=SNPT_LISTED_AT,
            published_at=SNPT_LISTED_AT, observed_at=SNPT_LISTED_AT,
            retrieved_at=SNPT_LISTING_REVIEWED_AT, source_urls=[ZAIF_SNPT_LISTING]))
    for symbol in sorted(COINCHECK_LISTINGS.keys() & symbols):
        day, source = COINCHECK_LISTINGS[symbol]
        start = int(datetime.combine(date.fromisoformat(day), time.min, JST).timestamp())
        end = start + DAY
        # Nearest daily closes outside the stated Japanese calendar day.
        before = start // DAY * DAY
        after = (end + DAY - 1) // DAY * DAY
        anchor = datetime.fromtimestamp(after, timezone.utc).isoformat()
        row = dict(symbol=symbol, market_kind='spot', listing_day=day, day_start=start, day_end=end,
                   observed_at=anchor, retrieved_at=COINCHECK_REVIEWED_AT, source_urls=[source])
        if (series := histories.get(symbol)) and series['currency'] == 'USD':
            closes = {item['end']: item['close'] for item in series['rows']}
            if before in closes and after in closes:
                row['daily_prices'] = dict(before=before, after=after,
                                           before_close=closes[before], after_close=closes[after])
                row['source_urls'].append(series['source_url'])
                row['retrieved_at'] = max(row['retrieved_at'], series['retrieved_at'])
        records.append(row)
    return records
