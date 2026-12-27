import json,tempfile,unittest
from pathlib import Path
from ci.seo_audit import audit
ORIGIN='https://crypto-intelligence.pages.dev'

class DiscoveryAudit(unittest.TestCase):
    def create(self,root,*,alias=False,orphan=False):
        paths=('/','/en/','/assets/','/en/assets/')
        (root/'sitemap.txt').write_text(''.join(ORIGIN+p+'\n' for p in paths))
        for path in paths:
            en=path.startswith('/en/')
            ja=path[3:] if en else path
            eng='/en'+ja
            lang='en' if en else 'ja'
            links=['/en/' if not en else '/']
            if path in ('/','/en/') and not orphan:links.append('/assets/' if not en else '/en/assets/')
            if path.endswith('assets/'):links.append('/en/assets/' if not en else '/assets/')
            if alias and path=='/assets/':links.append('/?lang=ja')
            html=f'<html lang="{lang}"><head><title>{path}</title><meta name="description" content="{path}"><link rel="canonical" href="{ORIGIN+path}"><link rel="alternate" hreflang="ja" href="{ORIGIN+ja}"><link rel="alternate" hreflang="en" href="{ORIGIN+eng}"><link rel="alternate" hreflang="x-default" href="{ORIGIN+ja}"><script type="application/ld+json">{{}}</script></head><body><h1>{path}</h1>'+''.join(f'<a href="{x}">link</a>' for x in links)+'</body></html>'
            target=root/path.strip('/')/'index.html';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(html)
    def test_reachable_canonical_graph(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.create(root)
            result=audit(root)
            self.assertEqual(result['reachable_count'],4)
            self.assertEqual(result['errors'],{})
    def test_alias_and_unreachable_cycle_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.create(root,alias=True,orphan=True)
            result=audit(root)
            self.assertEqual(result['reachable_count'],2)
            self.assertIn('internal link to deprecated home query alias',result['errors'][ORIGIN+'/assets/'])
            self.assertIn('not reachable from a canonical language homepage',result['errors'][ORIGIN+'/en/assets/'])
