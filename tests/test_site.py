import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci.answers import quantum_comparison
from ci.market_topics import QUANTUM
from ci.policy import RESEARCH_CORRECTIONS
from ci.search_pages import japan_listing_report, price_move_report, write_news_pages
from ci.sources import MARKET_TICKERS
from ci.site import PRODUCTION_ORIGIN, SITEMAP_MIRROR, SITEMAP_XML_MIRROR, metadata, price_fallback, write_quantum_pages


class Metadata(unittest.TestCase):
    def test_saved_price_fallback_has_dated_eligible_provider_quotes_only(self):
        quote = dict(value=12345678.9, time='2026-12-22T06:00:00+00:00', source_url=MARKET_TICKERS)
        eligibility = dict(state='spot_modes_listed', modes=['dealer'], retail_account_source_url='https://example.invalid/')
        market = dict(registry={'venue_notices': [dict(eligibility, symbol=symbol)
                                                for symbol in ('BTC', 'XRP', 'SOL')]},
                      latest_tickers=dict(BTC=quote, ETH=quote,
                                         XRP=dict(quote, source_url='https://example.invalid/'),
                                         SOL=dict(quote, value=float('nan'))))
        for language, path, stamp in (('ja', '/assets/btc/', '2026-12-22 15:00 JST'),
                                      ('en', '/en/assets/btc/', '2026-12-22 06:00 UTC')):
            result = price_fallback(market, language, ['btc', 'eth', 'xrp', 'sol'])
            self.assertIn('<noscript>', result)
            self.assertIn(path, result)
            self.assertIn('¥12,345,700', result)
            self.assertIn(stamp, result)
            self.assertNotIn('>ETH<', result)
            self.assertNotIn('>XRP<', result)
            self.assertNotIn('>SOL<', result)
        self.assertEqual(price_fallback(market, 'ja', ['xrp']), '')

    def test_news_pages_render_dated_original_sources_in_both_languages(self):
        release = dict(url='https://example.invalid/news', published_at='2026-12-19T12:00:00Z',
                       title=['新しい公式発表', 'A new official announcement'],
                       change=['確認した内容', 'What changed'], why=['影響の説明', 'Why it matters'])
        market = dict(built_at='2026-12-20T00:00:00Z',
                      news=dict(items=[release, dict(release, url='https://example.invalid/old',
                                                     published_at='2026-11-01')]))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_news_pages(output, PRODUCTION_ORIGIN, True, market, {})
            ja = (output / 'news/index.html').read_text()
            en = (output / 'en/news/index.html').read_text()
            self.assertIn('確認した内容', ja)
            self.assertIn('Why it matters', en)
            self.assertIn('https://example.invalid/news', en)
            self.assertNotIn('https://example.invalid/old', en)
            self.assertIn('"CollectionPage"', en)

    def test_only_production_robots_advertises_the_independent_sitemap(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1',
            'CI_ADSENSE_PUBLISHER': '', 'CI_ADSENSE_GUIDE_SLOT': '', 'CI_CF_WEB_ANALYTICS_TOKEN': ''
        }):
            output = Path(directory)
            home = Path('web/index.html').read_bytes()
            (output / 'index.html').write_bytes(home)
            metadata(output)
            self.assertIn(f'Sitemap: {PRODUCTION_ORIGIN}/sitemap-index.xml\n', (output / 'robots.txt').read_text())
            self.assertIn(f'Sitemap: {SITEMAP_XML_MIRROR}\n', (output / 'robots.txt').read_text())
            self.assertIn(f'Sitemap: {SITEMAP_MIRROR}\n', (output / 'robots.txt').read_text())
            (output / 'index.html').write_bytes(home)
            with patch.dict('os.environ', {'CI_PUBLIC_BUILD':'0'}):
                metadata(output)
            self.assertEqual((output / 'robots.txt').read_text(), 'User-agent: *\nDisallow: /\n')

    def test_search_reports_distinguish_missing_spot_evidence_and_price_event_rates(self):
        registry = {
            'operators': [{'id': 'operator', 'name': 'Example', 'assets': {'BTC': 'Bitcoin', 'ETH': 'Ether'}}],
            'source_url': 'https://example.com/register',
            'retail_evidence': {'by_operator': {'operator': 1}, 'documented_symbols': 1,
                                'documented_reported_pairs': 1, 'reported_pairs': 2},
            'venue_notices': [{'symbol': 'BTC', 'operator_id': 'operator', 'modes': ['dealer'],
                               'reviewed_at': '2026-12-03', 'retail_account_reviewed_at': '2026-12-04',
                               'retail_account_source_url': 'https://example.com/account'}],
        }
        listing = japan_listing_report(registry, ['btc', 'eth'], 'en')
        self.assertIn('/en/assets/btc/#spot-access">BTC</a></th><td>1</td><td>Dealer', listing)
        self.assertIn('/en/assets/eth/#spot-access">ETH</a></th><td>—</td><td>—', listing)
        groups = {'matched': {'count': 5, 'tails': {10: {'up': {'hits': 2}}, 20: {'down': {'hits': 1}}}},
                  'comparison': {'count': 0, 'tails': {}}}
        signals = {'rules': {'CI-S01': ('出来高急増', 'Volume surge')}, 'spike_research': {
            'replication': {'eligible_pattern_windows': 0, 'compared_tails': 1, 'replicated_tails': 0},
            'split': 1782864000, 'cutoff': 1797533092, 'minimum_per_group_per_period': 10,
            'patterns': [{'rules': ['CI-S01'], 'horizons': [{'hours': 168, 'early': groups, 'late': groups}]}],
        }}
        report = price_move_report({'signals': signals}, 'en')
        self.assertIn('<th scope="row">Volume surge</th><td>2/5 · —</td><td>1/5 · —</td>', report)
        self.assertIn('data-replicated="0"', report)

    def test_web_analytics_is_opt_in_and_disclosed(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_PUBLIC_BUILD': '1',
            'CI_CF_WEB_ANALYTICS_TOKEN': 'a' * 32, 'CI_ADSENSE_PUBLISHER': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('data-en="Japan crypto markets">Japan crypto markets</h1>', page)
            self.assertIn('https://static.cloudflareinsights.com/beacon.min.js', page)
            self.assertIn('https://cloudflareinsights.com/cdn-cgi/rum', page)
            self.assertIn('Cloudflare Web Analytics', (output / 'en/privacy/index.html').read_text())
            self.assertNotIn('pagead2', page)

    def test_adsense_verification_matches_ads_txt_without_loading_ads(self):
        registry = {'operators': [{'id': 'example', 'name': 'Example', 'assets': {'BTC': 'Bitcoin'}}],
                    'venue_notices': []}
        publisher = 'pub-1234567890123456'
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': publisher,
            'CI_ADSENSE_GUIDE_SLOT': '', 'CI_CF_WEB_ANALYTICS_TOKEN': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output, registry)
            for route in ('index.html', 'en/index.html', 'assets/btc/index.html', 'en/assets/btc/index.html'):
                page = (output / route).read_text()
                self.assertEqual(page.count(f'name="google-adsense-account" content="ca-{publisher}"'), 1)
                self.assertNotIn('adsbygoogle', page)
            self.assertEqual((output / 'ads.txt').read_text(), f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n')

    def test_adsense_home_routes_require_ready_site_and_published_cmp(self):
        settings = {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1',
            'CI_ADSENSE_PUBLISHER': 'pub-1234567890123456', 'CI_ADSENSE_HOME_SLOT': '1234567890',
            'CI_ADSENSE_SITE_READY': '1', 'CI_ADSENSE_REGIONS': 'jp-europe',
        }
        base_routes = json.loads(Path('web/_routes.json').read_bytes())['include']
        for cmp_is_published, routes in [('0', base_routes), ('1', [*base_routes, '/', '/en/'])]:
            with self.subTest(cmp_is_published=cmp_is_published), tempfile.TemporaryDirectory() as directory, patch.dict(
                'os.environ', settings | {'CI_ADSENSE_CMP_PUBLISHED': cmp_is_published}
            ):
                output = Path(directory)
                for file in ('index.html', '_routes.json'):
                    (output / file).write_bytes(Path('web', file).read_bytes())
                metadata(output)
                self.assertEqual(json.loads((output / '_routes.json').read_bytes())['include'], routes)
                self.assertNotIn('adsbygoogle.js', (output / 'index.html').read_text())
                self.assertEqual('policies.google.com/technologies/partner-sites' in
                                 (output / 'en/privacy/index.html').read_text(), cmp_is_published == '1')

    def test_static_guides_are_bilingual_and_linked_from_index_and_sitemap(self):
        registry = {'operators': [{'id':'example', 'name':'Example', 'assets': {'BTC': 'ビットコイン', 'L-BTC': 'リキッドビットコイン'}}],
                    'venue_notices': [{'symbol':'BTC', 'operator_id':'example', 'source_url':'https://example.invalid/spot',
                                       'retail_account_source_url':'https://example.invalid/eligibility'}]}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            with patch.dict('os.environ', {'CI_SITE_ORIGIN': 'https://project.pages.dev',
                                           'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': ''}):
                slugs = metadata(output, registry)
            self.assertEqual(slugs, ['btc', 'l-btc'])
            japanese = (output / 'assets/btc/index.html').read_text()
            english = (output / 'en/assets/btc/index.html').read_text()
            self.assertIn('2008年の論文', japanese)
            self.assertIn('A 2008 paper', english)
            self.assertIn('https://bitcoin.org/bitcoin.pdf', english)
            self.assertIn('https://example.invalid/spot', japanese)
            self.assertIn('Official disclosures for individual access in Japan', english)
            self.assertIn('hreflang="ja" href="https://project.pages.dev/assets/btc/"', english)
            self.assertIn('<link rel="canonical" href="https://project.pages.dev/en/assets/btc/">', english)
            self.assertIn('"@type": "BreadcrumbList"', english)
            for terms_page, disclosure in (
                ('terms/index.html', '独立査読は実施していません'),
                ('en/terms/index.html', 'has not been independently peer reviewed'),
            ):
                terms = (output / terms_page).read_text()
                self.assertIn('id="research-policy"', terms)
                self.assertIn('id="research-corrections"', terms)
                self.assertIn(disclosure, terms)
                self.assertIn(f'href="{RESEARCH_CORRECTIONS}"', terms)
            self.assertNotIn('noindex', english)
            self.assertIn('href="/en/assets/btc/"', (output / 'en/assets/index.html').read_text())
            self.assertIn('https://project.pages.dev/en/assets/l-btc/', (output / 'sitemap.xml').read_text())
            self.assertIn('Sitemap: https://project.pages.dev/sitemap-index.xml', (output / 'robots.txt').read_text())
            self.assertNotIn(SITEMAP_MIRROR, (output / 'robots.txt').read_text())
            self.assertNotIn(SITEMAP_XML_MIRROR, (output / 'robots.txt').read_text())

    def test_quantum_comparison_links_to_evidence_and_corrections_in_each_language(self):
        market = {'news': {'topics': [QUANTUM]}}
        for language, base in (('ja', '/'), ('en', '/en/')):
            with self.subTest(language=language):
                summary = quantum_comparison(market, language)
                self.assertIn(f'href="{base}quantum-readiness/#quantum-evidence"', summary)
                self.assertNotIn('NIST IR 8547', summary)
                self.assertNotIn('datetime="2026-12-05"', summary)
                comparison = quantum_comparison(market, language, as_table=True)
                self.assertIn(f'href="{base}terms/#research-policy"', comparison)
                self.assertIn(f'href="{RESEARCH_CORRECTIONS}"', comparison)
                for row in QUANTUM['rows']:
                    self.assertIn(f'href="{row["url"]}"', comparison)
                self.assertIn('href="https://ethereum.org/roadmap/security/quantum-resistance/"', comparison)
                self.assertIn('<time datetime="2026-12-05">', comparison)
                self.assertIn(f'href="{base}#about/monitoring"', comparison)

    def test_quantum_topic_has_language_alternates_and_citable_rows(self):
        market = {'news': {'topics': [QUANTUM]}}
        domain = 'https://project.pages.dev'
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            paths = write_quantum_pages(output, domain, True, market)
            self.assertEqual(paths, ['/quantum-readiness/', '/en/quantum-readiness/'])
            for path, alternate in zip(paths, reversed(paths)):
                page = (output / path.strip('/') / 'index.html').read_text()
                self.assertIn(f'rel="canonical" href="{domain}{path}"', page)
                self.assertIn(f'href="{domain}{alternate}"', page)
                self.assertIn('<table class="quantum-table">', page)
                self.assertNotIn('noindex', page)
                for row in QUANTUM['rows']:
                    self.assertIn(f'id="{row["symbol"].lower()}"', page)
                    self.assertIn(f'href="{row["url"]}"', page)
                    for key in ('priority_url', 'engineering_url'):
                        if key in row:
                            self.assertIn(f'href="{row[key]}"', page)

    def test_english_route_does_not_remove_noindex_or_load_ads(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            with patch.dict('os.environ', {'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_ADSENSE_PUBLISHER': ''}):
                metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('<html lang="en">', page)
            self.assertIn('src="/home-opening.mjs"', page)
            self.assertIn('content="noindex,nofollow"', page)
            self.assertIn('https://project.pages.dev/en/', (output / 'sitemap.xml').read_text())
            self.assertNotIn('pagead2', page)
            self.assertIn('<html lang="en">', (output / 'en/privacy/index.html').read_text())
            self.assertIn('https://project.pages.dev/en/terms/', (output / 'sitemap.xml').read_text())
            self.assertNotIn('google.com, pub-', (output / 'ads.txt').read_text())

    def test_core_and_plain_text_sitemaps_are_subsets_and_alternatives(self):
        from xml.etree import ElementTree

        domain = 'https://project.pages.dev'
        registry = {'operators': [{'id':'example', 'name':'Example', 'assets': {'BTC': 'ビットコイン', 'L-BTC': 'リキッドビットコイン'}}]}
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': domain, 'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output, registry)
            def urls(name):
                return {loc.text for loc in ElementTree.parse(output / name).findall('.//{*}loc')}
            full = urls('sitemap.xml')
            self.assertEqual(full, set((output / 'sitemap.txt').read_text().splitlines()))
            core = urls('sitemap-core.xml')
            self.assertLess(core, full)
            self.assertIn(domain + '/en/assets/btc/', core)
            self.assertNotIn(domain + '/en/assets/l-btc/', core)
            children = ('sitemap-pages.xml', 'sitemap-assets-ja.xml', 'sitemap-assets-en.xml')
            self.assertEqual(urls('sitemap-index.xml'), {f'{domain}/{child}' for child in children})
            groups = [urls(child) for child in children]
            self.assertEqual(set.union(*groups), full)
            self.assertEqual(sum(map(len, groups)), len(full))
            self.assertEqual(groups[1], {domain + '/assets/btc/', domain + '/assets/l-btc/'})
            self.assertEqual(groups[2], {domain + '/en/assets/btc/', domain + '/en/assets/l-btc/'})
            self.assertIn('href="/en/assets/l-btc/">Next asset L-BTC', (output / 'en/assets/btc/index.html').read_text())
