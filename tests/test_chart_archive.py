import copy
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from ci.chart_archive import checked_record, fallback, merge, read, write
from ci.sources import SOURCES


class ChartArchiveTests(unittest.TestCase):
    now = datetime(2026,12,26,12,tzinfo=timezone.utc)
    end = int(datetime(2026,12,25,tzinfo=timezone.utc).timestamp())

    def record(self, symbol='ETH', end=None, retrieved='2026-12-26T10:00:00+00:00'):
        source = next(url for url,row in SOURCES.items()
                      if row.get('title') == symbol.lower()+'.PriceUSD')
        rows = [{'end':day, 'close': i+1.5, 'volume':None}
                for i,day in enumerate(range((end or self.end)-91*86400,(end or self.end)+1,86400))]
        return dict(source_url=source, attribution=SOURCES[source]['attribution'], publisher='CryptoKeyhole',
                    license='CC BY 4.0', currency='USD', retrieved_at=retrieved, rows=rows)

    def test_preserve_closed_days_original_vintage_and_display_only(self):
        record=self.record()
        retained=merge({}, {'ETH':record}, self.now)
        self.assertEqual(len(retained['ETH']['rows']),90)
        self.assertEqual(retained['ETH']['retrieved_at'],record['retrieved_at'])
        self.assertEqual(retained['ETH']['rows'][-1]['end'],self.end)
        self.assertEqual(retained['ETH']['rows'][-1]['start'],self.end-86400)
        primary={}
        chart=fallback(retained,primary,{'ETH','SOL'},self.now)
        self.assertEqual(primary,{})
        self.assertTrue(chart['ETH']['display_only'])
        self.assertEqual(chart['ETH']['archive_kind'],'saved_primary')
        self.assertEqual(fallback(retained,{'ETH':record},{'ETH'},self.now),{})
        self.assertEqual(fallback(retained,{}, {'SOL'},self.now),{})

    def test_no_newer_record_is_manufactured(self):
        old=self.record()
        prior=merge({}, {'ETH':old},self.now)
        partial=self.record(end=self.end-86400,retrieved='2026-12-26T11:00:00+00:00')
        self.assertEqual(merge(prior,{'ETH':partial},self.now),prior)
        fresh=self.record(end=self.end+86400,retrieved='2026-12-26T11:00:00+00:00')
        self.assertEqual(merge(prior,{'ETH':fresh},self.now)['ETH']['rows'][-1]['end'],self.end+86400)

    def test_reject_nonapproved_and_invalid_rows(self):
        for field,value in [('source_url','https://example.com'),('license','unknown'),
                            ('currency','JPY'),('retrieved_at','2026-12-27T00:00:00+00:00'),('attribution','https://example.com')]:
            row=self.record();row[field]=value
            self.assertIsNone(checked_record('ETH',row,self.now),field)
        for key,val in [('close',0),('close',float('nan')),('end',self.end+1),
                        ('end',self.end+2*86400),('volume',5),('start',1)]:
            row=self.record();row['rows'][-1][key]=val
            self.assertIsNone(checked_record('ETH',row,self.now),key)
        self.assertIsNone(checked_record('XRP',self.record(),self.now))

    def test_archive_roundtrip_and_seed_has_provenance(self):
        saved=merge({}, {'ETH':self.record()},self.now)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'archive.json.gz'
            self.assertEqual(read(path),{})
            write(saved,path)
            initial=path.read_bytes()
            self.assertEqual(read(path),saved)
            write(saved,path)
            self.assertEqual(path.read_bytes(),initial)
            path.write_text('invalid')
            self.assertEqual(read(path),{})
        seed=read()
        self.assertGreaterEqual(len(seed),40)
        self.assertEqual(len(merge(seed,{},datetime.now(timezone.utc))),len(seed))
        self.assertTrue(all(row['display_only'] and row['license']=='CC BY 4.0' for row in seed.values()))


if __name__ == '__main__':
    unittest.main()
