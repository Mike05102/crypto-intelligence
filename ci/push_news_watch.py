"""Opportunistic recovery on a main push, not a replacement for the hourly schedule."""
import argparse
import json
import subprocess
from datetime import datetime, timedelta, timezone

from ci.refresh_watch import NEWS_MAX_AGE, REPO, read_file, timestamp


def recover_if_stale(index, now, *, run=subprocess.check_output, dispatch=subprocess.check_call):
    checked = timestamp(index.get('checked_at'))
    if checked and timedelta(0) <= now - checked < NEWS_MAX_AGE:
        return 'recent'
    status = json.loads(run([
        'gh', 'run', 'list', '--repo', REPO, '--workflow', 'news.yml', '--branch',
        'main', '--limit', '20', '--json', 'status'
    ], text=True, timeout=20))
    if not isinstance(status, list) or any(not isinstance(row, dict) or row.get('status') != 'completed' for row in status):
        return 'already_running'
    # The receiving workflow checks age again behind its own concurrency lock.
    dispatch([
        'gh', 'workflow', 'run', 'news.yml', '--repo', REPO, '--ref', 'main',
        '-f', 'watchdog=true'
    ], timeout=20)
    return 'requested'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('index')
    args = parser.parse_args()
    print('Push news watchdog:', recover_if_stale(read_file(args.index), datetime.now(timezone.utc)))
