"""Notify IndexNow only about newly documented, published editorial revisions."""
import argparse
import json
import re
from pathlib import Path
from .news_timing import SITE, notify_indexnow
from .seo_lastmod import iso_day, xml_dates

MAX_PATHS = 16

def groups(data):
    if data.get('version') != 1 or not isinstance(data.get('groups'), list):
        raise ValueError('Invalid editorial manifest')
    return data['groups']

def identity(group):
    day = group.get('date')
    commit = group.get('source_commit', '')
    paths = group.get('paths')
    if not iso_day(day) or not re.fullmatch(r'[a-f0-9]{40}', commit) or not group.get('reason', '').strip():
        raise ValueError('Unproven editorial revision')
    if not isinstance(paths, list) or not paths:
        raise ValueError('No editorial paths')
    for path in paths:
        if not isinstance(path, str) or not re.fullmatch(r'/(?:[a-z0-9-]+/)*', path):
            raise ValueError('Path is not canonical')
    return day, commit, tuple(sorted(set(paths)))

def new_paths(before, after, sitemap):
    prior = {identity(group) for group in groups(before)}
    changed = set()
    for group in groups(after):
        key = identity(group)
        if key not in prior:
            changed.update(key[2])
    # Canonical sitemap is the allowlist, not the submitted text.
    urls = xml_dates(sitemap)
    if any(SITE + path not in urls for path in changed):
        raise ValueError('Updated editorial URL is not canonical in built sitemap')
    if len(changed) > MAX_PATHS:
        raise ValueError('Editorial change exceeds focused submission budget')
    return tuple(sorted(changed))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before', type=Path)
    p.add_argument('after', type=Path)
    p.add_argument('sitemap', type=Path)
    args = p.parse_args()
    paths = new_paths(json.loads(args.before.read_text()), json.loads(args.after.read_text()), args.sitemap.read_bytes())
    if not paths:
        print('IndexNow: no newly documented editorial URLs.')
        return
    print('IndexNow: notified paths:', ', '.join(paths))
    print('IndexNow:', notify_indexnow(paths))

if __name__ == '__main__':
    main()
