import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci.answers import quantum_comparison
from ci.market_topics import QUANTUM
from ci.policy import RESEARCH_CORRECTIONS
from ci.search_pages import japan_listing_report, price_move_report, write_news_pages
from ci.sources import MARKET_TICKERS
from ci.site import PRODUCTION_ORIGIN, SITEMAP_MIRROR, SITEMAP_XML_MIRROR, market_basics, metadata, price_fallback, saved_cap_ranking, write_quantum_pages


class Metadata(unittest.TestCase):
    def test_public_home_has_one_primary_heading_and_localized_panel_headings(self):
        from html.parser import HTMLParser
        import re
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_PUBLIC_BUILD':'1', 'CI_SITE_ORIGIN':PRODUCTION_ORIGIN,
            'CI_ADSENSE_PUBLISHER':'', 'CI_CF_WEB_ANALYTICS_TOKEN':''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output)
            for language, file in (('ja','index.html'), ('en','en/index.html')):
                page=(output/file).read_text()
                h1=re.findall(r'<h1(?:\s[^>]*)?>([^<]+)</h1>',page)
                self.assertEqual(h1,['仮想通貨・暗号資産の価格一覧' if language=='ja' else 'Crypto prices in Japan'])
                for id, ja, en in [('directory','銘柄一覧','Assets'),('signals','市場分析','Market analysis'),('profiles','通貨紹介','Asset guide'),('news','ニュース','News'),('about','出典・利用条件','Sources and terms')]:
                    self.assertIn(f'aria-labelledby="{id}-heading"',page)
                    self.assertIn(f'id="{id}-heading" class="tab-heading" data-ja="{ja}" data-en="{en}">{ja if language=="ja" else en}</h2>',page)

    def test_initial_market_basics_uses_official_sources_and_live_guide_paths(self):
        from ci.explainer_guides import PATHS
        for language, base in (('ja', '/'), ('en', '/en/')):
            guide = PATHS['japan-crypto-spot-check'][language]
            rows = (guide, base + 'price-move-research/')
            section = market_basics(language, rows)
            self.assertIn('id="market-basics"', section)
            self.assertNotIn('<details', section)
            self.assertNotIn('<script', section)
            self.assertEqual(section.count('<dt>'), 4)
            self.assertIn('https://www.boj.or.jp/about/education/oshiete/money/c27.htm', section)
            self.assertIn('https://www.fsa.go.jp/policy/virtual_currency/index.html', section)
            self.assertIn(f'href="{guide}"', section)
            self.assertIn(f'href="{base}price-move-research/"', section)
            self.assertNotIn('japan-crypto-listings/', section)
            self.assertNotIn('crypto-volume-spike/', section)
            self.assertIn('15,225', section)
            self.assertIn('+1.5%', section)
            self.assertIn('架空例' if language == 'ja' else 'Hypothetical example', section)
            self.assertNotIn('href="' + guide + '"', market_basics(language, ()))

    def test_embedded_news_only_receipt_keeps_clock_and_diagnostics(self):
        from ci.site import saved_news_snapshot,news_saved_projection
        raw=dict(version=1,checked_at='2026-12-27T12:41:22+00:00',sources={'feed':{'status':'observed'}},
                 edition=[],quantum={'assets':{}},scheduled_history=[{'run_id':str(i)} for i in range(15)],
                 market={'price':{'BTC':1}},post_material={'example':1})
        saved=saved_news_snapshot(raw);projection=news_saved_projection(saved)
        self.assertEqual(projection['checked_at'],raw['checked_at'])
        self.assertEqual(projection['index']['sources'],raw['sources'])
        self.assertEqual(projection['index']['edition'],raw['edition'])
        self.assertEqual(projection['index']['scheduled_history'],raw['scheduled_history'][-12:])
        self.assertNotIn('market',projection['index'])
        self.assertNotIn('post_material',projection['index'])
        self.assertEqual(news_saved_projection(dict(saved,checked_at='different'))['state'],'unavailable')
        too_big=dict(raw,sources={'large':{'item':'x'*300000}})
        self.assertEqual(news_saved_projection(saved_news_snapshot(too_big))['state'],'unavailable')
    def test_saved_news_snapshot_preserves_original_checked_at(self):
        from ci.site import saved_news_snapshot
        raw={'version':1,'checked_at':'2026-12-27T12:41:22.429800+00:00','sources':{'feed':{'status':'observed'}},'edition':[]}
        self.assertEqual(saved_news_snapshot(raw),{'version':1,'state':'saved_observation','checked_at':raw['checked_at'],'index':raw})
        self.assertEqual(saved_news_snapshot({}),{'version':1,'state':'unavailable','checked_at':None,'index':None})

    def test_saved_cap_rank_same_provider_and_valid_time_value(self):
        q=dict(cap_usd=1000,amount_usd=10,reported_circulating=100,time='2026-12-22T06:00:00+00:00',retrieved_at='2026-12-22T06:01:00+00:00',source_url=MARKET_TICKERS)
        eligible=dict(state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.invalid/')
        syms=('BTC','XRP','SOL','ETH','ADA','DOGE')
        market=dict(built_at='2026-12-22T06:02:00+00:00',
            registry={'venue_notices':[dict(eligible,symbol=s) for s in syms]},
            latest_tickers={'BTC':q,'XRP':dict(q,cap_usd=2000,reported_circulating=200),
                'SOL':dict(q,source_url='https://example.invalid/'),'ETH':dict(q,reported_circulating=999),
                'ADA':dict(q,time='2026-12-22T06:03:00+00:00'),'OTHER':q})
        for lang in ('ja','en'):
            html=saved_cap_ranking(market,lang,[s.lower() for s in (*syms,'OTHER')])
            self.assertIn('data-cap-count="2" data-eligible-count="6"',html)
            self.assertLess(html.index('data-saved-cap-symbol="XRP"'),html.index('data-saved-cap-symbol="BTC"'))
            self.assertEqual(html.count('data-saved-cap-symbol='),2)
            self.assertIn('$2,000',html)
            self.assertNotIn('data-saved-cap-symbol="OTHER"',html)
        self.assertEqual(saved_cap_ranking(market,'ja',['sol','eth','ada']),'')
    def test_saved_price_fallback_has_dated_eligible_provider_quotes_only(self):
        quote = dict(value=12345678.9, time='2026-12-22T06:00:00+00:00', retrieved_at='2026-12-22T06:01:00+00:00', source_url=MARKET_TICKERS)
        eligibility = dict(state='spot_modes_listed', modes=['dealer'], retail_account_source_url='https://example.invalid/')
        market = dict(built_at='2026-12-22T06:02:00+00:00',registry={'venue_notices': [dict(eligibility, symbol=symbol)
                                                for symbol in ('BTC', 'XRP', 'SOL')]},
                      latest_tickers=dict(BTC=quote, ETH=quote,
                                         XRP=dict(quote, source_url='https://example.invalid/'),
                                         SOL=dict(quote, value=float('nan'))))
        for language, path, stamp in (('ja', '/assets/btc/', '2026-12-22 15:00 JST'),
                                      ('en', '/en/assets/btc/', '2026-12-22 06:00 UTC')):
            result = price_fallback(market, language, ['btc', 'eth', 'xrp', 'sol'])
            self.assertIn('<section id="saved-market-prices"',result)
            self.assertIn('<noscript>', result)
            self.assertLess(result.index('<table>'),result.index('<noscript>'))
            self.assertIn(path, result)
            self.assertIn('¥12,345,700', result)
            self.assertIn(stamp, result)
            self.assertNotIn('>ETH<', result)
            self.assertNotIn('>XRP<', result)
            self.assertNotIn('>SOL<', result)
        self.assertEqual(price_fallback(market, 'ja', ['xrp']), '')
        market['latest_tickers']['BTC']['retrieved_at']='2026-12-22T05:59:00+00:00'
        self.assertEqual(price_fallback(market,'ja',['btc']),'')

    def test_saved_price_list_contains_all_and_only_valid_observations(self):
        q=dict(value=2.5,time='2026-12-22T06:00:00+00:00',retrieved_at='2026-12-22T06:01:00+00:00',source_url=MARKET_TICKERS)
        eligible=dict(state='spot_modes_listed',modes=['dealer'],retail_account_source_url='https://example.invalid/')
        symbols=('BTC','ABC','XYZ','SOL','MISSING')
        registry={'operators':[], 'venue_notices':[dict(eligible,symbol=s) for s in symbols]}
        market=dict(built_at='2026-12-22T06:02:00+00:00',registry=registry,
                    latest_tickers={'BTC':q,'ABC':q,'XYZ':q,'SOL':dict(q,value=0),'MISSING':dict(q,source_url='https://example.invalid/'),'OTHER':q})
        for lang in ('ja','en'):
            html=price_fallback(market,lang,[s.lower() for s in (*symbols,'OTHER')])
            self.assertIn('data-saved-count="3" data-eligible-count="5"',html)
            self.assertIn('id="saved-market-more"',html)
            self.assertEqual(html.count('data-saved-symbol='),3)
            self.assertLess(html.index('data-saved-symbol="BTC"'),html.index('id="saved-market-more"'))
            self.assertLess(html.index('data-saved-symbol="ABC"'),html.index('data-saved-symbol="XYZ"'))
            self.assertNotIn('data-saved-symbol="MISSING"',html)
            self.assertNotIn('data-saved-symbol="OTHER"',html)

    def test_news_pages_render_dated_original_sources_in_both_languages(self):
        release = dict(url='https://example.invalid/news', published_at='2026-12-19T12:00:00Z',
                       title=['新しい公式発表', 'A new official announcement'],
                       change=['確認した内容', 'What changed'], why=['影響の説明', 'Why it matters'])
        market = dict(built_at='2026-12-20T00:00:00Z',
                      news=dict(items=[release, dict(release, url='https://example.invalid/old',
                                                     published_at='2026-11-01')]))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_news_pages(output, PRODUCTION_ORIGIN, True, market, {})
            ja = (output / 'news/index.html').read_text()
            en = (output / 'en/news/index.html').read_text()
            self.assertIn('確認した内容', ja)
            self.assertIn('Why it matters', en)
            self.assertIn('https://example.invalid/news', en)
            self.assertNotIn('https://example.invalid/old', en)
            self.assertIn('"CollectionPage"', en)

    def test_chart_only_btc_fallback_omits_filled_and_open_days(self):
        from datetime import date, datetime, timedelta, timezone
        from ci.history import parse_btc_chart_fallback, collect_btc_chart_fallback
        from ci.build import write_histories
        first=date(2026,11,1)
        last=first+timedelta(days=39)
        payload=dict(first_date=first.isoformat(),last_date=last.isoformat(),
                     window_first_date=first.isoformat(),window_last_date=last.isoformat(),
                     count=40,observed_count=39,forward_filled_days=1,forward_filled_indices=[5],
                     page=dict(total=40,offset=0,returned=40,has_more=False),prices_usd=[100+i for i in range(40)])
        now=datetime.combine(last,datetime.min.time(),tzinfo=timezone.utc)
        body=json.dumps(payload).encode()
        rows=parse_btc_chart_fallback(body,now)
        self.assertEqual(len(rows),38)
        self.assertNotIn(105,[x['close'] for x in rows])
        self.assertEqual(rows[-1]['end'],int(now.timestamp()))
        with patch('ci.market.get',return_value=(body,now.isoformat())):
            chart=collect_btc_chart_fallback(now)
            self.assertTrue(chart['BTC']['display_only'])
            self.assertEqual(chart['BTC']['publisher'],'The Bitcoin Time Machine')
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)
            primary={}
            write_histories(output,primary)
            write_histories(output,chart,'chart-history')
            self.assertEqual(primary,{})
            self.assertTrue((output/'chart-history/BTC.json').is_file())
            self.assertFalse((output/'history/BTC.json').exists())
            self.assertEqual(chart['BTC']['history_path'],'chart-history/BTC.json')
        payload['page']['has_more']=True
        with self.assertRaises(ValueError):
            parse_btc_chart_fallback(json.dumps(payload).encode(),now)

    def test_home_social_preview_is_bilingual_and_has_a_real_image(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1',
            'CI_ADSENSE_PUBLISHER': '', 'CI_ADSENSE_GUIDE_SLOT': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output)
            for lang, path in [('ja', 'index.html'), ('en', 'en/index.html')]:
                page = (output / path).read_text()
                self.assertIn(f'property="og:image" content="{PRODUCTION_ORIGIN}/og-{lang}.jpg"', page)
                self.assertIn('name="twitter:card" content="summary_large_image"', page)
                with Image.open(Path('web') / f'og-{lang}.jpg') as img:
                    self.assertEqual(img.size, (1200, 630))

    def test_only_production_robots_advertises_the_independent_sitemap(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1',
            'CI_ADSENSE_PUBLISHER': '', 'CI_ADSENSE_GUIDE_SLOT': '', 'CI_CF_WEB_ANALYTICS_TOKEN': ''
        }):
            output = Path(directory)
            home = Path('web/index.html').read_bytes()
            (output / 'index.html').write_bytes(home)
            metadata(output)
            from PIL import Image
            with Image.open(output / 'favicon.ico') as icon:
                self.assertEqual(icon.size, (64, 64))
            self.assertIn('href="/favicon.ico"', (output / 'index.html').read_text())
            self.assertIn(f'Sitemap: {PRODUCTION_ORIGIN}/sitemap-index.xml\n', (output / 'robots.txt').read_text())
            self.assertIn(f'Sitemap: {SITEMAP_XML_MIRROR}\n', (output / 'robots.txt').read_text())
            self.assertIn(f'Sitemap: {SITEMAP_MIRROR}\n', (output / 'robots.txt').read_text())
            (output / 'index.html').write_bytes(home)
            with patch.dict('os.environ', {'CI_PUBLIC_BUILD':'0'}):
                metadata(output)
            self.assertEqual((output / 'robots.txt').read_text(), 'User-agent: *\nDisallow: /\n')

    def test_listing_dataset_uses_same_deduped_evidence_and_real_download(self):
        import csv
        from ci.search_pages import (listing_evidence_rows, write_listing_evidence_csv,
                                     listing_dataset, LISTING_FIELDS)
        reg={'source_url':'https://example.test/fsa','retrieved_at':'2026-12-22T00:00:00+00:00',
             'venue_notices':[
                 {'symbol':'BTC','operator_id':'a','modes':['order_book','dealer'],
                  'reviewed_at':'2026-12-21','retail_account_reviewed_at':'2026-12-22',
                  'source_url':'https://example.test/list','retail_account_source_url':'https://example.test/account'},
                 {'symbol':'BTC','operator_id':'a','modes':['order_book'],
                  'reviewed_at':'2026-12-20','retail_account_reviewed_at':'2026-12-22',
                  'retail_account_source_url':'https://example.test/account'},
                 {'symbol':'ETH','operator_id':'b','modes':['order_book'],
                  'reviewed_at':'2026-12-22'}]}
        rows=list(listing_evidence_rows(reg,['btc','eth'],PRODUCTION_ORIGIN))
        self.assertEqual(rows[0][:7],('BTC','documented',1,1,1,0,'2026-12-22'))
        self.assertEqual(rows[1][:7],('ETH','not_documented','','','','',''))
        self.assertIn('https://example.test/list',rows[0][-2])
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)
            write_listing_evidence_csv(output,reg,['btc','eth'],PRODUCTION_ORIGIN)
            with (output/'japan-spot-evidence.csv').open(encoding='utf-8-sig') as fp:
                read=list(csv.DictReader(fp))
            self.assertEqual(tuple(read[0]),LISTING_FIELDS)
            self.assertEqual(read[0]['documented_operator_count'],'1')
            self.assertEqual(read[1]['documented_operator_count'],'')
        for lang in ['ja','en']:
            schema=listing_dataset(reg,lang,PRODUCTION_ORIGIN)
            self.assertEqual(schema['distribution']['contentUrl'],PRODUCTION_ORIGIN+'/japan-spot-evidence.csv')
            self.assertEqual(schema['@id'],PRODUCTION_ORIGIN+'/japan-crypto-listings/#dataset')

    def test_search_reports_distinguish_missing_spot_evidence_and_price_event_rates(self):
        registry = {
            'operators': [{'id': 'operator', 'name': 'Example', 'assets': {'BTC': 'Bitcoin', 'ETH': 'Ether'}}],
            'source_url': 'https://example.com/register',
            'retail_evidence': {'by_operator': {'operator': 1}, 'documented_symbols': 1,
                                'documented_reported_pairs': 1, 'reported_pairs': 2},
            'venue_notices': [{'symbol': 'BTC', 'operator_id': 'operator', 'modes': ['dealer'],
                               'reviewed_at': '2026-12-03', 'retail_account_reviewed_at': '2026-12-04',
                               'retail_account_source_url': 'https://example.com/account'}],
        }
        listing = japan_listing_report(registry, ['btc', 'eth'], 'en')
        self.assertIn('/en/assets/btc/#spot-access">BTC</a></th><td>1</td><td>Dealer', listing)
        self.assertIn('/en/assets/eth/#spot-access">ETH</a></th><td>—</td><td>—', listing)
        self.assertIn('data-listing-operators="BTC"', listing)
        self.assertIn('Documented operators for BTC', listing)
        self.assertIn('<strong>Example</strong>', listing)
        self.assertIn('https://example.com/account', listing)
        self.assertNotIn('data-listing-operators="ETH"', listing)
        ja_listing = japan_listing_report(registry, ['btc', 'eth'], 'ja')
        self.assertIn('BTCを取り扱う確認済み業者', ja_listing)
        self.assertIn('id="listing-filter" hidden', ja_listing)
        self.assertIn('src="/listing-filter.mjs"', ja_listing)
        self.assertIn('data-listing-search-text="BTC Bitcoin"', listing)
        self.assertIn('id="listing-assets"', listing)
        self.assertIn('data-listing-symbol="BTC" data-listing-mode="dealer_only"', listing)
        self.assertIn('data-listing-symbol="ETH" data-listing-mode="unconfirmed"', listing)
        self.assertIn('id="listing-mode-summary"', listing)
        self.assertIn('data-mode-count-group="dealer_only" data-mode-count="1"', listing)
        self.assertIn('data-mode-count-group="unconfirmed" data-mode-count="1"', listing)
        self.assertIn('id="listing-mode"', ja_listing)
        self.assertIn('id="listing-operator"', ja_listing)
        self.assertIn('data-listing-operator-mode="dealer_only"', listing)
        self.assertIn('data-listing-operator-id=',listing)
        self.assertIn('<option value="book">', ja_listing)
        from ci.live import verify_listing_modes,verify_listing_operator_modes
        from ci.search_pages import listing_evidence_rows,multi_asset_evidence
        exact=multi_asset_evidence(registry['venue_notices'],registry['operators'],['btc','eth'])
        for page in (listing,ja_listing):
            self.assertEqual(verify_listing_operator_modes(page,exact),1)
        with self.assertRaises(ValueError):
            verify_listing_operator_modes(listing.replace('data-listing-operator-mode="dealer_only"','data-listing-operator-mode="both"'),exact)
        evidence_rows = [[str(v) for v in row] for row in listing_evidence_rows(
            registry, ['btc', 'eth'], PRODUCTION_ORIGIN)]
        verify_listing_modes(listing, evidence_rows, 'en')
        verify_listing_modes(ja_listing, evidence_rows, 'ja')
        for page in (listing, ja_listing):
            self.assertLess(page.index('id="listing-filter"'), page.index('id="listing-mode-summary"'))
            self.assertLess(page.index('id="listing-assets"'), page.index('id="listing-research-context"'))
            self.assertIn('href="#registered-operators"', page)
        with self.assertRaises(ValueError):
            verify_listing_modes(listing.replace('id="listing-research-context"', 'id="missing-context"'), evidence_rows, 'en')
        with self.assertRaises(ValueError):
            verify_listing_modes(listing.replace('data-listing-mode="dealer_only"', 'data-listing-mode="both"'), evidence_rows, 'en')
        with self.assertRaises(ValueError):
            verify_listing_modes(listing.replace('data-mode-count-group="dealer_only" data-mode-count="1"', 'data-mode-count-group="dealer_only" data-mode-count="0"'), evidence_rows, 'en')


        groups = {'matched': {'count': 5, 'tails': {10: {'up': {'hits': 2}}, 20: {'down': {'hits': 1}}}},
                  'comparison': {'count': 0, 'tails': {}}}
        signals = {'rules': {'CI-S01': ('出来高急増', 'Volume surge')}, 'spike_research': {
            'replication': {'eligible_pattern_windows': 0, 'compared_tails': 1, 'replicated_tails': 0},
            'split': 1782864000, 'cutoff': 1797533092, 'minimum_per_group_per_period': 10,
            'patterns': [{'rules': ['CI-S01'], 'horizons': [{'hours': 168, 'early': groups, 'late': groups}]}],
        }}
        report = price_move_report({'signals': signals}, 'en')
        self.assertIn('<th scope="row">Volume surge</th><td>2/5 · —</td><td>1/5 · —</td>', report)
        self.assertIn('data-replicated="0"', report)

    def test_operator_verification_uses_exact_entity_and_dated_notice_not_safety_claim(self):
        from ci.operators import HISTORICAL_NOTICES
        from ci.search_pages import dated_operator_notices, operator_verification_guide, operator_identity_cell
        operators = [
            {'id': '4010401125234', 'name': 'Gate Japan株式会社', 'assets': {},
             'official_url': 'https://www.gate.com/ja-jp/about-us',
             'historical_notice': dict(HISTORICAL_NOTICES['4010401125234'])},
            {'id': '4010001173138', 'name': 'Coinbase株式会社', 'assets': {},
             'historical_notice': dict(HISTORICAL_NOTICES['4010001173138'])},
            {'id': '1234567890123', 'name': 'Gate Japan (unrelated fixture)', 'assets': {},
             'historical_notice': dict(HISTORICAL_NOTICES['4010401125234'])},
        ]
        registry = {'source_url': 'https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx',
                    'observed_at': '令和８年11月30日現在'}
        for lang in ('ja', 'en'):
            guide = operator_verification_guide(registry, lang)
            history = dated_operator_notices(operators, lang)
            self.assertIn('id="operator-verification"', guide)
            self.assertIn('令和８年11月30日現在', guide)
            for url in (registry['source_url'], 'https://www.fsa.go.jp/policy/virtual_currency02/index.html',
                        'https://www.fsa.go.jp/receipt/soudansitu/advice05.html', 'https://jvcea.or.jp/member/'):
                self.assertIn(url, guide)
            self.assertEqual(guide.count('<li>'), 3)
            self.assertIn('4010401125234', operator_identity_cell(operators[0], lang))
            self.assertIn('4010401125234', history)
            self.assertIn('4010001173138', history)
            self.assertNotIn('1234567890123', history)
            self.assertIn(HISTORICAL_NOTICES['4010401125234']['source_url'], history)
            self.assertIn('c0ban', history)
            self.assertNotIn('unrelated fixture', history)
            self.assertEqual(dated_operator_notices([dict(operators[0], historical_notice={})],lang), '')
            self.assertEqual(dated_operator_notices([dict(operators[0], historical_notice={
                **operators[0]['historical_notice'], 'source_url':'https://example.invalid'})],lang), '')
            if lang == 'ja':
                self.assertIn('倒産や資産流出を示す根拠ではありません', history)
                self.assertIn('2026年12月25日', guide)
            else:
                self.assertIn('not evidence of insolvency or asset loss', history)
                self.assertIn('December 25, 2026', guide)

    def test_web_analytics_is_opt_in_and_disclosed(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_PUBLIC_BUILD': '1',
            'CI_CF_WEB_ANALYTICS_TOKEN': 'a' * 32, 'CI_ADSENSE_PUBLISHER': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('data-en="Crypto prices in Japan">Crypto prices in Japan</h1>', page)
            self.assertIn('https://static.cloudflareinsights.com/beacon.min.js', page)
            self.assertIn('https://cloudflareinsights.com/cdn-cgi/rum', page)
            self.assertIn('Cloudflare Web Analytics', (output / 'en/privacy/index.html').read_text())
            self.assertNotIn('pagead2', page)

    def test_adsense_verification_matches_ads_txt_without_loading_ads(self):
        registry = {'operators': [{'id': 'example', 'name': 'Example', 'assets': {'BTC': 'Bitcoin'}}],
                    'venue_notices': []}
        publisher = 'pub-1234567890123456'
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': publisher,
            'CI_ADSENSE_GUIDE_SLOT': '', 'CI_CF_WEB_ANALYTICS_TOKEN': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output, registry)
            for route in ('index.html', 'en/index.html', 'assets/btc/index.html', 'en/assets/btc/index.html'):
                page = (output / route).read_text()
                self.assertEqual(page.count(f'name="google-adsense-account" content="ca-{publisher}"'), 1)
                self.assertNotIn('adsbygoogle', page)
            self.assertEqual((output / 'ads.txt').read_text(), f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n')

    def test_adsense_home_routes_require_ready_site_and_published_cmp(self):
        settings = {
            'CI_SITE_ORIGIN': PRODUCTION_ORIGIN, 'CI_PUBLIC_BUILD': '1',
            'CI_ADSENSE_PUBLISHER': 'pub-1234567890123456', 'CI_ADSENSE_HOME_SLOT': '1234567890',
            'CI_ADSENSE_SITE_READY': '1', 'CI_ADSENSE_REGIONS': 'jp-europe',
        }
        base_routes = json.loads(Path('web/_routes.json').read_bytes())['include']
        for cmp_is_published, routes in [('0', base_routes), ('1', [*base_routes, '/', '/en/'])]:
            with self.subTest(cmp_is_published=cmp_is_published), tempfile.TemporaryDirectory() as directory, patch.dict(
                'os.environ', settings | {'CI_ADSENSE_CMP_PUBLISHED': cmp_is_published}
            ):
                output = Path(directory)
                for file in ('index.html', '_routes.json'):
                    (output / file).write_bytes(Path('web', file).read_bytes())
                metadata(output)
                self.assertEqual(json.loads((output / '_routes.json').read_bytes())['include'], routes)
                self.assertNotIn('adsbygoogle.js', (output / 'index.html').read_text())
                self.assertEqual('policies.google.com/technologies/partner-sites' in
                                 (output / 'en/privacy/index.html').read_text(), cmp_is_published == '1')

    def test_static_guides_are_bilingual_and_linked_from_index_and_sitemap(self):
        registry = {'operators': [{'id':'example', 'name':'Example', 'assets': {'BTC': 'ビットコイン', 'L-BTC': 'リキッドビットコイン'}}],
                    'venue_notices': [{'symbol':'BTC', 'operator_id':'example', 'source_url':'https://example.invalid/spot',
                                       'retail_account_source_url':'https://example.invalid/eligibility'}]}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            with patch.dict('os.environ', {'CI_SITE_ORIGIN': 'https://project.pages.dev',
                                           'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': ''}):
                slugs = metadata(output, registry)
            self.assertEqual(slugs, ['btc', 'l-btc'])
            japanese = (output / 'assets/btc/index.html').read_text()
            english = (output / 'en/assets/btc/index.html').read_text()
            self.assertIn('2008年の論文', japanese)
            self.assertIn('A 2008 paper', english)
            self.assertIn('https://bitcoin.org/bitcoin.pdf', english)
            self.assertIn('https://example.invalid/spot', japanese)
            self.assertIn('Official disclosures for individual access in Japan', english)
            self.assertIn('hreflang="ja" href="https://project.pages.dev/assets/btc/"', english)
            self.assertIn('<link rel="canonical" href="https://project.pages.dev/en/assets/btc/">', english)
            self.assertIn('"@type": "BreadcrumbList"', english)
            for terms_page, disclosure in (
                ('terms/index.html', '独立査読は実施していません'),
                ('en/terms/index.html', 'has not been independently peer reviewed'),
            ):
                terms = (output / terms_page).read_text()
                self.assertIn('id="research-policy"', terms)
                self.assertIn('id="research-corrections"', terms)
                self.assertIn(disclosure, terms)
                self.assertIn(f'href="{RESEARCH_CORRECTIONS}"', terms)
            self.assertNotIn('noindex', english)
            self.assertIn('href="/en/assets/btc/"', (output / 'en/assets/index.html').read_text())
            self.assertIn('https://project.pages.dev/en/assets/l-btc/', (output / 'sitemap.xml').read_text())
            directory=(output/'assets/index.html').read_text()
            self.assertIn('id="asset-directory-query"',directory)
            self.assertIn('data-directory-symbol="L-BTC"',directory)
            self.assertIn('src="/asset-directory-search.mjs"',directory)
            self.assertIn('Sitemap: https://project.pages.dev/sitemap-index.xml', (output / 'robots.txt').read_text())
            self.assertNotIn(SITEMAP_MIRROR, (output / 'robots.txt').read_text())
            self.assertNotIn(SITEMAP_XML_MIRROR, (output / 'robots.txt').read_text())

    def test_quantum_comparison_links_to_evidence_and_corrections_in_each_language(self):
        market = {'news': {'topics': [QUANTUM]}}
        for language, base in (('ja', '/'), ('en', '/en/')):
            with self.subTest(language=language):
                summary = quantum_comparison(market, language)
                self.assertIn(f'href="{base}quantum-readiness/#quantum-evidence"', summary)
                self.assertNotIn('NIST IR 8547', summary)
                self.assertNotIn('datetime="2026-12-05"', summary)
                comparison = quantum_comparison(market, language, as_table=True)
                self.assertIn(f'href="{base}terms/#research-policy"', comparison)
                self.assertIn(f'href="{RESEARCH_CORRECTIONS}"', comparison)
                for row in QUANTUM['rows']:
                    self.assertIn(f'href="{row["url"]}"', comparison)
                self.assertIn('href="https://ethereum.org/roadmap/security/quantum-resistance/"', comparison)
                self.assertIn('<time datetime="2026-12-05">', comparison)
                self.assertIn(f'href="{base}#about/monitoring"', comparison)

    def test_quantum_topic_has_language_alternates_and_citable_rows(self):
        market = {'news': {'topics': [QUANTUM]}}
        domain = 'https://project.pages.dev'
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            paths = write_quantum_pages(output, domain, True, market)
            self.assertEqual(paths, ['/quantum-readiness/', '/en/quantum-readiness/'])
            for path, alternate in zip(paths, reversed(paths)):
                page = (output / path.strip('/') / 'index.html').read_text()
                self.assertIn(f'rel="canonical" href="{domain}{path}"', page)
                self.assertIn(f'href="{domain}{alternate}"', page)
                self.assertIn('<table class="quantum-table">', page)
                self.assertNotIn('noindex', page)
                for row in QUANTUM['rows']:
                    self.assertIn(f'id="{row["symbol"].lower()}"', page)
                    self.assertIn(f'href="{row["url"]}"', page)
                    for key in ('priority_url', 'engineering_url'):
                        if key in row:
                            self.assertIn(f'href="{row[key]}"', page)

    def test_english_route_does_not_remove_noindex_or_load_ads(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            with patch.dict('os.environ', {'CI_SITE_ORIGIN': 'https://project.pages.dev', 'CI_ADSENSE_PUBLISHER': ''}):
                metadata(output)
            page = (output / 'en/index.html').read_text()
            self.assertIn('<html lang="en">', page)
            self.assertIn('src="/home-opening.mjs"', page)
            self.assertIn('content="noindex,nofollow"', page)
            self.assertIn('https://project.pages.dev/en/', (output / 'sitemap.xml').read_text())
            self.assertNotIn('pagead2', page)
            self.assertIn('<html lang="en">', (output / 'en/privacy/index.html').read_text())
            self.assertIn('https://project.pages.dev/en/terms/', (output / 'sitemap.xml').read_text())
            self.assertNotIn('google.com, pub-', (output / 'ads.txt').read_text())

    def test_core_and_plain_text_sitemaps_are_subsets_and_alternatives(self):
        from xml.etree import ElementTree

        domain = 'https://project.pages.dev'
        registry = {'operators': [{'id':'example', 'name':'Example', 'assets': {'BTC': 'ビットコイン', 'L-BTC': 'リキッドビットコイン'}}]}
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {
            'CI_SITE_ORIGIN': domain, 'CI_PUBLIC_BUILD': '1', 'CI_ADSENSE_PUBLISHER': ''
        }):
            output = Path(directory)
            (output / 'index.html').write_bytes(Path('web/index.html').read_bytes())
            metadata(output, registry)
            def urls(name):
                return {loc.text for loc in ElementTree.parse(output / name).findall('.//{*}loc')}
            full = urls('sitemap.xml')
            self.assertEqual(full, set((output / 'sitemap.txt').read_text().splitlines()))
            core = urls('sitemap-core.xml')
            self.assertLess(core, full)
            self.assertIn(domain + '/en/assets/btc/', core)
            self.assertNotIn(domain + '/en/assets/l-btc/', core)
            children = ('sitemap-pages.xml', 'sitemap-assets-ja.xml', 'sitemap-assets-en.xml')
            self.assertEqual(urls('sitemap-index.xml'), {f'{domain}/{child}' for child in children})
            groups = [urls(child) for child in children]
            self.assertEqual(set.union(*groups), full)
            self.assertEqual(sum(map(len, groups)), len(full))
            self.assertEqual(groups[1], {domain + '/assets/btc/', domain + '/assets/l-btc/'})
            self.assertEqual(groups[2], {domain + '/en/assets/btc/', domain + '/en/assets/l-btc/'})
            self.assertIn('href="/en/assets/l-btc/">Next asset L-BTC', (output / 'en/assets/btc/index.html').read_text())
