import tempfile
import shutil
import subprocess
import unittest
from pathlib import Path

from ci.explainer_guides import GUIDE_ROUTES, PATHS, SLUGS, crosslinks, write_explainers
from ci.seo_audit import Page

ORIGIN = 'https://crypto-intelligence.pages.dev'


class ExplainerGuideTests(unittest.TestCase):
    def test_expected_hreflang_and_context(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(set(write_explainers(root, ORIGIN, True, True)), GUIDE_ROUTES)
            for slug in SLUGS:
                paths = PATHS[slug]
                for lang, route in paths.items():
                    source = (root / route.lstrip('/') / 'index.html').read_text()
                    page = Page(source)
                    self.assertEqual(page.language, lang)
                    self.assertEqual(page.canonical, [ORIGIN + route])
                    self.assertEqual(page.alternates['ja'], ORIGIN + paths['ja'])
                    self.assertEqual(page.alternates['en'], ORIGIN + paths['en'])
                    self.assertEqual(len(page.h1), 1)
                    self.assertNotIn('noindex', source)
                    self.assertTrue(any(other_slug in link for link in page.links
                                        for other_slug in SLUGS if other_slug != slug))
                    if slug == SLUGS[1]:
                        self.assertIn(str((102 * 2 + 104 * 3) / 5), source)
                    if slug == SLUGS[2]:
                        self.assertIn('japan-crypto-listings/#spot-modes', source)
                        self.assertIn('1,099.50', source)
                        self.assertIn('1,298.50', source)
                        self.assertIn('599.55', source)
                        self.assertIn('400.45', source)
                        self.assertIn('/quote-cost.mjs', source)
                        self.assertEqual(source.count('data-cost-field='), 8)
                        self.assertIn('coin.z.com/jp/corp/guide/fees/', source)
                        self.assertIn('bitflyer.com/ja-jp/s/commission', source)

    @unittest.skipUnless(shutil.which('node'), 'Node is required to test the client-side calculator')
    def test_client_round_trip_calculations(self):
        subprocess.run(['node', 'tests/quote-cost.mjs'], check=True)

    def test_preview_and_optional_listings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_explainers(root, ORIGIN, False, False)
            source = (root / 'guides/japan-crypto-spot-check/index.html').read_text()
            self.assertIn('noindex,nofollow', source)
            self.assertNotIn('japan-crypto-listings/', source)
            self.assertIn('https://www.fsa.go.jp/', source)
        self.assertIn('href="/en/guides/', crosslinks('en', (0, 2)))


if __name__ == '__main__':
    unittest.main()
