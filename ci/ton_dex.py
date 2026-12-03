"""Derive TON/USDT daily activity from a fixed STON.fi v2 spot pool."""
import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.parse import urlencode
from xml.etree import ElementTree

from ci.http import download
from ci.sources import TON_DEX, TON_DEX_TERMS, TON_DEX_POOL

BUCKET = 'https://aws-public-blockchain.s3.us-east-2.amazonaws.com/'
PREFIX = 'v1.1/ton/dex_trades/'
PTON = '0:671963027F7F85659AB55B821671688601CDCF1EE674FC7FBBB1A776A18D34A3'
USDT = '0:B113A994B5024A16719F69139328EB759596C38A25F59028B146FECDC3621DFE'
ARCHIVE = Path('data/ton-dex-daily.json')
DAY = 86400
MAX_DAYS = 90
MAX_OBJECT = 12 * 1024 * 1024


def utc_start(day):
    return int(datetime.combine(day, datetime.min.time(), timezone.utc).timestamp())


def objects(first, last, *, prefix=PREFIX):
    object_key = re.compile(re.escape(prefix) + r'date=(\d{4}-\d\d-\d\d)/[A-Za-z0-9_-]+')
    url = BUCKET + '?' + urlencode({'list-type': 2, 'prefix': prefix,
                                    'start-after': f'{prefix}date={first}/', 'max-keys': 200})
    body, _ = download(url, ttl=600, timeout=12, max_attempts=2)
    dates = {}
    for row in ElementTree.fromstring(body).findall('{*}Contents'):
        key = row.findtext('{*}Key') or ''
        match = object_key.fullmatch(key)
        if not match:
            continue
        day = date.fromisoformat(match[1])
        if first <= day <= last:
            dates.setdefault(day, []).append((key, int(row.findtext('{*}Size')), row.findtext('{*}LastModified')))
    return dates


def aggregate(files, start):
    import duckdb

    with duckdb.connect(config={'threads': 1}) as db:
        count, volume, close, last = db.execute("""
            WITH swaps AS (
                SELECT DISTINCT tx_hash, event_time, token_sold_address, amount_sold_raw, amount_bought_raw
                FROM read_parquet(?)
                WHERE project_type = 'dex' AND event_type = 'trade' AND project = 'ston.fi'
                  AND version = 2 AND pool_address = ?
                  AND ((token_sold_address = ? AND token_bought_address = ?)
                    OR (token_sold_address = ? AND token_bought_address = ?))
                  AND event_time >= ? AND event_time < ?
                  AND tx_hash IS NOT NULL AND amount_sold_raw > 0 AND amount_bought_raw > 0
            ), amounts AS (
                SELECT event_time,
                  CASE WHEN token_sold_address = ? THEN amount_bought_raw ELSE amount_sold_raw END AS quote,
                  CASE WHEN token_sold_address = ? THEN amount_sold_raw ELSE amount_bought_raw END AS base
                FROM swaps
            ), minute AS (
                SELECT event_time // 60 AS bucket, count(*) AS n, sum(quote) AS q, sum(base) AS b,
                       max(event_time) AS last_trade
                FROM amounts GROUP BY 1
            )
            SELECT sum(n), sum(q) / 1e6, arg_max(1000.0 * q / b, bucket), max(last_trade)
            FROM minute
            """, [files, TON_DEX_POOL, PTON, USDT, USDT, PTON, start, start + DAY, PTON, PTON]).fetchone()
    # This active pool normally trades continuously. Partial partitions cannot seed a close.
    if count is None or last < start + DAY - 1200:
        return None
    return dict(start=start, end=start + DAY, close=close, volume=volume, swaps=count)


def collect_day(item):
    from duckdb import Error as ParquetError

    day, partitions = item
    if not 1 <= len(partitions) <= 2 or any(not 0 < size <= MAX_OBJECT for _, size, _ in partitions):
        return None
    try:
        modified = max(datetime.fromisoformat(stamp.replace('Z', '+00:00')) for _, _, stamp in partitions)
        with TemporaryDirectory() as directory:
            files = []
            for index, (key, size, _) in enumerate(partitions):
                body, retrieved = download(BUCKET + key, ttl=86400, timeout=25, max_attempts=2)
                if len(body) != size:
                    return None
                path = Path(directory) / f'{index}.parquet'
                path.write_bytes(body)
                files.append(str(path))
            row = aggregate(files, utc_start(day))
        if not row or not row['end'] <= modified.timestamp() <= datetime.fromisoformat(retrieved).timestamp():
            return None
        return dict(row, published_at=modified.isoformat(), retrieved_at=retrieved,
                    partitions=[BUCKET + key for key, _, _ in partitions])
    except (ValueError, OSError, URLError, ParquetError):
        return None


def read_archive():
    if not ARCHIVE.exists():
        return []
    document = json.loads(ARCHIVE.read_text(encoding='utf-8'))
    if document['version'] != 1 or len(document['rows']) > MAX_DAYS:
        raise ValueError('Invalid TON DEX archive')
    return document['rows']


def read_panel():
    rows = read_archive()
    return dict(symbol='TON', current_ticker='GRAM', pair='GRAM/USDT', venue='STON.fi v2',
                pool=TON_DEX_POOL, source_url=TON_DEX, license_url=TON_DEX_TERMS, rows=rows)


def refresh(now, *, initial_days=2):
    previous = now.date() - timedelta(days=1)
    first = previous - timedelta(days=initial_days - 1)
    archived = read_archive()
    rows = {row['start']: row for row in archived}
    try:
        missing = [(day, parts) for day, parts in objects(first, previous).items()
                   if utc_start(day) not in rows]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for row in pool.map(collect_day, missing):
                if row:
                    rows[row['start']] = row
    except (ValueError, URLError, OSError, ElementTree.ParseError):
        pass
    result = [rows[start] for start in sorted(rows)[-MAX_DAYS:]]
    if result != archived:
        temp = ARCHIVE.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(version=1, rows=result), separators=(',', ':'), allow_nan=False) + '\n',
                        encoding='utf-8')
        temp.replace(ARCHIVE)
    print(f'{len(result)} licensed daily GRAM/USDT spot observations')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', default=2, type=int, choices=range(1, MAX_DAYS + 1))
    refresh(datetime.now(timezone.utc), initial_days=parser.parse_args().days)
