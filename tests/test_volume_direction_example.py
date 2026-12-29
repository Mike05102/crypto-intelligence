import unittest
from copy import deepcopy
from datetime import datetime, timezone
from ci.signals import DAY
from ci.sources import TON_DEX,TON_DEX_POOL,TON_DEX_TERMS
from ci.volume_direction_example import sample, report, guide_reference

class VolumeDirectionExamples(unittest.TestCase):
    def setUp(self):
        start=int(datetime(2026,11,1,tzinfo=timezone.utc).timestamp())
        stamp=lambda t:datetime.fromtimestamp(t,timezone.utc).isoformat()
        rows=[]
        for i in range(23):
            end=start+(i+1)*DAY
            volume=250 if i==20 else 330 if i==21 else 100
            close=110 if i==20 else 107.8 if i>=21 else 100
            rows.append(dict(start=end-DAY,end=end,volume=volume,close=close,swaps=40,
                             published_at=stamp(end+3600),retrieved_at=stamp(end+7200),partitions=[]))
        self.m={'built_at':stamp(start+24*DAY),'dex_activity':dict(symbol='GRAM',price_symbol='TON',
               chain='TON',pair='GRAM/USDT',venue='STON.fi v2',pool=TON_DEX_POOL,
               source_url=TON_DEX,license_url=TON_DEX_TERMS,rows=rows)}

    def test_same_close_partition_and_formal_filter(self):
        s=sample(self.m)
        self.assertEqual(s['saved'],23)
        self.assertEqual(s['count'],3)
        self.assertEqual(s['high_groups'],[1,1,0])
        self.assertEqual(s['low_groups'],[0,1,0])
        self.assertEqual(s['negative'],1)
        self.assertEqual(s['positive'],1)
        self.assertEqual([r['matched'] for r in s['high']],[False,True])
        for language in ('ja','en'):
            full=report(self.m,language)
            self.assertIn('TON',full)
            self.assertIn('STON.fi v2',full)
            self.assertIn('2026-11-23',full)
            self.assertIn('-2.00%',full)
            self.assertIn('+10.00%',full)
            self.assertIn('MIT',full)
            self.assertIn('volume-direction-case',guide_reference(self.m,language))
    
    def test_missing_wrong_identity_and_future_receipts_refuse_claim(self):
        for mutate in (lambda m:m['dex_activity'].update(pool='wrong'),
                       lambda m:m['dex_activity']['rows'][0].update(retrieved_at='2027-01-01T00:00:00+00:00'),
                       lambda m:m['dex_activity']['rows'][0].update(close=float('nan')),
                       lambda m:m['dex_activity']['rows'].append(m['dex_activity']['rows'][0])):
            bad=deepcopy(self.m);mutate(bad)
            self.assertIsNone(sample(bad))
            self.assertEqual(report(bad,'ja'),'')
            self.assertEqual(guide_reference(bad,'en'),'')
        self.assertEqual(report({},'ja'),'')
