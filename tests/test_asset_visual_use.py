import unittest
from decimal import Decimal
from ci.asset_visual_use import compare_paths, render, XRP_PAYMENT, XRP_PATHS

class VisualUseTests(unittest.TestCase):
    def test_hypothetical_routes_both_outcomes(self):
        self.assertEqual(compare_paths('100','17','2','8.6'), (Decimal(1700),Decimal(200),Decimal(1720)))
        self.assertEqual(compare_paths('100','17','2','8.4'), (Decimal(1700),Decimal(200),Decimal(1680)))
        for invalid in ('0','NaN','Infinity','-1'):
            with self.assertRaises(ValueError):
                compare_paths(invalid,'17','2','8.6')

    def test_public_readable_explicit_example_and_sources(self):
        for lang in ('ja','en'):
            html=render('XRP',lang)
            for content in ('id="xrp-bridge"', '/art/xrp.webp', '100 USD', '200 XRP', '1,700 MXN', '1,720 MXN', XRP_PAYMENT, XRP_PATHS):
                self.assertIn(content,html)
            self.assertIn('仮の交換率' if lang=='ja' else 'invented',html)
            self.assertNotIn('<script',html)
            self.assertIn('<details',html)
        self.assertEqual(render('BTC','ja'),'')
