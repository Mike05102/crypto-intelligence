import copy
import unittest
from datetime import datetime,timedelta,timezone
from urllib.error import URLError

from ci.coinlore import collect,parse
from ci.coinlore_identity import IDENTITIES,PRICE_URL
from ci.coinlore_view import comparable_alt,render,validated_snapshot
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
        self.assertTrue(all(x['scope'].startswith('native base asset') for x in IDENTITIES.values()))
        self.assertFalse(set(IDENTITIES)&{'BCC','CC','POL','MATIC','RNDR','RENDER','KLAY','KAIA','MKR','SKY','GRAM','TON','SOL','TRX','FIL','NEO'})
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
        self.assertEqual(market,before)
        self.assertIsNotNone(validated_snapshot(data))
        self.assertIsNone(validated_snapshot(data,as_of=self.now+timedelta(hours=2)))
        self.assertIsNone(validated_snapshot(data,as_of=self.synced-timedelta(minutes=1)))
        self.assertEqual(render(dict(market,coinlore=None),{},'ja'),'')
