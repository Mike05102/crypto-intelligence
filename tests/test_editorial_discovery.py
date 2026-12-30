import unittest
from ci.editorial_discovery import new_paths

def g(*paths, commit='a'*40):
    return dict(date='2026-12-30',source_commit=commit,reason='Verified substantive update.',paths=list(paths))

def m(*groups):
    return dict(version=1,groups=list(groups))

def sitemap(*paths):
    return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+
            ''.join('<url><loc>https://crypto-intelligence.pages.dev'+p+'</loc></url>' for p in paths)+'</urlset>').encode()

class EditorialDiscovery(unittest.TestCase):
    def test_unchanged_no_submit(self):
        x=m(g('/assets/xrp/'))
        self.assertEqual(new_paths(x,x,sitemap('/assets/xrp/')),())
    def test_new_bilingual_dedup(self):
        old=g('/assets/xrp/')
        new=g('/assets/xrp/','/en/assets/xrp/','/assets/xrp/',commit='b'*40)
        self.assertEqual(new_paths(m(old),m(old,new),sitemap('/assets/xrp/','/en/assets/xrp/')),('/assets/xrp/','/en/assets/xrp/'))
    def test_unlisted_path_rejected(self):
        with self.assertRaises(ValueError):
            new_paths(m(),m(g('/assets/xrp/')),sitemap('/'))
    def test_noncanonical_and_external_rejected(self):
        for path in ['/assets/xrp/?q=a','//evil.com/', 'https://other.example/', '/assets/xrp/#one']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                new_paths(m(),m(g(path)),sitemap('/'))
    def test_budget_rejected(self):
        paths=tuple(f'/assets/a{i}/' for i in range(17))
        with self.assertRaises(ValueError):
            new_paths(m(),m(g(*paths)),sitemap(*paths))
    def test_false_revision_rejected(self):
        with self.assertRaises(ValueError):
            new_paths(m(),m(g('/',commit='not-a-commit')),sitemap('/'))
