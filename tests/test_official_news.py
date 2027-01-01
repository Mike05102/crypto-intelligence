import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError

from PIL import Image
from ci.briefing import hourly_post_material
from ci.news_timing import NEWS_PAGES, on_publication, prepare, verify
from ci.news import MARKET_BRIEFINGS
from ci.official_news import BRIEF_FEEDS, PROJECT_FEEDS, URLS, catalog, entries, ethereum_meetings, item_key, market_readings, optech_newsletters, refresh, solana_proposals, strategy_filings
from ci.news_context import BASE_QUANTUM, BOJ_DECISION, ECB_DECISION, SEC_EQUINITI, SOL_FINALITY_PROPOSAL, SOL_UPDATE, STRATEGY_PURCHASE
from ci.outreach import top3_posts
from ci.share_art import POST_ART_LIMIT, save_top3_image
from ci.sources import BASE_NEWS, BITMINER_ENFORCEMENT, ETH_MEETINGS, FEDERAL_REGISTER_CRYPTO, MARKET_TICKERS, SPECTRUM_LIVE, OPTECH_NEWS, SEC_CRYPTO, SEC_NEWS, SOLANA_NEWS, SOLANA_PROPOSALS, STRATEGY_FILINGS

FEED = """<rss><channel>
<item><title>SEC digital assets notice</title><link>https://www.sec.gov/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
<item><title>Crypto notice from another host</title><link>https://example.invalid/abc</link>
<pubDate>Fri, 04 Dec 2026 09:00:00 -0500</pubDate></item>
</channel></rss>""".encode()
EMPTY = b'<rss><channel/></rss>'
ISSUER = json.dumps({'cik': '0001050446', 'filings': {'recent': {
    'form': ['8-K'], 'accessionNumber': ['0001193125-26-488929'],
    'items': ['7.01,8.01'], 'acceptanceDateTime': ['2026-12-07T13:00:16.000Z'],
}}}).encode()


def payload(url):
    if url == SEC_CRYPTO:
        return b'<table><tr><th>Date</th><th>Speaker/Division</th><th>Statement</th></tr></table>'
    if url == FEDERAL_REGISTER_CRYPTO:
        return b'{"results":[]}'
    if url == BITMINER_ENFORCEMENT:
        return b'{"license":{"url":"https://creativecommons.org/licenses/by/4.0/"},"fields":["date","agency","document"],"rows":[]}'
    if url in PROJECT_FEEDS.values() or url in (ETH_MEETINGS, SOLANA_PROPOSALS):
        return b'[]'
    if url == STRATEGY_FILINGS:
        return ISSUER
    if url.endswith('bitcoinops.org/feed.xml'):
        return b'<feed xmlns="http://www.w3.org/2005/Atom"/>'
    return FEED if url == SEC_NEWS else EMPTY


class OfficialNews(unittest.TestCase):
    def test_hourly_turnover_inbox_keeps_medians_for_eligible_assets_without_retrofitting(self):
        now = datetime(2027, 1, 1, 6, 10, tzinfo=timezone.utc)
        quote = dict(source_url=SPECTRUM_LIVE, time=now.isoformat(), retrieved_at=now.isoformat(),
                     amount_usd=2, volume_usd_24h=60, venues=4,
                     volume_median_days=30, volume_median_usd_30d=20)
        values = {'BTC': quote, 'ETH': quote | {'volume_median_usd_30d': 30}}
        with TemporaryDirectory() as d:
            path = Path(d, 'turnover-observations.json')
            with patch('ci.official_news.datetime', wraps=datetime) as clock, \
                 patch('ci.official_news.collect_quotes', return_value=({}, values, {'feeds':{'live':{'state':'observed'}}})), \
                 patch('ci.official_news.collect_rate', return_value=({}, {}, {})), \
                 patch('ci.official_news.quote_conversion', return_value=None), \
                 patch('ci.official_news.collect_sol', return_value=None), \
                 patch('ci.official_news.collect_market_table', return_value={}), \
                 patch('ci.official_news.coinlore.collect', return_value={}):
                clock.now.return_value = now
                market_readings(now, {}, path, ranking_symbols={'BTC'})
                before = path.read_bytes()
                self.assertEqual(json.loads(before)['rows'][0]['provider_median30'], {'BTC':20})
                self.assertEqual(set(json.loads(before)['rows'][0]['values']), {'BTC','ETH'})
                market_readings(now, {}, path, ranking_symbols={'BTC','ETH'})
                self.assertEqual(path.read_bytes(), before)
                # No registry evidence, no ranking enrollment. Price/volume
                # archive stays available without fabricating eligibility.
                other = Path(d, 'unknown.json')
                market_readings(now, {}, other)
                self.assertNotIn('provider_median30', json.loads(other.read_bytes())['rows'][0])
    def test_news_edition_surfaces_stable_security_releases_and_labels_market_reporting(self):
        now = datetime(2026, 12, 21, 3, tzinfo=timezone.utc)
        url = 'https://github.com/near/nearcore/releases/tag/2.15.3'
        release = dict(tag_name='2.15.3', html_url=url, published_at='2026-12-20T11:39:03Z',
                       body='SECURITY_UPGRADE: TRUE\nThis detail is not reproduced.')
        preview = dict(release, tag_name='2.15.4', html_url=url.replace('2.15.3', '2.15.4'), prerelease=True)
        feed = json.dumps([release, preview]).encode()
        def fetch(endpoint, _):
            return (feed if endpoint == PROJECT_FEEDS['NEAR'] else payload(endpoint), now.isoformat())
        report = refresh({}, now, fetch, editorial=MARKET_BRIEFINGS)
        stories = {row['url']: row for row in report['edition']}
        self.assertIn(url, stories)
        self.assertNotIn(preview['html_url'], stories)
        self.assertNotIn('not reproduced', str(stories[url]))
        self.assertEqual(report['publication']['confirmed_past_24h'], 1)
        self.assertEqual(stories['https://farside.co.uk/bitcoin-etf-flow-all-data/']['date_kind'], 'reported')
        self.assertEqual(on_publication({}, report, now)['priority_new_timed_past_72h'], 2)

    def test_curated_and_classified_sources_reach_the_bilingual_edition(self):
        now = datetime(2026, 12, 21, 2, tzinfo=timezone.utc)
        sec = (f'<table><tr><th>Date</th><th>Speaker/Division</th><th>Statement</th></tr>'
               f'<tr><td>12/18/26</td><td>Division of Corporation Finance</td><td>'
               f'<a href="{SEC_EQUINITI.removeprefix("https://www.sec.gov")}">No Action Letter - Equiniti</a></td>'
               f'<td>Source wording must not be republished</td></tr></table>').encode()
        rss = FEED.replace(b'digital assets notice', b'stablecoin ETF notice').replace(b'Fri, 04 Dec 2026', b'Sun, 20 Dec 2026')
        inputs = {SEC_CRYPTO: sec, SEC_NEWS: rss}
        report = refresh({}, now, lambda url, _: (inputs.get(url, payload(url)), now.isoformat()))
        stories = {story['url']: story for story in report['edition']}
        action = stories[SEC_EQUINITI]
        self.assertEqual(action['date'], '2026-12-18')
        self.assertIn('Equiniti', action['title'][0])
        self.assertNotIn('Source wording', json.dumps(action))
        self.assertEqual(stories['https://www.sec.gov/abc']['date'], '2026-12-20T14:00:00+00:00')
        self.assertEqual(report['publication']['confirmed_past_24h'], 1)

    def test_unverified_priority_delivery_survives_next_edition(self):
        story = dict(url='https://example.invalid/notice', date='2026-12-21T00:00:00Z', priority=True)
        current = {'edition': [story], 'checked_at': '2026-12-21T00:09:00Z'}
        with TemporaryDirectory() as directory:
            previous, pending = (Path(directory) / name for name in ('previous.json', 'pending.json'))
            prepare(previous, current, pending)
            previous.write_text(json.dumps(current))
            with patch('ci.news_timing.canonical_receipts', return_value={'/news/': True, '/en/news/': False}) as receipts, \
                 patch('ci.news_timing.sleep'), patch('ci.news_timing.notify_indexnow') as notify, patch('builtins.print'):
                verify(current, pending)
                self.assertEqual(receipts.call_count, 4)
                notify.assert_not_called()
            prepare(previous, current, pending)
            self.assertEqual(json.loads(pending.read_text()), [story])
            with patch('ci.news_timing.canonical_receipts', return_value={'/news/': True, '/en/news/': True}), \
                 patch('ci.news_timing.notify_indexnow') as notify, patch('builtins.print'):
                verify(current, pending)
                verify(current, pending)
                notify.assert_called_once_with(NEWS_PAGES)
            self.assertEqual(json.loads(pending.read_text()), [])

    def test_licensed_enforcement_retains_reporting_date_and_source_credit(self):
        now = datetime(2026, 12, 18, 13, tzinfo=timezone.utc)
        link = 'https://www.justice.gov/usao-sdny/pr/cash-app-operator-block-charged-violating-bank-secrecy-act'
        ledger = {'license': {'url': 'https://creativecommons.org/licenses/by/4.0/'},
                  'fields': ['date', 'agency', 'document'],
                  'rows': [['2026-12-17', 'DOJ', link], ['2026-12-19', 'DOJ', link],
                           ['2026-12-18', 'DOJ', 'https://example.invalid/announcement']]}
        def fetch(url, _):
            return (json.dumps(ledger).encode() if url == BITMINER_ENFORCEMENT else payload(url), now.isoformat())
        report = refresh({}, now, fetch)
        self.assertEqual(report['publication']['confirmed_past_24h'], 0)
        story, = report['edition']
        self.assertEqual((story['url'], story['date']), (link, '2026-12-17'))
        self.assertIn('Bitminer.io', story['publisher'][1])
        self.assertIn('964 million', story['change'][1])
        self.assertEqual(on_publication({}, report, now)['priority_new_date_only'], 1)

    def test_distinct_enforcement_cases_keep_specific_dates_context_and_credit(self):
        now = datetime(2026, 12, 24, 4, tzinfo=timezone.utc)
        plea = 'https://www.justice.gov/opa/pr/dual-israeli-and-russian-national-pleads-guilty-laundering-proceeds-nearly-3m-virtual'
        seizure = 'https://www.justice.gov/usao-dc/pr/scam-center-strike-force-announces-seizure-48-web-domains-used-ponzi-scheme-targeting'
        unknown = 'https://www.justice.gov/opa/pr/unreviewed-case'
        ledger = {'license': {'url': 'https://creativecommons.org/licenses/by/4.0/'},
                  'fields': ['date', 'agency', 'document'],
                  'rows': [['2026-12-22', 'DOJ', plea], ['2026-12-21', 'DOJ', seizure],
                           ['2026-12-20', 'DOJ', unknown]]}
        def fetch(url, _):
            return (json.dumps(ledger).encode() if url == BITMINER_ENFORCEMENT else payload(url), now.isoformat())
        report = refresh({}, now, fetch)
        stories = {row['url']: row for row in report['edition']}
        self.assertEqual(stories[plea]['date'], '2026-12-22')
        self.assertEqual(stories[seizure]['date'], '2026-12-21')
        for story in (stories[plea], stories[seizure]):
            self.assertEqual(story['publisher'], ['米司法省', 'U.S. Justice Department'])
            self.assertEqual(story['credit'], 'https://bitminer.io/ledger/enforcement/')
            self.assertEqual(story['symbols'], [])
            self.assertEqual(story['category'], 'regulation')
            self.assertTrue(story['priority'])
        self.assertIn('Nomad Bridge', stories[plea]['title'][0])
        self.assertIn('guilty plea', stories[plea]['change'][1])
        self.assertIn('2022', stories[plea]['change'][1])
        self.assertIn('48', stories[seizure]['title'][0])
        self.assertIn('48', stories[seizure]['change'][1])
        for field in ('title', 'change', 'why'):
            for lang in (0, 1):
                self.assertNotEqual(stories[plea][field][lang], stories[seizure][field][lang])
        self.assertFalse(stories[unknown]['priority'])

    def test_editorial_push_records_actual_refresh_without_changing_scheduled_receipt(self):
        now = datetime(2026, 12, 24, 4, tzinfo=timezone.utc)
        scheduled = dict(trigger='schedule', run_id='111', checked_at='2026-12-24T03:39:00+00:00')
        report = refresh({'last_scheduled': scheduled}, now, lambda url, _: (payload(url), now.isoformat()),
                         trigger='push', run_id='222')
        self.assertEqual(report['run']['trigger'], 'push')
        self.assertEqual(report['run']['run_id'], '222')
        self.assertEqual(report['last_scheduled'], scheduled)
        self.assertEqual(report['scheduled_history'], [scheduled])

    def test_speed_uses_first_verified_publication_and_excludes_date_only(self):
        now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        rows = [dict(url=str(i), date=stamp, priority=True) for i, stamp in enumerate(
            ('2026-12-21T11:00:00+00:00', '2026-12-21T10:59:00+00:00', '2026-12-21',
             '2026-12-21T11:30:00+00:00'))]
        result = on_publication({'edition': rows[-1:]}, {'edition': rows}, now)
        self.assertEqual(result, dict(priority_new_timed_past_72h=2, public_within_60m=1,
                                      slowest_minutes=61, priority_new_date_only=1))

    def test_strategy_submissions_preserve_acceptance_time_and_exclude_unrelated_filings(self):
        body = json.loads(ISSUER)
        body['filings']['recent'] = {
            'form': ['8-K', '8-K', '8-K'],
            'accessionNumber': ['0001193125-26-498519', '0001193125-26-495265', '0001193125-26-488929'],
            'items': ['8.01', '7.01,8.01', '7.01,8.01'],
            'acceptanceDateTime': ['2026-12-16T13:00:15.000Z', '2026-12-14T13:00:18.000Z', '2027-01-01T13:00:16Z'],
        }
        rows = strategy_filings(json.dumps(body), '2026-12-20T00:00:00Z')
        self.assertEqual(list(rows), [STRATEGY_PURCHASE])
        self.assertEqual(rows[STRATEGY_PURCHASE]['published_at'], '2026-12-14T13:00:18+00:00')
        self.assertIn('普通株', rows[STRATEGY_PURCHASE]['change'][0])
        body['filings']['recent']['items'].pop()
        with self.assertRaises(ValueError):
            strategy_filings(json.dumps(body), '2026-12-20T00:00:00Z')

    def test_ecb_normalizes_official_links_and_excludes_authored_items(self):
        domain, terms = BRIEF_FEEDS['ECB'][1], BRIEF_FEEDS['ECB'][-1]
        feed_link = ECB_DECISION.replace('europa.eu/', 'europa.eu//')
        stamp = 'Thu, 17 Dec 2026 14:15:00 +0100'
        def item(title, url):
            return f'<item><title>{title}</title><link>{url}</link><pubDate>{stamp}</pubDate></item>'
        items = item('Monetary policy decisions', feed_link) + item('Digital assets', f'https://{domain}/press/key/speech')
        rows = entries(f'<rss><channel>{items}</channel></rss>'.encode(), domain, terms,
                       '2026-12-17T13:20:00+00:00', feed='ECB')
        self.assertEqual(list(rows), [ECB_DECISION])
        self.assertEqual(rows[ECB_DECISION]['published_at'], '2026-12-17T13:15:00+00:00')
        self.assertIn('2.75%', rows[ECB_DECISION]['change'][0])

    def test_boj_uses_official_release_time_and_original_copy(self):
        old_link = BOJ_DECISION.replace('https:', 'http:')
        feed = f'''<rss><channel><item><title>金融市場調節方針の変更について</title>
        <link>{old_link}</link><pubDate>Fri, 18 Dec 2026 12:40:00 +0900</pubDate>
        <description>BoJ text excluded</description></item><item><title>当面の金融政策運営について</title>
        <link>http://www.boj.or.jp/about/release/sousaidouga.htm</link>
        <pubDate>Fri, 18 Dec 2026 16:50:00 +0900</pubDate></item></channel></rss>'''
        domain, terms = BRIEF_FEEDS['BOJ'][1], BRIEF_FEEDS['BOJ'][-1]
        rows = entries(feed.encode(), domain, terms, '2026-12-20T12:40:00+00:00', feed='BOJ')
        self.assertEqual(list(rows), [BOJ_DECISION])
        self.assertEqual(rows[BOJ_DECISION]['published_at'], '2026-12-18T03:40:00+00:00')
        self.assertIn('1.5%', rows[BOJ_DECISION]['change'][1])
        self.assertNotIn('description', rows[BOJ_DECISION])

    def test_uncurated_ecb_decision_uses_the_market_category(self):
        link = 'https://www.ecb.europa.eu/press/pr/date/2026/html/new-decision.html'
        feed = f'''<rss><channel><item><title>Monetary policy decisions</title><link>{link}</link>
        <pubDate>Thu, 17 Dec 2026 14:15:00 +0100</pubDate></item></channel></rss>'''
        domain, terms = BRIEF_FEEDS['ECB'][1], BRIEF_FEEDS['ECB'][-1]
        rows = entries(feed.encode(), domain, terms, '2026-12-17T13:20:00+00:00', feed='ECB')
        self.assertEqual(rows[link]['category'], 'market')

    def test_solana_proposal_uses_time_first_published_and_verified_repos(self):
        receipt = '2026-12-17T16:00:00+00:00'
        record = {'title': 'SIMD 0772: Post Quantum Consensus Safety', 'number': 772,
                  'html_url': SOL_FINALITY_PROPOSAL, 'created_at': '2026-12-16T22:08:09Z',
                  'updated_at': '2026-12-17T09:08:09Z', 'author_association': 'CONTRIBUTOR'}
        foreign = record | {'html_url': 'https://github.com/elsewhere/repo/pull/772'}
        row, = solana_proposals(json.dumps([record, foreign]), receipt).values()
        self.assertEqual(row['published_at'], '2026-12-16T22:08:09+00:00')
        self.assertFalse(row['technical_log'])
        self.assertIn('SIMD-0772', row['title_ja'])

    def test_new_feed_facts_use_publication_time_and_original_bilingual_copy(self):
        now = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)
        def fetch(url, _):
            if url in (SOLANA_NEWS, BASE_NEWS):
                link = SOL_UPDATE if url == SOLANA_NEWS else BASE_QUANTUM
                date = '15:35:00' if url == SOLANA_NEWS else '00:00:00'
                return (f'<rss><channel><item><title>Project post-quantum update</title>'
                        f'<link>{link}?utm_source=feed</link><pubDate>Thu, 17 Dec 2026 {date} GMT</pubDate>'
                        f'<description>Publisher text</description></item></channel></rss>').encode(), now.isoformat()
            return payload(url), now.isoformat()

        report = refresh({}, now, fetch, names={'SOL': 'ソラナ'})
        row, = report['sources']['SOL-BLOG']['items']
        self.assertEqual(row['url'], SOL_UPDATE)
        self.assertEqual(row['published_at'], '2026-12-17T15:35:00+00:00')
        self.assertEqual(row['retrieved_at'], now.isoformat())
        self.assertIn('2027年2月', row['title_ja'])
        self.assertIn('February 2027', row['title'])
        self.assertNotIn('description', row)
        self.assertEqual(report['sources']['BASE-BLOG']['items'][0]['date_kind'], 'date')
        self.assertEqual(report['news_health']['retrieved_within_two_hours'], 1)
        self.assertEqual(report['news_health']['publication_basis'],
                         dict(confirmed_24h=1, date_only_today_or_yesterday=1, unavailable_editorial=[]))

    def test_sesc_filters_unrelated_recommendations(self):
        link = 'https://www.fsa.go.jp/sesc/news/c_2026/2026/20261218-1.html'
        headline = '暗号資産に関する勧告'
        feed = f'''<rss><channel><item><title>{headline}</title><link>{link}</link>
        <pubDate>Fri, 18 Dec 2026 15:30:00 JST</pubDate></item>
        <item><title>暗号資産の記事</title><link>https://www.fsa.go.jp/sesc/news/index.html</link>
        <pubDate>Fri, 18 Dec 2026 15:30:00 JST</pubDate></item></channel></rss>'''
        domain, terms = BRIEF_FEEDS['SESC'][1], BRIEF_FEEDS['SESC'][-1]
        rows = entries(feed.encode(), domain, terms, '2026-12-18T06:35:00+00:00', feed='SESC')
        self.assertEqual(list(rows), [link])
        self.assertEqual(rows[link]['published_at'], '2026-12-18T06:30:00+00:00')
        self.assertNotEqual(rows[link]['title_ja'], headline)
        self.assertIn('recommended action', rows[link]['why'][1])

    def test_post_rank_is_retail_wide_and_expired_values_drop_out(self):
        when = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        quote = dict(time=(when - timedelta(minutes=15)).isoformat(), retrieved_at=when.isoformat(),
                     source_url=MARKET_TICKERS, change_24h=.07, name='aelf')
        table = dict(ELF=quote, BTC=quote | {'change_24h':.04}, SOL=quote | {'change_24h':.02},
                     XRP=quote | {'change_24h':.10, 'time':(when - timedelta(hours=2)).isoformat()},
                     TEST=quote | {'change_24h':.30})
        origin = 'https://crypto-intelligence.pages.dev'
        result = top3_posts(dict(table=table, volume={}), {'ELF','BTC','SOL','XRP'}, {'ELF':'aelf'}, {}, when, origin)
        self.assertEqual([(r['rank'],r['symbol']) for r in result['items']], [(1,'ELF'),(2,'BTC'),(3,'SOL')])
        first = result['items'][0]
        self.assertIn('/assets/elf/?utm_source=x&', first['post']['ja'])
        self.assertIn('ELF +7.00%', first['post']['en'])
        self.assertIn('107.00', first['graph']['svg'])
        self.assertIsNone(first['turnover'])
        self.assertIsNone(first['official_news'])
        with TemporaryDirectory() as folder:
            meta = save_top3_image(Path(folder), result)
            picture = Path(folder, Path(meta['path']).name)
            self.assertEqual(sha256(picture.read_bytes()).hexdigest(), meta['sha256'])
            self.assertLessEqual(meta['bytes'], POST_ART_LIMIT)
            self.assertEqual(meta['expires_at'], first['expires_at'])
            self.assertEqual(meta['observation_ids'], [row['observation_id'] for row in result['items']])
            with Image.open(picture) as image:
                self.assertEqual((image.format, image.size), ('PNG', (1200, 630)))
        later = top3_posts(dict(table=table, volume={}), {'ELF'}, {}, {}, when + timedelta(hours=1), origin)
        self.assertEqual(later['items'], [])
        self.assertEqual(later['fallback']['field'], 'spike_study')

    def test_hourly_post_material_excludes_stale_and_unverified_prices(self):
        now = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        quote = dict(time=(now - timedelta(minutes=10)).isoformat(), retrieved_at=now.isoformat(),
                     source_url=MARKET_TICKERS, change_24h=-.02)
        table = dict(BTC=quote, ETH=quote | {'time':(now - timedelta(hours=1)).isoformat()},
                     XRP=quote | {'retrieved_at':(now + timedelta(minutes=1)).isoformat()},
                     SOL=quote | {'source_url':'https://example.invalid/'})
        material = hourly_post_material(table, now, 'https://crypto-intelligence.pages.dev')
        self.assertEqual(material['time_slots_jst'], ('06:00', '12:00', '21:00'))
        self.assertEqual(material['fallback']['field'], 'spike_study')
        item, = material['items']
        self.assertEqual(item['symbol'], 'BTC')
        self.assertEqual(item['expires_at'], '2026-12-12T03:50:00+00:00')
        self.assertIn('11:50 JST', item['summary']['ja'])
        self.assertIn('-2.00%', item['summary']['en'])
        self.assertIn('/en/assets/btc/?utm_source=x&', item['share_urls']['x']['en'])

    def test_newsletter_uses_publication_and_excludes_podcasts(self):
        feed = b'''<feed xmlns="http://www.w3.org/2005/Atom">
        <entry><title>Bitcoin Optech Newsletter #435</title>
        <link rel="alternate" href="https://bitcoinops.org/en/newsletters/2026/12/11/"/>
        <published>2026-12-11T00:00:00Z</published><updated>2026-12-14T00:00:00Z</updated></entry>
        <entry><title>Bitcoin Optech Newsletter #434 Recap Podcast</title>
        <link rel="alternate" href="https://bitcoinops.org/en/podcast/2026/12/08/"/>
        <published>2026-12-08T00:00:00Z</published></entry></feed>'''
        article, = optech_newsletters(feed, '2026-12-14T01:00:00+00:00').values()
        self.assertEqual(article['published_at'], '2026-12-11T00:00:00+00:00')
        self.assertEqual(article['date_kind'], 'date')
        self.assertIn('signature', article['change'][1])
        now = datetime(2026, 12, 14, 1, tzinfo=timezone.utc)
        fetch = lambda url, _: (feed if url == OPTECH_NEWS else payload(url), now.isoformat())
        first = refresh({}, now, fetch)
        rerun = refresh(first, now, fetch)
        self.assertEqual(rerun['sources']['OPTECH']['items'], [article])

    def test_meeting_agenda_counts_first_publication_only(self):
        body = b'''[{"html_url":"https://github.com/ethereum/pm/issues/2347",
          "author_association":"MEMBER","title":"RPC Standards #40, December 14, 2026",
          "created_at":"2026-12-13T18:52:59Z","updated_at":"2026-12-14T15:00:00Z"},
          {"html_url":"https://github.com/ethereum/pm/issues/3500","author_association":"NONE",
           "title":"RPC Standards #99","created_at":"2026-12-13T18:52:59Z"}]'''
        agenda, = ethereum_meetings(body, '2026-12-14T01:00:00+00:00').values()
        self.assertEqual(agenda['published_at'], '2026-12-13T18:52:59+00:00')
        self.assertFalse(agenda['technical_log'])
        self.assertIn('gas limits', agenda['change'][1])

    def test_freshness_checks_publication_separately_from_retrieval(self):
        now = datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)
        first = refresh({}, now, lambda url, _: (payload(url), now.isoformat()))
        latest = first['sources']['SEC']['latest_published_at']
        self.assertEqual(first['publication'], dict(newest_at=latest, confirmed_past_24h=1))
        counts = first['news_health']['source_breakdown']
        self.assertEqual(counts['all_feeds']['retrieved'], counts['editorial_feeds']['retrieved'] + counts['project_release_feeds']['retrieved'])
        self.assertEqual(counts['all_feeds']['expected'], len(URLS))
        later = now + timedelta(days=2)
        changed = FEED.replace(b'Fri, 04 Dec 2026', b'Sun, 06 Dec 2026')
        second = refresh(first, later, lambda url, _: (changed if url == SEC_NEWS else payload(url), later.isoformat()))
        self.assertEqual(second['sources']['SEC']['last_success'], later.isoformat())
        self.assertEqual(second['publication'], dict(newest_at=latest, confirmed_past_24h=0))

    def test_federal_register_does_not_invent_publication_time(self):
        now = datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)
        doc = {'title': 'Approval for payment stablecoins', 'type': 'Proposed Rule', 'publication_date': '2026-12-04',
               'html_url': 'https://www.federalregister.gov/documents/2026/12/04/2026-123/stablecoins'}
        body = json.dumps({'results': [doc, dict(doc, title='Aircraft safety')]})
        report = refresh({}, now, lambda url, _: (body if url == FEDERAL_REGISTER_CRYPTO else payload(url), now.isoformat()))
        item, = report['sources']['FEDERAL-REGISTER']['items']
        self.assertEqual(item['date_kind'], 'date')
        self.assertIn('Proposed rule', item['title'])
        self.assertEqual(report['publication']['confirmed_past_24h'], 1)

    def test_stale_sources_retain_first_receipt_and_visible_failure(self):
        when = datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)

        def fetch(url, ttl):
            self.assertIn(url, URLS.values())
            return payload(url), when.isoformat()

        first = refresh({}, when, fetch)
        self.assertEqual(len(first['sources']['SEC']['items']), 1)
        self.assertEqual(first['sources']['SEC']['items'][0]['published_at'], '2026-12-04T14:00:00+00:00')

        def interrupted(url, ttl):
            if url == SEC_NEWS:
                raise URLError('temporarily unavailable')
            return fetch(url, ttl)

        second = refresh(first, when.replace(hour=15), interrupted)
        self.assertEqual(second['sources']['SEC']['status'], 'unavailable')
        self.assertEqual(second['sources']['SEC']['items'], first['sources']['SEC']['items'])
        self.assertEqual(second['sources']['SEC']['last_success'], when.isoformat())
        self.assertNotEqual(second['checked_at'], second['sources']['SEC']['last_success'])

    def test_manual_refresh_cannot_replace_scheduled_receipt(self):
        when = datetime(2026, 12, 4, 14, 41, tzinfo=timezone.utc)
        def fetch(url, _ttl):
            return payload(url), when.isoformat()
        scheduled = refresh({}, when, fetch, trigger='schedule', run_id='914')
        manual = refresh(scheduled, when.replace(hour=15), fetch, trigger='workflow_dispatch', run_id='917')
        self.assertEqual(manual['last_scheduled']['run_id'], '914')
        self.assertEqual(manual['run']['run_id'], '917')
        self.assertEqual(scheduled['last_scheduled']['retrieved'], list(URLS))
        self.assertEqual(manual['scheduled_history'], [scheduled['run']])
        second = refresh(manual, when.replace(hour=16), fetch, trigger='schedule', run_id='919')
        self.assertEqual([run['run_id'] for run in second['scheduled_history']], ['914', '919'])
        self.assertEqual(item_key('https://www.cftc.gov/release/?utm_source=index&edition=2#content'),
                         'https://www.cftc.gov/release?edition=2')

    def test_company_and_exchange_publish_only_factual_metadata_and_original_text(self):
        when = '2026-12-10T22:00:00+00:00'
        filing, = strategy_filings(ISSUER, when).values()
        self.assertEqual(filing['published_at'], '2026-12-07T13:00:16+00:00')
        self.assertIn('bitcoin purchases', filing['title'])
        feed = '''<rss><channel><item><title>特別な文章（ETH）の送付を一時停止</title>
        <link>https://coin.z.com/jp/news/2026/12/1/</link><pubDate>10 Dec 2026 03:01:00 +0000</pubDate>
        <description>本文</description></item></channel></rss>'''
        article, = entries(feed, 'coin.z.com', re.compile(r'\S'), when, feed='GMO').values()
        self.assertEqual(article['symbols'], ['ETH'])
        self.assertEqual(article['category'], 'service')
        self.assertNotIn('特別な文章', str(article))
        self.assertNotIn('本文', str(article))
        self.assertEqual(len({feed['source'] for feed in catalog()}), len(URLS))

class ReviewedNewsTests(unittest.TestCase):
    def test_exact_source_identity_and_publication_receipt(self):
        from ci.reviewed_news import REVIEWED, reviewed_source_row, editorial_health
        article=REVIEWED['articles'][0]
        row={'url':article['url'],'published_at':article['date'],'retrieved_at':article['first_retrieved_at']}
        self.assertEqual(reviewed_source_row('OTHER',row),row)
        self.assertEqual(reviewed_source_row(article['feed'],dict(row,published_at='2026-12-26T07:05:44+00:00')),dict(row,published_at='2026-12-26T07:05:44+00:00'))
        reviewed=reviewed_source_row(article['feed'],row)
        self.assertEqual(reviewed['published_at'],row['published_at'])
        self.assertEqual(reviewed['retrieved_at'],row['retrieved_at'])
        self.assertEqual(reviewed['reviewed_at'],article['reviewed_at'])
        now=datetime.fromisoformat('2026-12-27T06:45:00+00:00')
        self.assertEqual(editorial_health({'x':{'items':[row]}},[],now)['unreviewed_timed_candidates_72h'],1)
        self.assertEqual(editorial_health({'x':{'items':[reviewed]}},[],now)['unreviewed_timed_candidates_72h'],0)


class IndependentEditorialTests(unittest.TestCase):
    def test_genuine_dates_and_independent_receipts_converge_into_normal_edition(self):
        from ci.reviewed_news import REVIEWED, independent_edition, editorial_health, editorial_facts
        from ci.official_news import news_edition
        from copy import deepcopy
        now=datetime.fromisoformat(REVIEWED['reviewed_at'])
        articles=independent_edition(now)
        self.assertEqual(len(articles),3)
        self.assertEqual({row['date'] for row in articles},{'2026-12-25','2026-12-26'})
        self.assertTrue(all(row['date_kind']=='date' and row['independent_review'] and row['first_retrieved_at']<=row['reviewed_at'] for row in articles))
        self.assertTrue(all('feed' not in row for row in articles))
        # The original publisher/source and exact date survive the scheduled merge.
        result=news_edition({},now)
        independently=[row for row in result if row.get('independent_review')]
        self.assertEqual(len(independently),3)
        self.assertEqual({r['url']:r for r in independently},{r['url']:r for r in articles})
        self.assertEqual(len({r['url'] for r in result}),len(result))
        status=editorial_health({'A':{'status':'observed'},'B':{'status':'unavailable'}},result,now,{'A'})
        self.assertEqual((status['source_observed'],status['source_expected'],status['editorial_source_observed'],status['editorial_source_expected']),(1,2,0,1))
        self.assertEqual(status['independently_reviewed_articles'],3)
        self.assertEqual(status['latest_editorial_publication'],'2026-12-26')
        self.assertEqual(status['latest_independent_review'],REVIEWED['reviewed_at'])
        self.assertEqual(status['unreviewed_timed_candidates_72h'],0)
        facts={r['url']:r for r in editorial_facts(now) if r.get('independent_review')}
        self.assertEqual(len(facts),3)
        self.assertTrue(all(r['date']==facts[r['url']]['published_at'][:10] and facts[r['url']]['date_kind']=='date' for r in articles))
        self.assertEqual(independent_edition(now-timedelta(minutes=1)),[])
        bad=deepcopy(REVIEWED)
        for row in bad['articles']:
            if row.get('independent_review'):row['url']='https://user:pass@example.com/'
        self.assertEqual(independent_edition(now,bad),[])
        bad=deepcopy(REVIEWED)
        for row in bad['articles']:
            if row.get('independent_review'):row['first_retrieved_at']='2026-12-28T00:00:00+00:00'
        self.assertEqual(independent_edition(now,bad),[])
