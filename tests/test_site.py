import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci.site import metadata


class Metadata(unittest.TestCase):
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
