import tempfile
import unittest
from pathlib import Path
from ci.asset_pages import write_pages


class MigrationGuideTests(unittest.TestCase):
    def test_static_bilingual_status_and_sources(self):
        registry = {'operators': [{'id':'fixture','name':'Test operator','assets':{'LSK':'リスク','ZIL':'ジリカ'}}], 'venue_notices':[]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, _, modified = write_pages(root, 'https://crypto-intelligence.pages.dev', True, registry)
            for lang in ('','en/'):
                for slug,source,number in [('lsk','https://lisk.com/lsk-token/disclosure/','294,770,639.12'),('zil','https://www.zilliqa.com/migration.html','2026-12-27')]:
                    route = f'/{lang}assets/{slug}/'
                    html = (root / route.lstrip('/') / 'index.html').read_text()
                    self.assertIn('id="migration-status"',html)
                    self.assertIn(source,html)
                    self.assertIn(number,html)
                    self.assertEqual(modified[route],'2026-12-27')
                    self.assertNotIn('https://dev.zilliqa.com/',html)
                    self.assertNotIn('https://docs.lisk.com/',html)
                    self.assertNotIn('claim contract',html)
                    self.assertIn('planned' if lang else '予定',html)
