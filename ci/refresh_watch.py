"""Check public freshness and request the existing data jobs when they are overdue."""

import argparse
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


REPO = 'Mike05102/crypto-intelligence'
SITE = 'https://crypto-intelligence.pages.dev'
RAW = f'https://raw.githubusercontent.com/{REPO}'
NEWS_MAX_AGE = timedelta(minutes=65)
SCHEDULED_NEWS_MAX_AGE = timedelta(minutes=45)
RETRY_DELAY = timedelta(minutes=25)
POST_EXPIRY_MARGIN = timedelta(minutes=15)


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return result if result.tzinfo else None


def current_slot(now):
    return f'v2:{now:%Y-%m-%d}/{now.hour // 6}'


def news_due(index, posts, now, *, max_age=NEWS_MAX_AGE):
    checked = timestamp(index.get('checked_at'))
    if not checked or not timedelta(0) <= now - checked < max_age:
        return True
    health = index.get('news_health') or {}
    if health.get('expected') and not health.get('retrieved'):
        return True
    if now - checked < RETRY_DELAY:
        return False
    run = index.get('run') or {}
    image = posts.get('image') or {}
    expires = timestamp(image.get('expires_at'))
    return (not run.get('retrieved') or posts.get('run') != run.get('run_id')
            or not index.get('market', {}).get('price')
            or (bool(image) and (not expires or expires <= now + POST_EXPIRY_MARGIN))
            or (len(posts.get('items', [])) == 3 and not image))


def market_due(published, now, committed=None):
    target = current_slot(now)
    live = published.get('refresh') or {}
    if committed and committed.get('slot') == target:
        if live.get('run_id') == committed.get('run_id'):
            return False
        recorded = timestamp(committed.get('recorded_at'))
        return (committed.get('deployment_attempt', 1) < 2
                and recorded is not None and now - recorded >= RETRY_DELAY)
    return live.get('slot') != target


def read_file(path):
    try:
        document = json.loads(Path(path).read_text(encoding='utf-8'))
        return document if isinstance(document, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def get_json(url, limit):
    req = Request(url, headers={'User-Agent': 'CryptoIntelligenceRefreshWatch/1.0',
                                'Cache-Control': 'no-cache', 'Accept': 'application/json'})
    try:
        with urlopen(req, timeout=10) as response:
            data = response.read(limit + 1)
        if len(data) <= limit:
            document = json.loads(data)
            if isinstance(document, dict):
                return document
    except (OSError, URLError, ValueError):
        pass
    return {}


def observe(now):
    news = get_json(RAW + '/refs/heads/news-index/official-news.json', 256 * 1024)
    posts = get_json(RAW + '/refs/heads/news-index/market-posts.json', 32 * 1024)
    if news_due(news, posts, now) or posts.get('run') != (news.get('run') or {}).get('run_id'):
        alternate = get_json(RAW + '/news-index/official-news.json', 256 * 1024)
        alternate_time = timestamp(alternate.get('checked_at'))
        current_time = timestamp(news.get('checked_at'))
        if alternate_time and alternate_time <= now and (
                not current_time or current_time > now or alternate_time >= current_time):
            alternate_posts = get_json(RAW + '/news-index/market-posts.json', 32 * 1024)
            indexes = (news, alternate) if alternate_time == current_time else (alternate,)
            news, posts = max(
                ((index, post) for index in indexes for post in (posts, alternate_posts)),
                key=lambda pair: (not news_due(*pair, now),
                                  bool(pair[1].get('run')) and pair[1]['run'] == (pair[0].get('run') or {}).get('run_id')))
    public_market = get_json(SITE + '/snapshot.json', 64 * 1024)
    return dict(checked_at=news.get('checked_at'), scheduled=news.get('last_scheduled', {}).get('checked_at'),
                retrieved_sources=len(news.get('run', {}).get('retrieved', [])),
                top3=[row['symbol'] for row in posts.get('items', [])],
                market_slot=(public_market.get('refresh') or {}).get('slot'), target_slot=current_slot(now),
                news_due=news_due(news, posts, now), market_due=market_due(public_market, now))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    local = commands.add_parser('news')
    local.add_argument('index')
    local.add_argument('posts')
    local.add_argument('--scheduled', action='store_true')
    market = commands.add_parser('market')
    market.add_argument('receipt')
    commands.add_parser('check')
    commands.add_parser('recover')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if args.mode == 'news':
        index = read_file(args.index)
        max_age = SCHEDULED_NEWS_MAX_AGE if args.scheduled else NEWS_MAX_AGE
        run = index.get('run') or {}
        manual_edition = run.get('trigger') == 'workflow_dispatch' and not run.get('requested_by')
        print(str((args.scheduled and manual_edition) or news_due(index, read_file(args.posts), now, max_age=max_age)).lower())
    elif args.mode == 'market':
        snapshot = get_json(SITE + '/snapshot.json', 64 * 1024)
        print(str(market_due(snapshot, now, committed=read_file(args.receipt))).lower())
    else:
        status = observe(now)
        if args.mode == 'recover' and (status['news_due'] or status['market_due']):
            active = subprocess.check_output(
                ['gh', 'run', 'list', '--repo', REPO, '--workflow', 'news.yml', '--branch', 'main',
                 '--limit', '6', '--json', 'status'], text=True, timeout=20)
            if any(run['status'] != 'completed' for run in json.loads(active)):
                status['recovery'] = 'already_running'
            else:
                subprocess.run(['gh', 'workflow', 'run', 'news.yml', '--repo', REPO, '--ref', 'main',
                                '--field', 'watchdog=true'], check=True, timeout=20)
                status['recovery'] = 'queued'
        print(json.dumps(status))


if __name__ == '__main__':
    main()
