import unittest
from ci.asset_pages import asset_access_context

class AssetAccess(unittest.TestCase):
    def setUp(self):
        self.r = {
            'source_url':'https://fsa.example/register.xlsx','observed_at':'2026-10-31',
            'retrieved_at':'2026-12-24T03:00:00+00:00',
            'operators':[
                {'id':'x','name':'Operator X','assets':{'BCC':'Bitcoin Cash','FTT':'FTT'}},
                {'id':'y','name':'Operator Y','assets':{'BCC':'Bitcoin Cash','JMY':'Jasmy'}},
                {'id':'z','name':'Operator Z','assets':{'JMY':'Jasmy'}}],
            'venue_notices':[
                {'symbol':'BCC','operator_id':'x','state':'spot_modes_listed','modes':['dealer','order_book'],'source_url':'https://x.example/bcc','retail_account_source_url':'https://x.example/account','reviewed_at':'2026-12-03'},
                {'symbol':'BCC','operator_id':'x','state':'spot_modes_listed','modes':['dealer'],'source_url':'https://x.example/bcc2','retail_account_source_url':'https://x.example/account','reviewed_at':'2026-12-04'},
                {'symbol':'FTT','operator_id':'x','state':'spot_paused','source_url':'https://x.example/paused','reviewed_at':'2026-12-03'},
                {'symbol':'JMY','operator_id':'y','service':'BITPOINT','state':'delisted','date':'2026-10-28T13:00:00+09:00','source_url':'https://y.example/delist','reviewed_at':'2026-12-04'},
                {'symbol':'JMY','operator_id':'z','state':'uses_jasmy','source_url':'https://z.example/jasmy','reviewed_at':'2026-12-04'}]}
    def section(self,symbol,language,market={}):
        access=[row for row in self.r['venue_notices'] if row['symbol']==symbol and row.get('retail_account_source_url')]
        return asset_access_context(self.r,symbol,access,language,market)
    def test_alias_not_a_zero_price(self):
        ja=self.section('BCC','ja')
        en=self.section('BCC','en')
        self.assertIn('2社',ja);self.assertIn('1社',ja)
        self.assertIn('現物板取引 1 / 販売所 1',ja)
        self.assertIn('/assets/bch/',ja);self.assertIn('/en/assets/bch/',en)
        self.assertIn('not mean a zero price',en)
        self.assertIn('2 operators',en)
        self.assertNotIn('paused',en)
    def test_suspension_distinguishes_registration_from_access(self):
        ja=self.section('FTT','ja')
        self.assertIn('0社',ja);self.assertIn('現物売買停止',ja)
        self.assertIn('https://x.example/paused',ja);self.assertIn('2026-12-03',ja)
        self.assertNotIn('https://y.example/delist',ja)
    def test_service_specific_termination_and_ticker_change(self):
        en=self.section('JMY','en')
        self.assertIn('Operator Y / BITPOINT',en)
        self.assertIn('2026-10-28 04:00 UTC',en)
        self.assertIn('Operator Z',en);self.assertIn('JASMY symbol',en)
        self.assertIn('https://z.example/jasmy',en)
        self.assertIn('For 0 of them',en)
    def test_no_false_absence_when_price_exists(self):
        en=self.section('BCC','en',{'latest_tickers':{'BCC':{'value':10}}})
        self.assertNotIn('no reference price',en)
    def test_skip_unknown_registry(self):
        self.assertEqual(self.section('UNKNOWN','ja'),'')
        self.assertEqual(asset_access_context({},'BCC',[],'ja',{}),'')
