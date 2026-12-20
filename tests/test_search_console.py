from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ci.search_console import QUANTUM_QUERY, QUANTUM_URL, Unavailable, collect, mobile_report, performance_export

DAY = date(2026, 12, 15)


class SearchConsoleTests(unittest.TestCase):
    def test_mobile_comparison_keeps_missing_rows_distinct_from_zero_clicks(self):
        def service(_token, start, _end, dims, filters, *, query_pattern):
            self.assertIn(('device', 'mobile'), filters)
            if ('country', 'usa') not in filters:
                return []
            self.assertIn('crypto news', query_pattern)
            keys = ['crypto news', 'https://crypto-intelligence.pages.dev/en/'] if 'page' in dims else ['crypto news']
            return [dict(keys=keys, position=7 if start == DAY else 5, clicks=0, impressions=40)]

        with patch('ci.search_console.search_analytics', side_effect=service):
            report = mobile_report('unused', DAY, DAY)
        observed = report['markets']['usa']['Crypto News']
        self.assertEqual(observed['current']['clicks'], 0)
        self.assertEqual(observed['average_position_change'], 2)
        self.assertEqual(observed['traffic_change'], {'clicks': 0, 'impressions': 0})
        self.assertEqual(observed['follow_up'], 'review_landing_page')
        self.assertIsNone(report['markets']['jpn']['仮想通貨 ニュース']['current'])
        self.assertIsNone(report['markets']['usa']['crypto volume spike']['traffic_change'])

    def test_fewer_clicks_on_the_expected_page_flags_the_snippet(self):
        def service(_token, start, _end, dims, filters, *, query_pattern):
            if ('country', 'usa') not in filters:
                return []
            self.assertIn('crypto volume spike', query_pattern)
            keys = ['crypto volume spike']
            if 'page' in dims:
                keys.append('https://crypto-intelligence.pages.dev/en/price-move-research/')
            clicks = 1 if start == DAY else 5
            return [dict(keys=keys, position=6, clicks=clicks, impressions=100, ctr=clicks / 100)]

        with patch('ci.search_console.search_analytics', side_effect=service):
            report = mobile_report('unused', DAY, DAY)
        result = report['markets']['usa']['crypto volume spike']
        self.assertEqual(result['traffic_change']['clicks'], -4)
        self.assertAlmostEqual(result['traffic_change']['ctr'], -0.04)
        self.assertEqual(result['follow_up'], 'review_snippet_and_search_intent')

    def test_quantum_report_filters_the_canonical_and_exact_query(self):
        with patch('ci.search_console.access_token', return_value='unused'), \
                patch('ci.search_console.inspect_urls', return_value={'urls': [], 'error': 'HTTP 403'}) as inspect, \
                patch('ci.search_console.search_analytics', return_value=[]) as analytics:
            report = collect(DAY, DAY, quantum=True)
        inspect.assert_called_once_with('unused', (QUANTUM_URL,))
        self.assertEqual(analytics.call_args.args[-1], (('page', QUANTUM_URL), ('query', QUANTUM_QUERY)))
        self.assertEqual(report['errors']['quantum_inspection'], 'HTTP 403')
        self.assertIsNone(report['quantum']['inspection'])

    def test_missing_credentials_are_not_zero_traffic(self):
        with patch('ci.search_console.access_token', side_effect=Unavailable('no access')):
            report = collect(DAY, DAY, inspect=True)
        self.assertEqual(report['analytics'], {})
        self.assertEqual(report['errors'], {'authorization': 'no access'})
        self.assertIsNone(report['sitemap_inspection'])
        self.assertIsNone(report['google_organic_visitors'])

    def test_csv_import_works_without_api_and_retains_separate_totals(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'performance.zip'
            with ZipFile(path, 'w') as archive:
                archive.writestr('Chart.csv', 'Date,Clicks,Impressions,CTR,Position\n2026-12-15,2,10,20%,4.2\n')
                archive.writestr('Queries.csv', 'Top queries,Clicks,Impressions,CTR,Position\ncrypto CI,1,3,33.3%,2\n')
                archive.writestr('Pages.csv', 'Top pages,Clicks,Impressions,CTR,Position\nhttps://example.com/,2,10,20%,4.2\n')
            data = performance_export(path, DAY, DAY)
        with patch('ci.search_console.access_token') as token:
            report = collect(DAY, DAY, exported=data)
        token.assert_not_called()
        self.assertEqual(report['analytics']['total'][0]['clicks'], 2)
        self.assertEqual(report['analytics']['queries'][0]['clicks'], 1)
        self.assertIsNone(report['google_organic_visitors'])
