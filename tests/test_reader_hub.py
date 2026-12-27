import unittest
from datetime import datetime, timedelta, timezone

from ci.reader_hub import research_hub, summary, home_shortcuts, compact_links
from ci.sources import MARKET_TICKERS


class ReaderHubTests(unittest.TestCase):
    def test_group_routes_without_query_alias(self):
        for language in ('ja','en'):
            base='/' if language=='ja' else '/en/'
            reports=[(base+'japan-crypto-listings/','listing'),(base+'guides/crypto-order-book-liquidity/','liquidity'),
                     (base+'price-move-research/','study'),(base+'price-move-research/#drawdown-study','drawdown'),
                     ('/signal-evidence.csv','CSV'),(base+'quantum-readiness/','quantum'),(base+'assets/','assets'),
                     (base+'news/','news')]
            rendered=research_hub(language,reports,purpose_available=True)
            for route,label in reports:
                self.assertEqual(rendered.count(f'href="{route}"'),1)
            for key in ('market','access','history','assets'):
                self.assertIn(f'data-research-path="{key}"',rendered)
            self.assertIn(f'href="{base}assets/#asset-purpose-compare"',rendered)
            self.assertIn('href="#market-breadth"',rendered)
            self.assertNotIn('view=rankings',rendered)
            self.assertNotIn('asset-purpose-compare',research_hub(language,reports))

    def test_observation_types_separate_and_preserve_original_clock(self):
        built=datetime(2026,12,26,12,tzinfo=timezone.utc)
        price=built-timedelta(minutes=5)
        news=built-timedelta(minutes=25)
        assets=['BTC']+[f'S{i}' for i in range(10)]
        analysis=built-timedelta(hours=3)
        market=dict(built_at=built.isoformat(),refresh=dict(recorded_at=analysis.isoformat(),slot='v2:test/0',run_id='123'),registry=dict(venue_notices=[
            dict(symbol=s,state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.com/')
            for s in assets]),latest_tickers={s:dict(source_url=MARKET_TICKERS,time=price.isoformat(),
                retrieved_at=(built-timedelta(minutes=1)).isoformat(),change_24h=.01,value=100)
                for s in assets})
        index=dict(version=1,checked_at=news.isoformat(),sources={})
        for lang in ('ja','en'):
            html=summary(market,index,lang)
            self.assertIn('data-observation="btc-price"',html)
            self.assertIn('data-observation="breadth"',html)
            self.assertIn('data-observation="news"',html)
            self.assertIn('data-observation="analysis"',html)
            self.assertIn(f'datetime="{analysis.isoformat()}"',html)
            self.assertIn('11/11',html)
            self.assertIn(f'datetime="{price.isoformat()}"',html)
            self.assertIn(f'datetime="{news.isoformat()}"',html)
            self.assertNotIn(f'datetime="{built.isoformat()}"',html)
        market['latest_tickers']['BTC']['source_url']='https://example.invalid'
        self.assertNotIn('data-observation="btc-price"',summary(market,index,'en'))
        self.assertNotIn('data-observation="news"',summary(market,{'checked_at':news.isoformat()},'en'))

    def test_compact_native_links_and_shortcuts(self):
        for lang in ('ja','en'):
            html=compact_links(lang,[(f'/a{i}/',f'Link {i}') for i in range(9)])
            self.assertIn('data-primary-count="2"',html)
            self.assertIn('data-more-count="7"',html)
            self.assertIn('<details ',html)
            self.assertNotIn('<details open',html)
            for i in range(9):self.assertEqual(html.count(f'href="/a{i}/"'),1)
            self.assertNotIn('reader-more',compact_links(lang,[('/one/','one')]))
            nav=home_shortcuts(lang)
            self.assertIn('data-home-jump="prices" href="#market-table"',nav)
            self.assertIn('data-home-jump="research" href="#research-links"',nav)
