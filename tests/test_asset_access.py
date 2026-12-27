import unittest
from ci.asset_pages import asset_access_context,asset_access_quick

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

    def test_quick_access_counts_unique_operators_and_mode_evidence(self):
        ja=asset_access_quick(self.r,'BCC','ja');en=asset_access_quick(self.r,'BCC','en')
        for page in (ja,en):
            self.assertIn('data-registered="2" data-confirmed="1"',page)
            self.assertEqual(page.count('data-operator-id="x"'),1)
            self.assertIn('<a href="https://x.example/bcc2"',page)
            self.assertNotIn('data-operator-id="y"',page)
            self.assertIn('2026-12-04',page)
            self.assertIn('#access-evidence',page)
        self.assertIn('現物板取引 1 · 販売所 1 · 仲介販売 0',ja)
        self.assertIn('Spot order book 1 · Dealer 1 · Brokered dealer 0',en)
        self.assertIn('Unverified does not mean unavailable',en)
        self.assertIn('未確認は取扱なしを意味しません',ja)

    def test_quick_access_does_not_count_suspension_or_missing_docs(self):
        for symbol in ('FTT','JMY'):
            ja=asset_access_quick(self.r,symbol,'ja')
            self.assertIn('data-confirmed="0"',ja)
            self.assertNotIn('data-operator-id=',ja)
            self.assertIn('取扱資料は未収録',ja)
        self.assertEqual(asset_access_quick({},'BCC','ja'),'')

    def test_quick_access_outside_current_register_is_not_an_intersection(self):
        self.r['venue_notices'].append({'operator_id':'y','symbol':'FTT','state':'spot_modes_listed','modes':['dealer'],'source_url':'https://y.example/ftt','retail_account_source_url':'https://y.example/account'})
        html=asset_access_quick(self.r,'FTT','ja')
        self.assertIn('data-registered="1" data-confirmed="1"',html)
        self.assertIn('data-operator-id="y"',html)
        self.assertNotIn('data-operator-id="x"',html)
