import unittest

from ci.search_pages import year_end_withdrawal_schedule


class YearEndWithdrawalsTests(unittest.TestCase):
    def test_dated_bilingual_compare_distinguishes_requests_and_receipt(self):
        links = (
            'https://blog.btcbox.jp/?p=18966',
            'https://bitbank.cc/blog/articles/544215134',
            'https://www.sbivc.co.jp/newsview/u4icihgqhg',
            'https://corporate.coincheck.com/news/Ms9AIDAC',
            'https://bitflyer.com/pub/20261218-Year-end-and-New-Year-Holiday-Operating-Schedule-ja.pdf',
            'https://coin.z.com/jp/news/2026/12/16905/',
            'https://corp.zaif.jp/info/-new-year-schedule-2026-2027',
            'https://support.bittrade.co.jp/hc/ja/articles/64655471932185-2026-12-18-%E5%B9%B4%E6%9C%AB%E5%B9%B4%E5%A7%8B%E3%81%AE%E5%96%B6%E6%A5%AD%E3%81%AB%E3%81%A4%E3%81%84%E3%81%A6',
        )
        for language in ('ja', 'en'):
            html = year_end_withdrawal_schedule(language)
            self.assertIn('2026', html)
            self.assertIn('2027', html)
            self.assertEqual(html.count('<tr>'), 9)
            for link in links:
                self.assertIn(link, html)
            self.assertIn('07:00', html)
            self.assertIn('09:00', html)
            self.assertIn('23:59', html)
            self.assertIn('11:00', html)
            self.assertIn('14:00', html)
            self.assertIn('research-answer', html)
        self.assertIn('1,000万円未満', year_end_withdrawal_schedule('ja'))
        self.assertIn('1日1回', year_end_withdrawal_schedule('ja'))
        self.assertIn('JPY10m', year_end_withdrawal_schedule('en'))
        self.assertIn('JPY100m', year_end_withdrawal_schedule('en'))
        self.assertIn('着金の保証ではなく', year_end_withdrawal_schedule('ja'))
        self.assertIn('do not guarantee bank receipt', year_end_withdrawal_schedule('en'))
