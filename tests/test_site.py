import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci.site import metadata


class Metadata(unittest.TestCase):
    def test_web_analytics_is_opt_in_and_disclosed(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_PUBLIC_BUILD': '1',
            'CI_CF_WEB_ANALYTICS_TOKEN': 'a' * 32, 'CI_ADSENSE_PUBLISHER': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('https://static.cloudflareinsights.com/beacon.min.js', page)
            self.assertIn('https://cloudflareinsights.com/cdn-cgi/rum', page)
            self.assertIn('Cloudflare Web Analytics', (output / 'en/privacy/index.html').read_text())
            self.assertNotIn('pagead2', page)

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
            self.assertIn('id="research-policy"', (output / 'en/terms/index.html').read_text())
            self.assertNotIn('noindex', english)
            self.assertIn('href="/en/assets/btc/"', (output / 'en/assets/index.html').read_text())
            self.assertIn('https://project.pages.dev/en/assets/l-btc/', (output / 'sitemap.xml').read_text())
            self.assertIn('Sitemap: https://project.pages.dev/sitemap.xml', (output / 'robots.txt').read_text())

    def test_english_route_does_not_remove_noindex_or_load_ads(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            with patch.dict('os.environ', {'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_ADSENSE_PUBLISHER': ''}):
                metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('<html lang="en">', page)
            self.assertIn('src="/app.mjs"', page)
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
