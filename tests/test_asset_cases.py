import unittest
from decimal import Decimal
from ci.asset_cases import case_study, gala_shortfall, GALA_PROPOSAL, IOST_L2, DEP_PICTREE
from ci.asset_pages import catalog


class ProtocolCaseTests(unittest.TestCase):
    def test_hypothetical_arithmetic_and_label(self):
        self.assertEqual(gala_shortfall(Decimal('0.004'),Decimal(10000000)),0)
        self.assertEqual(gala_shortfall(Decimal('0.002'),Decimal(10000000)),6666665)
        self.assertEqual(gala_shortfall(Decimal('0.001'),Decimal(10000000)),23333330)
        for lang in ('ja','en'):
            html=case_study('GALA',lang)
            self.assertIn(GALA_PROPOSAL,html)
            self.assertIn('23,333,330 GALA',html)
            self.assertIn('仮想価格' if lang=='ja' else 'hypothetical',html)
        with self.assertRaises(ValueError):gala_shortfall(Decimal(0),Decimal(10000000))

    def test_protocol_and_game_source_separation(self):
        for lang in ('ja','en'):
            self.assertIn(IOST_L2,case_study('IOST',lang))
            self.assertIn('182',case_study('IOST',lang))
            self.assertIn('BNB',case_study('IOST',lang))
            self.assertIn(DEP_PICTREE,case_study('DEP',lang))
            self.assertIn('ゲーム内コイン' if lang=='ja' else 'In-game credits',case_study('DEP',lang))
        self.assertEqual(case_study('BTC','ja'),'')
        for s in ('GALA','DEP','IOST'):
            self.assertEqual(len(catalog()[s]['ja']),4)

    def test_xrp_escrow_distinguishes_actual_release_from_sale(self):
        from ci.asset_cases import XRP_ESCROW, XRP_FINISH, XRP_REPORT, review_date
        for lang in ('ja','en'):
            html=case_study('XRP',lang)
            for term in (XRP_ESCROW,XRP_FINISH,XRP_REPORT,'FinishAfter','EscrowFinish','80%','2027-01-03'):
                self.assertIn(term,html)
            for term in (('30億 XRP','24億 XRP','6億 XRP','検証していません') if lang=='ja' else ('3 billion XRP','2.4 billion XRP','0.6 billion XRP','not been verified')):
                self.assertIn(term,html)
        self.assertEqual(review_date('GALA'),'2026-12-27')
        self.assertEqual(review_date('XRP'),'2027-01-03')

    def test_bat_rewards_japan_device_conditions(self):
        from ci.asset_cases import BAT_JAPAN,BAT_IOS,BAT_PAYOUT,BAT_FAQ,review_date
        for lang in ('ja','en'):
            html=case_study('BAT',lang)
            for term in (BAT_JAPAN,BAT_IOS,BAT_PAYOUT,BAT_FAQ,'iPhone','Android','2027-01-03'):
                self.assertIn(term,html)
            self.assertIn('個人がBATを貯められません' if lang=='ja' else 'cannot accumulate BAT personally',html)
            self.assertIn('翌月8日' if lang=='ja' else 'eighth of the following month',html)
        self.assertEqual(review_date('BAT'),'2027-01-03')

    def test_link_update_conditions_and_example_not_actual_settings(self):
        from ci.asset_cases import LINK_FEEDS,LINK_HISTORICAL,LINK_API,LINK_DIRECTORY
        for lang in ('ja','en'):
            html=case_study('LINK',lang)
            for term in (LINK_FEEDS,LINK_HISTORICAL,LINK_API,LINK_DIRECTORY,'1%','heartbeat','deviation','updatedAt','2027-01-03'):
                self.assertIn(term,html)
            self.assertIn('架空' if lang=='ja' else 'hypothetical',html)
