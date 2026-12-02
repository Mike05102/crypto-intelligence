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
