"""Daily comparison of scoped, first-party protocol evidence."""
import json
from datetime import timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlsplit

from ci.market import get
from ci.market_topics import QUANTUM
from ci.sources import QUANTUM_PROPOSALS


def watch(previous, sources, now, fetch=get):
    day = (now + timedelta(hours=9)).date().isoformat()
    same_day = previous.get('jst_day') == day
    checked = now.isoformat()
    results = {}
    for topic in QUANTUM['rows']:
        symbol = topic['symbol']
        old = previous.get('assets', {}).get(symbol, {})
        if same_day and old and old.get('state') != 'unavailable':
            results[symbol] = old
            continue
        source = sources.get(symbol, {})
        if source.get('status') != 'observed':
            results[symbol] = dict(old, checked=checked, state='unavailable')
            continue
        evidence = {row['url']: row['published_at'] for row in source['items'] if row.get('quantum')}
        revision = None
        if symbol in QUANTUM_PROPOSALS:
            endpoint, repo = QUANTUM_PROPOSALS[symbol]
            try:
                body, _ = fetch(endpoint, 1800)
                commits = json.loads(body)
                if not isinstance(commits, list) or not commits:
                    raise ValueError('Missing proposal history')
                commit = commits[0]
                address = urlsplit(commit['html_url'])
                if address.scheme != 'https' or address.netloc != 'github.com' or not address.path.startswith(f'/{repo}/commit/'):
                    raise ValueError('Unexpected proposal provenance')
                revision = address.geturl()
                if revision != old.get('revision'):
                    evidence[revision] = commit['commit']['committer']['date']
            except (ValueError, KeyError, TypeError, URLError, TimeoutError):
                results[symbol] = dict(old, checked=checked, state='unavailable')
                continue
        updates = {url: date for url, date in evidence.items() if old.get('evidence', {}).get(url) != date}
        latest = max(updates.items(), key=lambda item: item[1], default=None)
        source_evidence = {url: date for url, date in evidence.items() if url != revision}
        state = 'baseline' if not old.get('last_success') else 'changed' if latest else 'unchanged'
        results[symbol] = dict(checked=checked, last_success=checked, state=state,
                               revision=revision, evidence=source_evidence, change=latest or old.get('change'))
    return dict(jst_day=day, checked_at=checked, assets=results)
