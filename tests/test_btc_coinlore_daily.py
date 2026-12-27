import copy,json,hashlib,tempfile,unittest,subprocess,os,shutil,textwrap
from pathlib import Path
from datetime import datetime,timedelta,timezone
from urllib.error import URLError
from ci.btc_coinlore_daily import (parse,record,read,refresh,compute,report,CACHE,COINLORE_BTC_DAILY)

class BtcDailyTests(unittest.TestCase):
    def load(self):
        return json.loads(Path(__file__).with_name("coinlore-btc-receipt-fixture.json").read_text())
    def test_actual_saved_receipt_and_separation(self):
        cache=self.load()
        now=datetime(2026,12,26,23,59,tzinfo=timezone.utc)
        data=record(cache,now)
        self.assertEqual(data['source_sha256'],'7f9392b5751ac016fc8cb56e17e37748b3f32e938afb5538c66544c8e26fb8c8')
        self.assertEqual(len(data['rows']),90)
        market={'built_at':now.isoformat(),'btc_coinlore_daily':data,'history':{'OTHER':{}},'signals':{}}
        before=copy.deepcopy(market);result=compute(market)
        self.assertEqual(result['missing'],0)
        self.assertAlmostEqual(result['returns'][0],.0685598592888994)
        self.assertAlmostEqual(result['returns'][1],-.23243453679734183)
        self.assertAlmostEqual(result['volatility'],.04682397197927893)
        for lang in ('ja','en'):
            page=report(market,lang)
            self.assertIn('Data provided by CoinLore',page)
            self.assertIn('id="btc-independent-daily"',page)
            self.assertIn('61',page)
        self.assertEqual(market,before)
        market['btc_coinlore_daily']['rows'].pop(-10)
        self.assertIsNone(compute(market))
    def test_wrong_identity_clock_and_hash(self):
        cache=self.load();retrieved=datetime.fromisoformat(cache['retrieved_at']);payload=json.loads(cache['body'])
        for bad in (dict(payload,meta=dict(payload['meta'],coin_id='80')),
                    dict(payload,meta=dict(payload['meta'],interval='1h')),
                    dict(payload,data=[payload['data'][0],*payload['data'][:-1]]),
                    dict(payload,data=[dict(payload['data'][0],high='1'),*payload['data'][1:]]),
                    dict(payload,data=[dict(payload['data'][0],time='2026-12-26T00:00:00Z'),*payload['data'][1:]])):
            with self.assertRaises(ValueError):parse(json.dumps(bad).encode(),retrieved)
        self.assertIsNone(record(dict(cache,source_sha256='bad'),retrieved))
    def test_scheduled_duplicate_slot_has_independent_daily_only_lane(self):
        workflow=Path('.github/workflows/verify.yml').read_text()
        slot=workflow.split('if [[ "$duplicate" == true ]]; then',1)[1].split('echo "marker=$marker"',1)[0]
        self.assertIn('"$GITHUB_EVENT_NAME" == schedule',slot)
        self.assertIn('"$GITHUB_RUN_ATTEMPT" == 1',slot)
        self.assertIn('10#$hour -lt 6',slot)
        self.assertIn('.last_attempt_date',slot)
        self.assertIn("btc_daily_only=true",slot)
        self.assertIn("exit 0",slot)
        daily=workflow.split('name: Preserve the daily BTC receipt',1)[1].split('name: Verify the daily-only receipt',1)[0]
        self.assertIn("steps.collect.outputs.btc_daily_only == 'true'",daily)
        self.assertEqual(daily.count('python -m ci.btc_coinlore_daily'),1)
        self.assertIn('git diff --quiet -- data/coinlore-btc-daily.json',daily)
        self.assertIn('git push origin HEAD:main',daily)
        self.assertNotIn('ci.build',daily)
        self.assertNotIn('ci.news',daily)
        self.assertNotIn('ci.ton_dex',daily)
        if shutil.which('bash') and shutil.which('jq'):
            branch='if [[ true == true ]]; then\n'+slot
            with tempfile.TemporaryDirectory() as d:
                root=Path(d); (root/'data').mkdir()
                cache=root/'data/coinlore-btc-daily.json'; output=root/'github-output'
                for date, hour, event, attempt, expected in (
                    ('2026-12-26','00','schedule','1',True),
                    ('2026-12-27','00','schedule','1',False),
                    ('2026-12-26','06','schedule','1',False),
                    ('2026-12-26','00','workflow_dispatch','1',False),
                    ('2026-12-26','00','schedule','2',False),
                ):
                    cache.write_text(json.dumps({'last_attempt_date':date}))
                    output.write_text('')
                    env=dict(os.environ,GITHUB_EVENT_NAME=event,GITHUB_RUN_ATTEMPT=attempt,
                             GITHUB_OUTPUT=str(output),hour=hour)
                    subprocess.run(['bash','-c','date() { echo 2026-12-27; }; '+branch],cwd=root,env=env,check=True)
                    self.assertEqual('btc_daily_only=true' in output.read_text(),expected)

    def test_once_day_refresh_and_failure_preserves_receipt(self):
        cache=self.load();now=datetime(2026,12,27,0,45,tzinfo=timezone.utc)
        env={'GITHUB_EVENT_NAME':'schedule','GITHUB_RUN_ATTEMPT':'1'}
        calls=[]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'daily.json';p.write_text(json.dumps(cache))
            def fail():calls.append(1);raise URLError('test')
            self.assertEqual(refresh(p,now,fail,dict(env,GITHUB_EVENT_NAME='push')),'skipped')
            self.assertEqual(refresh(p,now+timedelta(hours=6),fail,env),'skipped')
            self.assertEqual(refresh(p,now,fail,dict(env,GITHUB_RUN_ATTEMPT='2')),'skipped')
            self.assertEqual(refresh(p,now,fail,env),'unavailable')
            self.assertEqual(refresh(p,now+timedelta(minutes=10),fail,env),'already_attempted')
            self.assertEqual(len(calls),1)
            saved=json.loads(p.read_text())
            self.assertEqual(saved['last_attempt_date'],'2026-12-27')
            self.assertEqual(saved['retrieved_at'],cache['retrieved_at'])
            self.assertEqual(saved['source_sha256'],cache['source_sha256'])
            tomorrow=now+timedelta(days=1)
            def okay():calls.append(1);return cache['body'].encode(),tomorrow+timedelta(seconds=1)
            self.assertEqual(refresh(p,tomorrow,okay,env),'observed')
            self.assertEqual(refresh(p,tomorrow+timedelta(minutes=1),okay,env),'already_attempted')
            self.assertEqual(len(calls),2)
            self.assertEqual(read(p,tomorrow+timedelta(minutes=1))['retrieved_at'],(tomorrow+timedelta(seconds=1)).isoformat())
