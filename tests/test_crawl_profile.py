import unittest
from unittest.mock import patch
from ci.live import canonical_crawl_identity, verify_canonical_profile, GOOGLEBOT, ORIGIN

class CanonicalProfiles(unittest.TestCase):
    def document(self,route='/assets/'):
        return f'<html lang="ja"><head><title>Assets</title><meta name="description" content="Assets"><link rel="canonical" href="{ORIGIN+route}"><link rel="alternate" hreflang="ja" href="{ORIGIN+route}"><link rel="alternate" hreflang="en" href="{ORIGIN+"/en"+route}"><link rel="alternate" hreflang="x-default" href="{ORIGIN+route}"><script type="application/ld+json">{{}}</script></head><body><h1>Assets</h1><a href="/assets/btc/">BTC</a></body></html>'
    def test_request_on_canonical_without_query(self):
        page=self.document()
        with patch('ci.live.get',return_value=page.encode()) as get:
            verify_canonical_profile('/assets/',page,GOOGLEBOT)
            get.assert_called_once_with('/assets/',media_type='text/html',user_agent=GOOGLEBOT)
    def test_noindex_alternate_or_hidden_content_rejected(self):
        page=self.document()
        for broken in (page.replace('<head>','<head><meta name="robots" content="nofollow">'),
                       page.replace('hreflang="en"','hreflang="fr"'),
                       page.replace('<h1>Assets</h1>',''),
                       page.replace('<a href="/assets/btc/">BTC</a>','')):
            with patch('ci.live.get',return_value=broken.encode()):
                with self.assertRaises(ValueError):
                    verify_canonical_profile('/assets/',page,GOOGLEBOT)
