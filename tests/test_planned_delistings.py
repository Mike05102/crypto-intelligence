from datetime import datetime
import unittest
from ci.operators import (ZAIF_ID, BITTRADE_ID, ZAIF_DELIST, BITTRADE_DELIST, VENUE_NOTICES, current_spot_notice)
from ci.search_pages import planned_delisting_schedule

class PlannedDelistingsTests(unittest.TestCase):
    def row(self,operator,symbol,when):
        notice=next(n for n in VENUE_NOTICES if n['operator_id']==operator and n['symbol']==symbol)
        return current_spot_notice(notice,datetime.fromisoformat(when))

    def test_zaif_current_modes_and_separate_planned_cutoffs(self):
        now='2026-12-27T16:10:00+09:00'
        for symbol in ('COT','MONA','XCP'):
            row=self.row(ZAIF_ID,symbol,now)
            self.assertEqual(row['modes'],['order_book'])
            self.assertEqual(row['planned_mode_source_url'],ZAIF_DELIST)
        for symbol in ('COT','MONA'):
            self.assertEqual(self.row(ZAIF_ID,symbol,now)['paused_modes'],['dealer'])
        self.assertEqual(self.row(ZAIF_ID,'SKEB',now)['modes'],['dealer','order_book'])
        self.assertEqual(self.row(ZAIF_ID,'SKEB','2027-01-21T15:00:00+09:00')['modes'],['order_book'])
        row=self.row(ZAIF_ID,'SKEB','2027-01-22T13:00:00+09:00')
        self.assertNotIn('modes',row)
        self.assertEqual(row['state'],'cutoff_passed')

    def test_bittrade_preserves_older_mode_change_then_planned_full_cutoff(self):
        for symbol,modes in [('COT',['dealer']),('XYM',['dealer','order_book'])]:
            row=self.row(BITTRADE_ID,symbol,'2027-01-20T14:59:59+09:00')
            self.assertEqual(row['modes'],modes)
            self.assertEqual(row['planned_mode_source_url'],BITTRADE_DELIST)
            row=self.row(BITTRADE_ID,symbol,'2027-01-20T15:00:00+09:00')
            self.assertNotIn('modes',row)
            self.assertEqual(row['state'],'cutoff_passed')

    def test_bilingual_source_and_dates(self):
        for language in ('ja','en'):
            html=planned_delisting_schedule(language)
            self.assertIn('planned-delisting-2027',html)
            for source in (ZAIF_DELIST,BITTRADE_DELIST,'https://jvcea.or.jp/information/statistics-reports/20261225-001/'):
                self.assertIn(source,html)
            for asset in ('COT','MONA','XCP','SKEB','XYM'):
                self.assertIn(asset,html)
            self.assertEqual(html.count('<th scope="row">'),5)
        self.assertIn('実施確認ではなく',planned_delisting_schedule('ja'))
        self.assertIn('not confirmation of completion',planned_delisting_schedule('en'))
