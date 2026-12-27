import unittest
from ci.explainer_guides import crypto_transfer_fee_comparison

class CryptoTransferFeesTests(unittest.TestCase):
    def test_bilingual_cells_scope_and_sources(self):
        for lang in ('ja','en'):
            html=crypto_transfer_fee_comparison(lang)
            self.assertIn('id="crypto-transfer-fees"',html)
            self.assertEqual(html.count('<th scope="row">'),3)
            self.assertEqual(html.count('<th scope="col">'),4)
            for value in ('0.02 BTC','0.1 ETH','50 XRP','0.0004 BTC','0.001 BTC','0.005 ETH','0.001 ETH','20 XRP','0.00000547 BTC','0.000000000000000001 ETH','10 XRP','0.0005','0.016 BTC','0.16 ETH','220','40%'):
                self.assertIn(value,html)
            for url in ('https://coin.z.com/jp/corp/guide/deposit-withdrawal/','https://bitflyer.com/ja-jp/s/commission','https://www.sbivc.co.jp/services/service-overview','https://coincheck.com/ja/info/fee'):
                self.assertIn(url,html)
        self.assertIn('未確認',crypto_transfer_fee_comparison('ja'))
        self.assertIn('unverified',crypto_transfer_fee_comparison('en'))
        self.assertIn('not current exact charges',crypto_transfer_fee_comparison('en'))
