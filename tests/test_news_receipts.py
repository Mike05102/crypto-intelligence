"""Real output format and failed partial-publication checks, without external submissions."""
import json
import unittest
from datetime import datetime, timezone
from email.utils import format_datetime
from unittest.mock import patch
from ci.news_timing import SITE, NEWS_ENDPOINTS, canonical_receipts

CHECKED = '2026-12-24T08:12:28.023061+00:00'
STORY = {'url': 'https://example.org/notice', 'priority': True}
OTHER = {'url': 'https://example.org/other', 'priority': True}


class Response:
    def __init__(self, url, body, kind, checked=CHECKED):
        self.url, self.body = url, body.encode()
        self.headers = {'Content-Type':kind, 'X-CI-News-Checked':checked}
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.body[:limit]


def response(req, *, bad_path='', mode=''):
    url = req.full_url
    path = url.removeprefix(SITE)
    home = url.split('?', 1)[0]
    lang = 'en' if '/en/' in home else 'ja'
    selected = path == bad_path
    checked = '2020-01-01T00:00:00+00:00' if selected and mode == 'stale' else CHECKED
    rows = [STORY, OTHER] if selected and mode == 'different' else [STORY]
    if selected and mode == 'missing': rows = []
    if path.endswith('?format=edition'):
        return Response(url, json.dumps({'checked_at':checked,'edition':rows}), 'application/json', checked)
    if path.endswith('?format=rss'):
        rss_lang = 'ja' if selected and mode == 'language' else lang
        stamp = format_datetime(datetime.fromisoformat(CHECKED).astimezone(timezone.utc), usegmt=True)
        items = ''.join('<item><guid>ci:'+lang+':'+row['url']+'</guid></item>' for row in rows)
        return Response(url, '<rss><channel><link>'+home+'</link><language>'+rss_lang+'</language><lastBuildDate>'+stamp+'</lastBuildDate>'+items+'</channel></rss>', 'application/rss+xml', checked)
    anchors = ''.join('<section data-news-url="'+r['url']+'"></section>' for r in rows)
    return Response(url, '<link rel="canonical" href="'+home+'"><!-- news-edition -->'+anchors+'<!-- /news-edition -->', 'text/html', checked)


class NewsReceipts(unittest.TestCase):
    def test_six_real_format_receipts(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req)):
            self.assertEqual(canonical_receipts(CHECKED, [STORY]), dict.fromkeys(NEWS_ENDPOINTS, True))

    def test_stale_rss_invalidates_receipts(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/?format=rss',mode='stale')):
            self.assertFalse(canonical_receipts(CHECKED, [STORY])['/en/news/?format=rss'])

    def test_wrong_language_invalidates_receipts(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/?format=rss',mode='language')):
            self.assertFalse(canonical_receipts(CHECKED, [STORY])['/en/news/?format=rss'])

    def test_different_headline_set_invalidates_receipts_even_if_priority_present(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/?format=edition',mode='different')):
            receipts = canonical_receipts(CHECKED,[STORY])
            self.assertTrue(receipts['/news/'])
            self.assertFalse(receipts['/en/news/?format=edition'])
            self.assertFalse(receipts['/news/?format=rss'])

    def test_canonical_html_missing_priority(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/',mode='missing')):
            self.assertFalse(canonical_receipts(CHECKED,[STORY])['/en/news/'])
