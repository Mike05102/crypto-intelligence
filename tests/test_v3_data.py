import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from datetime import date, datetime
from unittest.mock import patch
from urllib.error import URLError
from xml.etree import ElementTree

from ci.news import collect, parse, parse_releases, update_release_archive
from ci.reference import rates


class V3DataTests(unittest.TestCase):
    def test_indicative_yen_uses_a_prior_rate_date_and_rejects_stale_fx(self):
        from ci.reference import quote_conversion

        quote = {'time': '2026-12-03T01:05:00+00:00', 'amount_usd': 2}
        rates = {'2026-12-02': {'JPY': '174.2', 'USD': '1.1'}, '2026-12-03': {'JPY': '180', 'USD': '1'}}
        row = quote_conversion(quote, rates, '2026-12-03T12:00:00Z')
        self.assertEqual(row['fx_day'], '2026-12-02')
        self.assertAlmostEqual(row['amount_jpy'], 2 * 174.2 / 1.1)
        self.assertIsNone(quote_conversion(dict(quote, time='2026-12-15T00:00:00Z'),
                                           rates, '2026-12-15T00:00:00Z'))

    def test_operator_disclosures_preserve_tickers_and_restricted_modes(self):
        from ci.operators import (BACKSEAT_ID, BINANCE_JP_ID, BITBANK_ID, COINESTATE_ID, COINHUB_ID, CUSTODIEM_ID, DIGIASSET_ID,
                                  HASHKEY_JP_ID, LASER_ID, OKJ_ID, OSL_ID, VENUE_NOTICES)

        rows = {(notice['operator_id'], notice['symbol']): notice for notice in VENUE_NOTICES}
        self.assertEqual(rows[BITBANK_ID, 'BCC']['modes'], ['dealer', 'order_book'])
        self.assertNotIn((BITBANK_ID, 'BCH'), rows)
        self.assertEqual(rows[OSL_ID, 'DAI']['modes'], ['dealer', 'otc'])
        self.assertEqual(rows[CUSTODIEM_ID, 'BTC']['state'], 'spot_paused')
        self.assertEqual(rows[OKJ_ID, 'PLT']['modes'], ['dealer'])
        self.assertEqual(rows[OKJ_ID, 'CC']['modes'], ['dealer', 'order_book', 'otc'])
        self.assertEqual(rows[COINESTATE_ID, 'OAS']['state'], 'delisted')
        self.assertEqual(rows[BACKSEAT_ID, 'BTC']['modes'], ['otc'])
        self.assertEqual(rows[BACKSEAT_ID, 'XRP']['state'], 'not_in_spot_disclosure')
        self.assertNotIn('modes', rows[BACKSEAT_ID, 'XRP'])
        self.assertTrue(rows[DIGIASSET_ID, 'BTC']['institutional_only'])
        self.assertTrue(rows[LASER_ID, 'SHIB']['institutional_only'])
        self.assertEqual(rows[HASHKEY_JP_ID, 'ETH']['modes'], ['otc'])
        self.assertEqual(rows[COINHUB_ID, 'BTC']['state'], 'atm_locations_unverified')
        self.assertEqual(rows[BINANCE_JP_ID, 'ATOM']['state'], 'order_book_paused')
        self.assertEqual(rows[BINANCE_JP_ID, 'TAO']['state'], 'modes_unverified')
        self.assertEqual(rows[BINANCE_JP_ID, 'TRB']['modes'], ['dealer', 'order_book'])

    def test_refresh_proof_requires_the_matching_slot_and_records_trigger(self):
        from ci import refresh_receipt

        with TemporaryDirectory() as directory:
            receipt = Path(directory) / 'refresh-run.json'
            marker = Path(directory) / 'refresh-slot.txt'
            marker.write_text('v2:2026-12-03/1\n')
            with patch.object(refresh_receipt, 'RECEIPT', receipt), patch.object(refresh_receipt, 'SLOT_MARKER', marker):
                with patch.dict('os.environ', {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_RUN_ID': '1234'}):
                    refresh_receipt.write('v2:2026-12-03/1')
                self.assertEqual(refresh_receipt.read()['trigger'], 'workflow_dispatch')
                marker.write_text('v2:2026-12-03/2\n')
                with self.assertRaises(ValueError):
                    refresh_receipt.read()

    def test_market_specific_cutoff_preserves_the_other_type(self):
        from ci.operators import BITTRADE_ID, VENUE_NOTICES, current_spot_notice

        now = datetime.fromisoformat('2026-12-09T15:00:00+09:00')
        notices = {notice['symbol']: current_spot_notice(notice, now) for notice in VENUE_NOTICES
                   if notice['operator_id'] == BITTRADE_ID and notice['symbol'] in {'COT', 'JASMY'}}
        self.assertEqual(notices['COT']['modes'], ['dealer'])
        self.assertEqual(notices['JASMY']['modes'], ['order_book'])

    def test_linked_account_and_direct_spot_cutoffs_differ(self):
        from ci.operators import COINCHECK_ID, MERCOIN_ID, VENUE_NOTICES, current_spot_notice

        now = datetime.fromisoformat('2026-12-10T12:00:00+09:00')
        current = {notice['operator_id']: current_spot_notice(notice, now) for notice in VENUE_NOTICES
                   if notice['symbol'] == 'SAND' and notice['operator_id'] in {COINCHECK_ID, MERCOIN_ID}}
        self.assertEqual(current[MERCOIN_ID]['state'], 'cutoff_passed')
        self.assertNotIn('modes', current[MERCOIN_ID])
        self.assertEqual(current[COINCHECK_ID]['modes'], ['dealer'])
        self.assertEqual(current[COINCHECK_ID]['scheduled_end'], '2026-12-10T14:00:00+09:00')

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


    def test_release_output_does_not_include_notes_or_claim_activation(self):
        item = dict(tag_name='v29.1', html_url='https://github.com/bitcoin/bitcoin/releases/tag/v29.1',
                    published_at='2026-11-27T00:00:00Z', body='Raw release notes',
                    draft=False, prerelease=False)
        records = parse_releases(json.dumps([dict(item, published_at='broken'), item, dict(item, prerelease=True),
                                             dict(item, html_url='https://not.example/')]),
                                 'BTC', '2026-11-28T00:00:00+00:00')
        self.assertEqual(len(records), 1)
        self.assertFalse(any('Raw release notes' in str(row) for row in records))
        self.assertIsNone(records[0]['event_date'])


    def test_preserves_official_release_archive_when_upstream_is_down(self):
        with patch('ci.news.get', side_effect=URLError('offline')):
            snapshot = collect({'BTC'})
        self.assertEqual(snapshot['release_state']['BTC'], 'hourly')
        bitcoin = [item for item in snapshot['items'] if item['symbol'] == 'BTC' and item.get('technical_log')]
        self.assertTrue(bitcoin)
        self.assertTrue(all(item['url'].startswith('https://github.com/bitcoin/bitcoin/releases/')
                            and item['retrieved_at'] > item['published_at'] for item in bitcoin))

    def test_release_refresh_preserves_first_receipt_and_legacy_archive(self):
        original = Path('data/official-release-archive.json').read_bytes()
        release = dict(symbol='OP', technical_log=True,
                       url='https://github.com/ethereum-optimism/optimism/releases/tag/test%2Fv9',
                       published_at='2026-12-03T01:00:00+00:00', retrieved_at='2026-12-03T04:00:00+00:00')
        with TemporaryDirectory() as directory:
            archive = Path(directory) / 'releases.json'
            archive.write_bytes(original)
            update_release_archive({'items': [release]}, archive)
            saved = archive.read_bytes()
            repeated = dict(release, url=release['url'].replace('%2F', '/'), retrieved_at='2026-12-04T00:00:00+00:00')
            update_release_archive({'items': [repeated]}, archive)
            self.assertEqual(archive.read_bytes(), saved)
            with patch('ci.news.RELEASE_ARCHIVE', archive), patch('ci.news.get', side_effect=URLError('offline')):
                snapshot = collect({'OP', 'BTC'})
            entry = next(item for item in snapshot['items'] if item['url'] == release['url'])
            self.assertEqual(entry['retrieved_at'], release['retrieved_at'])
            self.assertEqual(snapshot['release_state']['OP'], 'hourly')
            self.assertTrue(any(item['symbol'] == 'BTC' for item in snapshot['items']))
