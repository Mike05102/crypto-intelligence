"""Follow the same 20 high-balance workchain-0 addresses through daily TON changes."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from ci.http import utc_now
from ci.network_signals import timestamp
from ci.sources import TON_BALANCES
from ci.ton_dex import BUCKET, DAY, objects, utc_start

ARCHIVE = Path('data/ton-large-addresses.json')
REVIEW = Path('data/ton-cohort-review.json')
PREFIX = 'v1.1/ton/balances_history/'
BASELINE = date(2026, 11, 24)
MAX_PARTITION = 110 * 1024 * 1024
MEMBERS = 20
NANO = 10 ** 9


def fetch_partition(key, size, destination):
    request = Request(BUCKET + key, headers={'User-Agent': 'Crypto-Intelligence/1.0 research'})
    received = 0
    with urlopen(request, timeout=25) as response, destination.open('wb') as target:
        while chunk := response.read(1024 * 1024):
            received += len(chunk)
            if received > size:
                raise ValueError('Unexpected TON partition size')
            target.write(chunk)
    if received != size:
        raise ValueError('Incomplete TON partition')


def day_balances(day, partitions, members):
    import duckdb

    if not 1 <= len(partitions) <= 2 or any(not 0 < size <= MAX_PARTITION for _, size, _ in partitions):
        raise ValueError('TON balance storage limit')
    with TemporaryDirectory() as directory, duckdb.connect(config={'threads': 2}) as db:
        files = []
        for index, (key, size, _) in enumerate(partitions):
            path = Path(directory) / f'{index}.parquet'
            fetch_partition(key, size, path)
            files.append(str(path))
        low, high = db.execute("SELECT min(timestamp), max(timestamp) FROM read_parquet(?)", [files]).fetchone()
        start = utc_start(day)
        if not (start <= low <= start + 900 and start + DAY - 900 <= high < start + DAY):
            raise ValueError('Partial TON balance day')
        # Logical time selects the last reported balance for each address.
        if members:
            result = db.execute("""
                SELECT address, arg_max(amount, lt) AS amount
                FROM read_parquet(?) WHERE asset = 'TON' AND address IN (SELECT unnest(?))
                GROUP BY address
                """, [files, list(members)]).fetchall()
        else:
            result = db.execute("""
                SELECT address, arg_max(amount, lt) AS amount
                FROM read_parquet(?)
                WHERE asset = 'TON' AND regexp_full_match(address, '0:[0-9A-F]{64}')
                GROUP BY address HAVING arg_max(amount, lt) >= 100000000000000
                ORDER BY amount DESC, address LIMIT ?
                """, [files, MEMBERS]).fetchall()
    if any(value is None or value < 0 for _, value in result) or not (members or len(result) == MEMBERS):
        raise ValueError('Invalid TON balance cohort')
    return {address: int(balance) for address, balance in result}


def read():
    if not ARCHIVE.exists():
        return dict(version=1, members={}, rows=[])
    archive = json.loads(ARCHIVE.read_text(encoding='utf-8'))
    if (archive['version'] != 1 or len(archive['members']) != MEMBERS or len(archive['rows']) > 90
            or any(not re.fullmatch(r'0:[0-9A-F]{64}', address) for address in archive['members'])):
        raise ValueError('Invalid TON cohort archive')
    return archive


def measure():
    archive = read()
    rows = archive['rows']
    by_end = {row['end']: row for row in rows}
    samples = []
    for row in rows:
        start = row['end'] - 7 * DAY
        window = [by_end.get(end) for end in range(start, row['end'] + DAY, DAY)]
        if any(item is None for item in window):
            continue
        prior = window[0]
        samples.append(dict(symbol='GRAM', price_symbol='TON', cohort_id=BASELINE.isoformat(), classification_changed=False,
                            start=datetime.fromtimestamp(start, timezone.utc).isoformat(),
                            observed_at=datetime.fromtimestamp(row['end'], timezone.utc).isoformat(),
                            available_at=max((item['published_at'] for item in window), key=timestamp),
                            retrieved_at=max((item['retrieved_at'] for item in window), key=timestamp),
                            previous_balance=prior['balance_nano'] / NANO,
                            current_balance=row['balance_nano'] / NANO,
                            source_urls=[TON_BALANCES]))
    result = dict(asset='GRAM', chain='TON', members=MEMBERS, baseline=BASELINE.isoformat(), samples=samples)
    if REVIEW.is_file() and archive.get('members'):
        evidence = json.loads(REVIEW.read_text(encoding='utf-8'))
        digest = sha256('\n'.join(sorted(archive['members'])).encode()).hexdigest()
        if digest == evidence['members_sha256']:
            result['bridge_review'] = {key: value for key, value in evidence.items() if key != 'members_sha256'}
    return result


def refresh(now):
    from duckdb import Error as ParquetError

    archive = read()
    rows, members = archive['rows'], archive['members']
    next_day = (datetime.fromtimestamp(rows[-1]['end'], timezone.utc).date() if rows else BASELINE)
    last = min(now.date() - timedelta(days=1), next_day + timedelta(days=1 if rows else 8))
    if next_day > last:
        return
    try:
        partitions = objects(next_day, last, prefix=PREFIX)
        for offset in range((last - next_day).days + 1):
            day = next_day + timedelta(days=offset)
            files = partitions.get(day)
            if not files:
                break
            available = max(timestamp(stamp) for _, _, stamp in files)
            end = utc_start(day) + DAY
            if not end <= available <= int(now.timestamp()):
                break
            members.update(day_balances(day, files, members))
            rows.append(dict(end=end, balance_nano=sum(members.values()), retrieved_at=utc_now(),
                             published_at=datetime.fromtimestamp(available, timezone.utc).isoformat(),
                             partitions=[BUCKET + key for key, _, _ in files]))
    except (ValueError, OSError, URLError, ElementTree.ParseError, ParquetError) as error:
        print(f'TON balances paused at the last valid partition: {type(error).__name__}')
    if rows:
        temporary = ARCHIVE.with_suffix('.tmp')
        temporary.write_text(json.dumps(dict(version=1, members=members, rows=rows[-90:]),
                                        separators=(',', ':')) + '\n', encoding='utf-8')
        temporary.replace(ARCHIVE)
    print(f'{len(rows)} contiguous confirmed balance days for {len(members)} fixed public addresses')


if __name__ == '__main__':
    refresh(datetime.now(timezone.utc))
