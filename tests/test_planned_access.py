import unittest
from ci.planned_access import compute,render
from ci.operators import ZAIF_DELIST,BITTRADE_DELIST

NOW='2026-12-29T02:10:49+00:00'
ZAIF_END='2027-01-22T13:00:00+09:00'
BIT_END='2027-01-20T15:00:00+09:00'

def notice(symbol,oid,modes,planned=None,source=None):
    return dict(symbol=symbol,operator_id=oid,state='spot_modes_listed',modes=modes,
                retail_account_source_url='https://example.com/terms',source_url='https://example.com/listed',
                planned_mode_ends=planned or {},planned_mode_source_url=source)

class PlannedAccessTests(unittest.TestCase):
    def test_dedup_exact_modes_and_conditional_zero(self):
        reg=dict(operators=[dict(id='Z',name='Zaif',assets=['COT','MONA']),dict(id='B',name='BitTrade',assets=['COT']),
                            dict(id='F',name='Other',assets=['MONA'])],
                 venue_notices=[
                   notice('COT','Z',['order_book'],{'order_book':ZAIF_END},ZAIF_DELIST),
                   notice('COT','B',['dealer'],{'dealer':BIT_END},BITTRADE_DELIST),
                   notice('MONA','Z',['order_book'],{'order_book':ZAIF_END},ZAIF_DELIST),
                   notice('MONA','F',['dealer','order_book']),
                   notice('MONA','F',['dealer'])])
        rows=compute(reg,NOW)
        self.assertEqual([(r['symbol'],r['current'],r['projected']) for r in rows],
                         [('COT',[2,1,1],[0,0,0]),('MONA',[2,2,1],[1,1,1])])
        for language in ('ja','en'):
            h=render(reg,NOW,language)
            self.assertIn('data-planned-symbol="COT" data-before="2" data-after="0"',h)
            self.assertIn('data-planned-symbol="MONA" data-before="2" data-after="1"',h)
            self.assertIn('https://example.com/terms',h)
            self.assertIn(ZAIF_DELIST,h)
            self.assertIn(BITTRADE_DELIST,h)
            self.assertIn('Other',h)
            self.assertEqual(render(reg,'2027-01-23T00:00:00+09:00',language),'')
    
    def test_existing_pause_or_unknown_future_source_not_counted(self):
        paused=notice('COT','Z',['dealer'],{'dealer':ZAIF_END},ZAIF_DELIST)
        paused['state']='dealer_paused'
        unknown=notice('COT','Z',['order_book'],{'order_book':ZAIF_END},'https://example.com/not-approved')
        reg=dict(operators=[dict(id='Z',name='Zaif',assets=['COT'])],venue_notices=[paused,unknown])
        self.assertEqual(compute(reg,NOW),[])
        self.assertEqual(compute(reg,None),[])
