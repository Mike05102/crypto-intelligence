"""Commercially licensed historical candles with explicit currency and coverage."""
import csv
import json
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from urllib.error import URLError

from ci.sources import BTC_CHART_FALLBACK, MAKETO


def parse_maketo(body, now, *, window=None):
    from ci.market import numeric

    rows = []
    for item in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        start = int(datetime.combine(date.fromisoformat(item['date']), time(), timezone.utc).timestamp())
        close = numeric(item['close_usd'], price=True)
        low = numeric(item['low_usd'], price=True)
        high = numeric(item['high_usd'], price=True)
        if not low <= close <= high:
            raise ValueError('Close is outside the daily candle range')
        if start + 86400 <= now.timestamp():
            rows.append(dict(start=start, end=start + 86400, close=close, volume=None))
    if not rows or any(b['end'] <= a['end'] for a, b in zip(rows, rows[1:])):
        raise ValueError('Empty or unordered market series')
    recent = rows[-730:]
    if window is None:
        return recent
    start, end = window
    return [row for row in rows[:-730] if start <= row['end'] <= end] + recent


def collect_history(now, *, outcome_window=None):
    from ci.market import get

    try:
        body, retrieved = get(MAKETO, 21600)
        rows = parse_maketo(body, now, window=outcome_window)
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return {}
    return dict(BTC=dict(currency='USD', venue=None, source_url=MAKETO,
                         attribution='https://maketo.com/bitcoin/historical-returns', license='CC BY 4.0',
                         fetched_at=retrieved, retrieved_at=retrieved, rows=rows[-730:], outcome_rows=rows[:-730]))


def parse_btc_chart_fallback(body, now):
    """Read the provider's complete UTC tape, excluding explicitly filled days."""
    from ci.market import numeric
    document = json.loads(body)
    first = date.fromisoformat(document['first_date'])
    last = date.fromisoformat(document['last_date'])
    values = document['prices_usd']
    page = document['page']
    filled = document['forward_filled_indices']
    count = (last - first).days + 1
    if (document['window_first_date'] != document['first_date'] or
            document['window_last_date'] != document['last_date'] or
            type(count) is not int or count < 35 or count > 20000 or
            len(values) != count or document['count'] != count or
            page['has_more'] is not False or page['offset'] != 0 or
            page['total'] != count or page['returned'] != count or
            len(set(filled)) != len(filled) or
            document['forward_filled_days'] != len(filled) or
            document['observed_count'] != count - len(filled) or
            any(type(i) is not int or not 0 <= i < count for i in filled)):
        raise ValueError('Unexpected or incomplete BTC chart series')
    excluded = set(filled)
    rows = []
    for i, value in enumerate(values):
        if i in excluded or value is None:
            continue
        day = first + timedelta(days=i)
        start = int(datetime.combine(day, time(), timezone.utc).timestamp())
        if start + 86400 <= now.timestamp():
            rows.append(dict(start=start, end=start + 86400, close=numeric(value, price=True), volume=None))
    if not rows:
        raise ValueError('No observed closed BTC chart days')
    return rows[-730:]


def collect_btc_chart_fallback(now):
    from ci.market import get
    try:
        body, retrieved = get(BTC_CHART_FALLBACK, 21600)
        rows = parse_btc_chart_fallback(body, now)
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return {}
    return {'BTC': dict(currency='USD', venue=None, source_url=BTC_CHART_FALLBACK,
                        attribution='https://thebitcointm.com/', publisher='The Bitcoin Time Machine',
                        license='CC BY 4.0', retrieved_at=retrieved, display_only=True, rows=rows)}
