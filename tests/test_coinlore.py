import copy
import unittest
from datetime import datetime,timedelta,timezone
from urllib.error import URLError

from ci.coinlore import collect,parse
from ci.coinlore_identity import IDENTITIES,PRICE_URL,IDS,BASE,NEW
from ci.coinlore_view import comparable_alt,render,validated_snapshot,turnover_ratio,ratio_text,turnover_summary,cap_share_summary
from ci.sources import MARKET_TICKERS,SOURCES

class CoinLoreTests(unittest.TestCase):
    now=datetime(2026,12,27,0,0,tzinfo=timezone.utc)
    synced=now-timedelta(minutes=2)
    acquired=now-timedelta(minutes=1)

    def payload(self):
        data={}
        for symbol in ('BTC','ETH','XRP'):
            row=IDENTITIES[symbol]
            data[row['id']]={key:row[key] for key in ('id','symbol','name','nameid')}
            data[row['id']].update(prices={'USD':'100'},market_cap={'USD':'2000'},
                    volume_24h={'USD':'400'},percent_change_24h='-2.5')
        return dict(data=data,meta=dict(synced_at=self.synced.isoformat(),vs=['USD'],not_found=[]))

    def test_exact_id_name_symbol_slug_and_scope(self):
        payload=self.payload()
        result=parse(payload,self.acquired.isoformat(),self.now)
        self.assertEqual(result['requested'],len(IDENTITIES))
        self.assertEqual(set(result['observations']),{'BTC','ETH','XRP'})
        self.assertEqual(result['observations']['ETH']['change_24h'],-.025)
        for field,value in [('name','Bitcoin copy'),('nameid','wrong'),('symbol','BCC'),('id','123')]:
            altered=copy.deepcopy(payload)
            altered['data'][IDENTITIES['BTC']['id']][field]=value
            self.assertNotIn('BTC',parse(altered,self.acquired.isoformat(),self.now)['observations'])
        for altered in (dict(payload,meta=dict(payload['meta'],vs=['EUR'])),
                        dict(payload,meta=dict(payload['meta'],synced_at=(self.now+timedelta(minutes=1)).isoformat())),
                        dict(payload,meta=dict(payload['meta'],synced_at=(self.now-timedelta(hours=2)).isoformat()))):
            with self.assertRaises(ValueError):parse(altered,self.acquired.isoformat(),self.now)
        self.assertEqual(len(set(x['id'] for x in IDENTITIES.values())),len(IDENTITIES))
        self.assertTrue(all(x['kind']=='native' for x in BASE.values()))
        self.assertEqual(IDS[:23],[r['id'] for _,r in sorted(BASE.items())])
        self.assertEqual(len(IDS),39)
        self.assertEqual(IDS[23:33],["93847","62661","121593","48039","141199","33433","47375","70497","100427","64789"])
        self.assertEqual({s for s,r in NEW.items() if r['kind']=='native'},{'SEI','KAIA','ASTR','OAS','XCP'})
        self.assertEqual({s for s,r in NEW.items() if r['kind']=='canonical_token'},{'ARB','OP','MASK','JASMY','IMX','LPT','TRB','CYBER','BOBA','COT','FNCT'})
        for r in NEW.values():
            if r['kind']=='canonical_token':
                self.assertIn(r['canonical_contract']['address'].lower(),[x['address'].lower() for x in r['provider_contracts']])
        self.assertFalse(set(IDENTITIES)&{'BCC','CC','POL','MATIC','RNDR','RENDER','KLAY','MKR','SKY','GRAM','TON','SOL','TRX','FIL','NEO'})
        self.assertIn(PRICE_URL,SOURCES)

    def test_missing_cap_and_impossible_price(self):
        payload=self.payload();row=payload['data'][IDENTITIES['BTC']['id']]
        row['market_cap']={'USD':'0'}
        row['percent_change_24h']='-101'
        outcome=parse(payload,self.acquired.isoformat(),self.now)
        self.assertIsNone(outcome['observations']['BTC']['cap_usd'])
        self.assertIsNone(outcome['observations']['BTC']['change_24h'])
        row['prices']={'USD':'NaN'}
        self.assertNotIn('BTC',parse(payload,self.acquired.isoformat(),self.now)['observations'])
        def fail(*args,**kwargs):raise URLError('test')
        result=collect(fetch=fail)
        self.assertEqual(result['state'],'unavailable')
        self.assertIsNone(result['synced_at'])
        self.assertEqual(result['observations'],{})

    def test_render_separate_source_and_ten_minute_gate(self):
        data=parse(self.payload(),self.acquired.isoformat(),self.now)
        quote=dict(source_url=MARKET_TICKERS,amount_usd=80,time=self.synced.isoformat(),retrieved_at=self.acquired.isoformat())
        self.assertEqual(comparable_alt(quote,self.synced)[0],80)
        self.assertEqual(comparable_alt(dict(quote,time=(self.synced-timedelta(minutes=11)).isoformat()),self.synced),(None,None))
        market=dict(coinlore=data,latest_tickers={'BTC':quote},registry=dict(venue_notices=[
            dict(symbol=s,state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.com/')
            for s in ['BTC','ETH','XRP','OUT']]))
        before=copy.deepcopy(market)
        for language in ('ja','en'):
            output=render(market,{},language)
            self.assertEqual(output.count('data-coinlore-id='),3)
            self.assertIn('+25.00%',output)
            self.assertIn('https://www.coinlore.com/',output)
            self.assertIn('data-reviewed="3" data-observed="3"',output.replace('data-eligible="4" ',''))
            self.assertIn('data-synced-at=',output)
            self.assertIn('data-retrieved-at=',output)
            self.assertIn('data-coinlore-freshness="saved"',output)
            self.assertIn('1時間を超えた場合' if language=='ja' else 'More than one hour',output)
        self.assertEqual(market,before)
        self.assertIsNotNone(validated_snapshot(data))
        self.assertIsNone(validated_snapshot(data,as_of=self.now+timedelta(hours=2)))
        self.assertIsNone(validated_snapshot(data,as_of=self.synced-timedelta(minutes=1)))
        self.assertEqual(render(dict(market,coinlore=None),{},'ja'),'')

    def test_new_canonical_contract_kind_and_exact_identity(self):
        payload=self.payload()
        for symbol in ('SEI','ARB'):
            verified=IDENTITIES[symbol]
            row={key:verified[key] for key in ('id','symbol','name','nameid')}
            row.update(prices={'USD':'1'},market_cap={'USD':'2000'})
            payload['data'][verified['id']]=row
        sample=parse(payload,self.acquired.isoformat(),self.now)
        self.assertEqual(sample['observations']['SEI']['kind'],'native')
        self.assertEqual(sample['observations']['ARB']['kind'],'canonical_token')
        self.assertEqual(sample['observations']['ARB']['canonical_contract'],IDENTITIES['ARB']['canonical_contract'])
        invalid=copy.deepcopy(sample)
        invalid['observations']['ARB']['canonical_contract']['address']='0xdead'
        self.assertNotIn('ARB',validated_snapshot(invalid)['observations'])
        invalid=copy.deepcopy(sample)
        invalid['observations']['SEI']['kind']='canonical_token'
        self.assertNotIn('SEI',validated_snapshot(invalid)['observations'])

    def test_second_expansion_keeps_original_batch_and_token_scope(self):
        expected={'BOBA','COT','CYBER','FNCT','OAS','XCP'}
        self.assertEqual(IDS[33:],[IDENTITIES[s]['id'] for s in sorted(expected)])
        payload=self.payload()
        for symbol in expected:
            r=IDENTITIES[symbol]
            payload['data'][r['id']]=dict({k:r[k] for k in ('id','symbol','name','nameid')},
                prices={'USD':'1'},market_cap={'USD':'2000'})
        parsed=parse(payload,self.acquired.isoformat(),self.now)
        valid=validated_snapshot(parsed)
        self.assertTrue(expected<=set(valid['observations']))
        for symbol in expected:
            row=valid['observations'][symbol]
            self.assertEqual(row['kind'],IDENTITIES[symbol]['kind'])
            self.assertEqual(row.get('canonical_contract'),IDENTITIES[symbol].get('canonical_contract'))
        for symbol in ('BOBA','CYBER','FNCT','COT'):
            altered=copy.deepcopy(parsed)
            altered['observations'][symbol]['canonical_contract']['address']='0x'+'b'*40
            self.assertNotIn(symbol,validated_snapshot(altered)['observations'])
        self.assertFalse(set(IDENTITIES)&{'MNT','CHZ','BORA','RENDER','WBTC','POL','ZIL'})

    def test_cap_shares_use_only_measured_subset(self):
        rows={'BTC':{'cap_usd':100},'ETH':{'cap_usd':50},'XRP':{'cap_usd':25},
              'OTHER':{'cap_usd':25},'MISSING':{'cap_usd':None},'INVALID':{'cap_usd':float('inf')}}
        for ja in (True,False):
            count,text=cap_share_summary(rows,ja)
            self.assertEqual(count,4)
            self.assertIn('BTC 50.00%',text)
            self.assertIn('ETH 25.00%',text)
            self.assertIn('XRP 12.50%',text)
            self.assertIn('世界全体のBTCドミナンスではありません' if ja else 'Not global Bitcoin dominance',text)
        self.assertNotIn('BTC 100.00%',cap_share_summary({'BTC':{'cap_usd':5}},True)[1])
        self.assertNotIn('BTC 0.00%',cap_share_summary({'BTC':{'cap_usd':None},'ETH':{'cap_usd':1},'XRP':{'cap_usd':2}},False)[1])

    def test_same_edition_turnover_ratio_including_zero_and_missing(self):
        self.assertEqual(turnover_ratio({'cap_usd':100,'volume_usd_24h':10}),.1)
        self.assertEqual(turnover_ratio({'cap_usd':100,'volume_usd_24h':0}),0)
        for row in ({'cap_usd':0,'volume_usd_24h':10},{'cap_usd':100},{'cap_usd':100,'volume_usd_24h':-1},{'cap_usd':float('inf'),'volume_usd_24h':10}):
            self.assertIsNone(turnover_ratio(row))
        self.assertEqual(ratio_text(.000001),'<0.01%')
        self.assertEqual(ratio_text(0),'0.00%')
        self.assertEqual(ratio_text(None),'—')
        rows={'BTC':{'cap_usd':100,'volume_usd_24h':10},'ETH':{'cap_usd':100,'volume_usd_24h':0},'XRP':{'cap_usd':None,'volume_usd_24h':1}}
        count,text=turnover_summary(rows,True)
        self.assertEqual(count,2)
        self.assertIn('5.00%',text)
        self.assertIn('BTC 10.00%',text)
        self.assertNotIn('XRP',text)
        m=dict(built_at=self.now.isoformat(),coinlore=parse(self.payload(),self.acquired.isoformat(),self.now),latest_tickers={},registry=dict(venue_notices=[dict(symbol=s,state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.com/') for s in ('BTC','ETH','XRP')]))
        for lang in ('ja','en'):
            page=render(m,{},lang)
            self.assertIn('data-ratio-count="3"',page)
            self.assertIn('data-cap-share-count="3"',page)
            self.assertEqual(page.count('data-volume-cap-ratio='),3)
            self.assertIn('20.00%',page)
