import unittest
from ci.asset_data_status import status
from ci.sources import SPECTRUM_ASSETS,SPECTRUM_LIVE

class AssetDataStatus(unittest.TestCase):
    def fixture(self):
        time='2026-12-27T10:00:00+00:00'
        return dict(built_at='2026-12-27T10:02:00+00:00',quote_audit={'by_asset':{
          'A':dict(price='unavailable',live='identity_unverified',snapshot='identity_unverified',turnover='identity_unverified',jpy='usd_unavailable'),
          'B':dict(price='snapshot',live='ticker_collision',snapshot='observed',turnover='ticker_collision',jpy='observed'),
          'C':dict(price='live',live='observed',snapshot='observed',turnover='observed',jpy='observed')},
          'feeds':{'live':dict(source_url=SPECTRUM_LIVE,retrieved_at=time,observed_at=time),
                   'catalog':dict(source_url=SPECTRUM_ASSETS,retrieved_at=time,observed_at=time)}})
    def test_missing_identity_and_separate_fallback(self):
        market=self.fixture()
        for language in ('ja','en'):
            a=status(market,'A',language);b=status(market,'B',language)
            self.assertIn('data-spectrum-price="unavailable"',a)
            self.assertEqual(a.count('data-source-state="identity_unverified"'),3)
            self.assertIn('data-source-state="usd_unavailable"',a)
            self.assertIn('https://coin-spectrum.com/api/',a)
            self.assertIn('2026-12-27',a)
            self.assertIn('data-spectrum-price="snapshot"',b)
            self.assertIn('data-source-state="observed"',b)
            self.assertIn('data-source-state="ticker_collision"',b)
            self.assertEqual(status(market,'C',language),'')
        market['quote_audit']['feeds']['live']['retrieved_at']='2026-12-28T10:00:00+00:00'
        self.assertNotIn('2026-12-28',status(market,'A','ja'))
