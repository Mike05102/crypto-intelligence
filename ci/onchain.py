"""Verified block-header observations from bitcoin-data's CC0 stale block dataset."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import re
from urllib.error import URLError

from ci.sources import STALE_BLOCKS


def parse_stale_blocks(body):
    records = {}
    for row in csv.DictReader(StringIO(body.decode('utf-8'))):
        height = int(row['height'])
        digest = row['hash']
        if height <= 0 or not re.fullmatch(r'[0-9a-f]{64}', digest) or digest in records:
            raise ValueError('Invalid or duplicate block identity')
        header = bytes.fromhex(row['header'])
        header_time = None
        if header:
            if len(header) != 80 or sha256(sha256(header).digest()).digest()[::-1].hex() != digest:
                raise ValueError('Block hash differs from the source header')
            header_time = datetime.fromtimestamp(int.from_bytes(header[68:72], 'little'), timezone.utc).isoformat()
        records[digest] = dict(height=height, hash=digest, header_time=header_time)
    if not records:
        raise ValueError('Empty stale block dataset')
    return sorted(records.values(), key=lambda row: row['height'], reverse=True)


def collect_stale_blocks():
    from ci.market import get

    try:
        body, retrieved = get(STALE_BLOCKS, 21600)
        records = parse_stale_blocks(body)
    except (ValueError, KeyError, URLError, TimeoutError):
        return dict(status='missing', source_url=STALE_BLOCKS, retrieved_at=None, count=None, recent=[])
    return dict(status='observed', source_url=STALE_BLOCKS, retrieved_at=retrieved,
                count=len(records), recent=records[:12])


def collect_samples():
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import duckdb

    from ci.market import get
    from ci.sources import ETH_FEES, SOL_PRICES

    datasets = (
        (ETH_FEES, 'e4184d9272eaf19f9ccfcc930c7619b243ab1d1e9b7bc36a36d19a9bf3beb924',
         """
         SELECT min(block_timestamp) AS date_from, max(block_timestamp) AS date_to,
                min(block_number) AS first_block, max(block_number) AS last_block,
                count(DISTINCT transaction_hash) AS transactions,
                count(DISTINCT from_address) AS distinct_senders,
                sum(CAST(execution_fee_wei AS HUGEINT))::VARCHAR AS execution_fee_wei
           FROM read_parquet(?)
          WHERE chain = 'ethereum'
         """),
        (SOL_PRICES, '63d3d2afca3a31a6b737ee2ea5cb85c5feb4dfa03dae80fb87756be086b976c9',
         """
         SELECT bucket_start, usd_price, price_low, price_high, observations, price_method, confidence
           FROM read_parquet(?)
          WHERE mint = 'native' AND granularity = 'day' AND usd_price > 0
          ORDER BY bucket_start
         """),
    )
    results = {}
    with TemporaryDirectory() as directory, duckdb.connect(config={'threads': 1, 'memory_limit': '128MB'}) as db:
        path = Path(directory) / 'sample.parquet'
        for (source, digest, sql), symbol in zip(datasets, ('ETH', 'SOL')):
            try:
                body, retrieved = get(source, 86400 * 365)
                if sha256(body).hexdigest() != digest:
                    raise ValueError('Pinned sample checksum mismatch')
                path.write_bytes(body)
                query = db.execute(sql, [str(path)])
                columns = [column[0] for column in query.description]
                rows = [dict(zip(columns, (value.replace(tzinfo=timezone.utc).isoformat()
                                           if isinstance(value, datetime) else value for value in record)))
                        for record in query.fetchall()]
                if not rows or any(value is None for row in rows for value in row.values()):
                    raise ValueError('Sample has no complete observations')
            except (ValueError, KeyError, URLError, TimeoutError, duckdb.Error):
                results[symbol] = dict(source_url=source, status='missing', retrieved_at=None, rows=[])
                continue
            results[symbol] = dict(source_url=source, status='historical_sample', retrieved_at=retrieved, rows=rows)
    return results



def collect_supply():
    from ci.market import get, numeric
    from ci.sources import VERO

    try:
        body, retrieved = get(VERO, 365 * 86400)
        if sha256(body).hexdigest() != '3ad5f40c86988e525f06b3e7db67a5494c9e911f0bcba9abc31c6dda9be54d0b':
            raise ValueError('BitcoinVero release checksum mismatch')
        rows = list(csv.DictReader(StringIO(body.decode('utf-8-sig'))))
        if len(rows) != 6473 or rows[-1]['date'] != '2026-09-23':
            raise ValueError('Unexpected BitcoinVero date coverage')
        latest = rows[-2]
        return dict(status='historical', source_url=VERO, attribution='https://bitcoinvero.com/data/v2.0.0/',
                    observed_date=latest['date'], retrieved_at=retrieved,
                    utxo_supply_btc=numeric(latest['supply_btc']),
                    live_utxo_count=int(float(latest['live_utxo_count'])))
    except (ValueError, KeyError, URLError, TimeoutError):
        return dict(status='missing', source_url=VERO, observed_date=None, retrieved_at=None)
