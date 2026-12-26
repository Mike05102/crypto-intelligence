import unittest
from ci.site import canonical_header_rules,PRODUCTION_ORIGIN

class CanonicalHeaders(unittest.TestCase):
    def test_static_production_only_same_language(self):
        rules=canonical_header_rules(PRODUCTION_ORIGIN,True)
        self.assertIn('/\n  Link: <'+PRODUCTION_ORIGIN+'/>; rel="canonical"',rules)
        self.assertIn('/en/\n  Link: <'+PRODUCTION_ORIGIN+'/en/>; rel="canonical"',rules)
        self.assertEqual(rules.count('rel="canonical"'),2)
        self.assertEqual(canonical_header_rules(PRODUCTION_ORIGIN,False),'')
        self.assertEqual(canonical_header_rules('https://preview.pages.dev',True),'')
