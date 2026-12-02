import unittest
from datetime import date
from xml.etree import ElementTree

from ci.news import parse
from ci.reference import rates


class V3DataTests(unittest.TestCase):
    def test_unregistered_exchange_notice_keeps_time_and_official_origin(self):
        rss = b'''<rss><channel>
            <item><title>crypto</title><link>https://example.invalid/</link></item>
            <item><title>\xe7\x84\xa1\xe7\x99\xbb\xe9\x8c\xb2\xe3\x81\xae\xe6\x9a\x97\xe5\x8f\xb7\xe8\xb3\x87\xe7\x94\xa3</title><link>https://www.fsa.go.jp/test</link>
            <pubDate>Fri, 27 Nov 2026 18:00:00 JST</pubDate></item>
        </channel></rss>'''
        items = parse(rss, '2026-11-28T00:00:00+00:00')
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['published_at'], '2026-11-27T09:00:00+00:00')
        self.assertIsNone(items[0]['event_date'])

    def test_ecb_preserves_quoted_constituents(self):
        body = b'''<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01"
            xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
            <gesmes:Sender><gesmes:name>European Central Bank</gesmes:name></gesmes:Sender>
            <Cube><Cube time="2026-11-27"><Cube currency="USD" rate="1.0930"/>
            <Cube currency="JPY" rate="174.20"/></Cube></Cube></gesmes:Envelope>'''
        self.assertEqual(rates(body, date(2026, 12, 2)), {'2026-11-27': {'USD': '1.0930', 'JPY': '174.20'}})
        with self.assertRaises(ValueError):
            rates(body, date(2026, 11, 26))
        with self.assertRaises(ElementTree.ParseError):
            rates(b'<', date(2026, 12, 2))
