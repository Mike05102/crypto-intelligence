import unittest

from ci.search_pages import year_end_withdrawal_schedule


class YearEndWithdrawalsTests(unittest.TestCase):
    def test_dated_bilingual_compare_distinguishes_requests_and_receipt(self):
        links = (
            'https://www.sbivc.co.jp/newsview/u4icihgqhg',
            'https://corporate.coincheck.com/news/Ms9AIDAC',
            'https://bitflyer.com/pub/20261218-Year-end-and-New-Year-Holiday-Operating-Schedule-ja.pdf',
            'https://coin.z.com/jp/news/2026/12/16905/',
        )
        for language in ('ja', 'en'):
            html = year_end_withdrawal_schedule(language)
            self.assertIn('2026', html)
            self.assertIn('2027', html)
            self.assertEqual(html.count('<tr>'), 5)
            for link in links:
                self.assertIn(link, html)
            self.assertIn('07:00', html)
            self.assertIn('09:00', html)
        self.assertIn('着金の保証ではなく', year_end_withdrawal_schedule('ja'))
        self.assertIn('do not guarantee bank receipt', year_end_withdrawal_schedule('en'))
