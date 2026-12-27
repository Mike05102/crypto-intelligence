"""Verified editorial dates supplement source dates, never the build clock."""
import json
import re
from datetime import date,datetime,timezone
from pathlib import Path
from xml.etree import ElementTree

MANIFEST=Path(__file__).resolve().parents[1]/'data/editorial-lastmod.json'
NS='{http://www.sitemaps.org/schemas/sitemap/0.9}'


def iso_day(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d\d-\d\d',value):return None
    try:return date.fromisoformat(value)
    except ValueError:return None


def build_day(built):
    try:
        d=datetime.fromisoformat(built)
        return d.astimezone(timezone.utc).date() if d.tzinfo else None
    except (ValueError,TypeError):return None


def editorial_dates(cutoff, manifest=None):
    if cutoff is None:return {}
    data=json.loads(MANIFEST.read_text(encoding='utf-8')) if manifest is None else manifest
    if data.get('version')!=1 or not isinstance(data.get('groups'),list):raise ValueError('Invalid editorial date manifest')
    dates={}
    for group in data['groups']:
        day=iso_day(group['date'])
        if not day or not re.fullmatch('[a-f0-9]{40}',group['source_commit']) or not group['reason'].strip():
            raise ValueError('Unproven editorial date')
        for path in group['paths']:
            if not isinstance(path,str) or not path.startswith('/') or not path.endswith('/') or any(c in path for c in '?#'):
                raise ValueError('Noncanonical editorial date path')
            if day<=cutoff and (path not in dates or day>dates[path]):dates[path]=day
    return dates


def merge_dates(paths, observations, built, manifest=None):
    cutoff=build_day(built)
    if cutoff is None:return {}
    actual=editorial_dates(cutoff,manifest)
    result={}
    for path in paths:
        observed=iso_day((observations or {}).get(path))
        # Source-derived date is not a future observation; older publication
        # dates cannot precede known substantive page edits.
        if observed and observed<=cutoff:
            actual[path]=max(actual.get(path,observed),observed)
        if path in actual:result[path]=actual[path].isoformat()
    return result


def xml_dates(body):
    root=ElementTree.fromstring(body)
    values={}
    for entry in root.findall(NS+'url'):
        loc=entry.findtext(NS+'loc')
        mods=entry.findall(NS+'lastmod')
        if not loc or loc in values or len(mods)>1:raise ValueError('Duplicate sitemap lastmod entry')
        value=mods[0].text if mods else None
        if value is not None and iso_day(value) is None:raise ValueError('Invalid sitemap lastmod date')
        values[loc]=value
    return values


def verify_dates(full, variants, origin, built, manifest=None):
    cutoff=build_day(built)
    if cutoff is None:raise ValueError('Missing build UTC day')
    dates=xml_dates(full)
    floors=editorial_dates(cutoff,manifest)
    for url,value in dates.items():
        if value is not None and iso_day(value)>cutoff:raise ValueError('Future lastmod')
        floor=floors.get(url.removeprefix(origin))
        if floor and (value is None or iso_day(value)<floor):raise ValueError('Known editorial revision omitted from lastmod')
    for body in variants:
        for url,value in xml_dates(body).items():
            if url not in dates or dates[url]!=value:raise ValueError('Sitemap variants disagree on lastmod')
    return sum(value is not None for value in dates.values())
