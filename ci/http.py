"""Bounded ingestion of official public data. Missing source fields stay null."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
MAX_BYTES = 12 * 1024 * 1024

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def download(url, ttl=0, cache=Path('.cache/http'), *, stale_on_error=0, extra_headers=None,
             timeout=35, max_attempts=3, with_outcome=False):
    def result(body, retrieved, outcome):
        return (body, retrieved, outcome) if with_outcome else (body, retrieved)

    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(url.encode()).hexdigest()
    path = cache / key
    meta_path = cache / (key + '.json')
    meta = json.loads(meta_path.read_text()) if path.exists() and meta_path.exists() else {}
    if meta and time.time() - path.stat().st_mtime < ttl:
        return result(path.read_bytes(), meta['retrieved_at'], 'cache')
    headers = {'User-Agent': 'Crypto-Intelligence/1.0 research', **(extra_headers or {})}
    if meta.get('etag'):
        headers['If-None-Match'] = meta['etag']
    if meta.get('last_modified'):
        headers['If-Modified-Since'] = meta['last_modified']
    def recover(error):
        if meta and stale_on_error:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(meta['retrieved_at'])
            if age.total_seconds() <= stale_on_error:
                print(f'Reusing validated cache from {meta["retrieved_at"]} after {type(error).__name__}: {url}')
                return result(path.read_bytes(), meta['retrieved_at'], 'stale')
        raise error

    for attempt in range(max_attempts):
        try:
            with urlopen(Request(url, headers=headers), timeout=timeout) as response:
                body = response.read(MAX_BYTES + 1)
                if not body or len(body) > MAX_BYTES:
                    raise ValueError(f'Invalid download size: {url}')
                meta = {'retrieved_at': utc_now(), 'etag': response.headers.get('ETag'),
                        'last_modified': response.headers.get('Last-Modified')}
                temporary = path.with_suffix('.tmp')
                temporary.write_bytes(body)
                temporary.replace(path)
                meta_path.write_text(json.dumps(meta))
                return result(body, meta['retrieved_at'], 'fetched')
        except HTTPError as exc:
            if exc.code == 304 and meta:
                path.touch()
                return result(path.read_bytes(), meta['retrieved_at'], 'not_modified')
            if exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
            if attempt == max_attempts - 1:
                return recover(exc)
            retry_after = exc.headers.get('Retry-After')
            if retry_after:
                # Let the next scheduled run retry rather than ignoring the server.
                return recover(exc)
        except (TimeoutError, URLError) as exc:
            if attempt == max_attempts - 1:
                return recover(exc)
        time.sleep(2 ** (attempt + 1))


