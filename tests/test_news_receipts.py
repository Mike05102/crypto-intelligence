"""Real output format and failed partial-publication checks, without external submissions."""
import json
import tempfile
from pathlib import Path
from io import StringIO
from contextlib import redirect_stdout
import unittest
from datetime import datetime, timezone
from email.utils import format_datetime
from unittest.mock import patch
from ci.news_timing import SITE, NEWS_ENDPOINTS, canonical_receipts, verify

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
    if mode == 'reverse': rows = [OTHER, STORY] if selected else [STORY, OTHER]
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
            self.assertTrue(receipts['/news/?format=rss'])

    def test_canonical_html_missing_priority(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/',mode='missing')):
            self.assertFalse(canonical_receipts(CHECKED,[STORY])['/en/news/'])

    def test_nonpriority_html_difference_invalidates_receipt(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req,bad_path='/en/news/',mode='different')):
            receipts = canonical_receipts(CHECKED, [], [STORY])
            self.assertFalse(receipts['/en/news/'])
            self.assertTrue(receipts['/news/'])

    def test_all_receipts_wrong_against_actual_index(self):
        with patch('ci.news_timing.urlopen', side_effect=lambda req,**kw: response(req)):
            self.assertFalse(any(canonical_receipts(CHECKED, [], [OTHER]).values()))

    def test_reordered_same_headlines_not_delivery(self):
        with patch('ci.news_timing.urlopen',side_effect=lambda req,**kw:response(req,bad_path='/en/news/?format=rss',mode='reverse')):
            receipts=canonical_receipts(CHECKED,[],[STORY,OTHER])
            self.assertFalse(receipts['/en/news/?format=rss'])
            self.assertTrue(receipts['/news/?format=rss'])

    def test_duplicate_html_urls_invalidates_receipt(self):
        def duplicate(req, **kw):
            res = response(req)
            if req.full_url == SITE+'/en/news/':
                res.body += b'<section data-news-url="https://example.org/notice"></section>'
            return res
        with patch('ci.news_timing.urlopen', side_effect=duplicate):
            self.assertFalse(canonical_receipts(CHECKED, [], [STORY])['/en/news/'])

    def test_no_premature_publication_claim_or_notification(self):
        with tempfile.TemporaryDirectory() as folder:
            delivery = Path(folder) / 'pending.json'
            delivery.write_text(json.dumps([{**STORY, 'date': CHECKED}]))
            logged = StringIO()
            with patch('ci.news_timing.canonical_receipts', return_value=dict.fromkeys(NEWS_ENDPOINTS, False)), patch('ci.news_timing.sleep'), patch('ci.news_timing.notify_indexnow') as notify, redirect_stdout(logged):
                verify({'checked_at': CHECKED, 'edition':[STORY]}, delivery)
            notify.assert_not_called()
            self.assertIn('awaiting public verification', logged.getvalue())
            self.assertNotIn('public_within_60m', logged.getvalue())
            self.assertNotIn('Priority stories, verified across all six', logged.getvalue())
            self.assertEqual(len(json.loads(delivery.read_text())), 1)

    def test_git_verified_but_raw_edge_unverified_keeps_pending(self):
        with tempfile.TemporaryDirectory() as folder:
            delivery=Path(folder)/'pending.json'
            delivery.write_text(json.dumps([{**STORY,'date':CHECKED}]))
            with patch('ci.news_timing.canonical_receipts',return_value=dict.fromkeys(NEWS_ENDPOINTS,True)),patch('ci.news_timing.notify_indexnow') as notify,patch('builtins.print'):
                self.assertFalse(verify({'checked_at':CHECKED,'edition':[STORY]},delivery,raw_edge_verified=False))
            notify.assert_not_called()
            self.assertEqual(len(json.loads(delivery.read_text())),1)

    def test_diagnostics_distinguish_timeout_http_and_timestamp(self):
        from urllib.error import HTTPError,URLError
        def probe(req,**kw):
            self.assertEqual(kw['timeout'],8)
            path=req.full_url.removeprefix(SITE)
            if path=='/news/':raise TimeoutError()
            if path=='/news/?format=rss':raise HTTPError(req.full_url,503,'service outage',{},None)
            if path=='/en/news/':raise URLError('network')
            return response(req,bad_path='/en/news/?format=rss',mode='stale')
        diagnostic={}
        with patch('ci.news_timing.urlopen',side_effect=probe):
            result=canonical_receipts(CHECKED,[],[STORY],diagnostics=diagnostic)
        self.assertEqual(diagnostic['/news/'],'timeout')
        self.assertEqual(diagnostic['/news/?format=rss'],'http_503')
        self.assertEqual(diagnostic['/en/news/'],'network_error')
        self.assertEqual(diagnostic['/en/news/?format=rss'],'checked_at_mismatch')
        self.assertFalse(result['/news/'])
        self.assertTrue(result['/news/?format=edition'])


class IndependentOverlayLiveTests(unittest.TestCase):
    def test_live_overlay_uses_original_receipt_and_exact_six_route_edition(self):
        from ci.live import verify_pending_editorial_overlay
        from datetime import datetime,timedelta,timezone
        from email.message import Message
        from io import BytesIO
        now=datetime.now(timezone.utc)
        checked=(now-timedelta(minutes=10)).isoformat()
        article={'url':'https://example.com/primary','date':now.date().isoformat(),'date_kind':'date','independent_review':True,
                 'first_retrieved_at':(now-timedelta(minutes=5)).isoformat(),'reviewed_at':(now-timedelta(minutes=4)).isoformat(),'priority':True}
        class Response(BytesIO):
            status=200;url='https://crypto-intelligence.pages.dev/news/?format=edition'
            def __init__(self,rows):
                super().__init__(json.dumps({'checked_at':checked,'edition':rows}).encode())
                self.headers=Message();self.headers['Content-Type']='application/json; charset=utf-8';self.headers['X-Robots-Tag']='noindex';self.headers['X-CI-News-Checked']=checked
        with patch('ci.live.independent_edition',return_value=[article]),patch('ci.live.urlopen',return_value=Response([article])) as fetch,patch('ci.live.canonical_receipts',return_value={'six':True}) as receipts:
            verify_pending_editorial_overlay({'checked_at':checked});fetch.assert_called_once();receipts.assert_called_once()
            self.assertEqual(receipts.call_args.args,(checked,(),[article]))
        with patch('ci.live.independent_edition',return_value=[article]),patch('ci.live.urlopen',return_value=Response([])),patch('ci.live.canonical_receipts') as receipts:
            with self.assertRaisesRegex(ValueError,'not correctly included'):verify_pending_editorial_overlay({'checked_at':checked})
            receipts.assert_not_called()
        with patch('ci.live.independent_edition',return_value=[article]),patch('ci.live.urlopen') as fetch:
            verify_pending_editorial_overlay({'checked_at':now.isoformat()});fetch.assert_not_called()
