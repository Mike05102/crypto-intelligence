import tempfile
import shutil
import subprocess
import unittest
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from copy import deepcopy

from ci.explainer_guides import ANNUAL_RECORD_PATHS, annual_records_teaser, GUIDE_ROUTES, PATHS, SLUGS, crosslinks, write_explainers, published_currency_example, aligned_currency_comparison, minimum_order_comparison, observed_minimum_order_values, jpy_withdrawal_comparison, annual_trade_records, stablecoin_transfers
from ci.seo_audit import Page
from ci.sources import ECB_FX, KEYHOLE, SPECTRUM_LIVE

ORIGIN = 'https://crypto-intelligence.pages.dev'


class ExplainerGuideTests(unittest.TestCase):

    def test_stablecoin_transfers(self):
        ja, en = (stablecoin_transfers(lang) for lang in ('ja','en'))
        for section in (ja,en):
            self.assertEqual(section.count('<tr>'), 4)
            self.assertEqual(section.count('<a href='), 6)
            self.assertIn('999,999,999 JPYSC', section)
            self.assertIn('0.000000000000000001 JPYSC',section)
            self.assertIn('manual-ex_electric-payment-instrument.pdf#page=12',section)
            self.assertIn('https://www.sbivc.co.jp/newsview/antclunyhe', section)
            self.assertIn('https://www.sbivc.co.jp/faqs/content/a-xap5i2387', section)
        self.assertIn('現在は入出庫不可', ja)
        self.assertIn('XRPL未対応', ja)
        self.assertIn('1月6日16時頃の開始予定', ja)
        self.assertIn('No transfers yet', en)
        self.assertIn('XRPL not supported', en)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_explainers(root, ORIGIN, True, True)
            for lang in ('ja','en'):
                route = PATHS[SLUGS[2]][lang]
                html = (root / route.lstrip('/') / 'index.html').read_text()
                self.assertEqual(html.count('id="stablecoin-transfers"'), 1)
                self.assertIn('href="#stablecoin-transfers"', html)
                self.assertIn('id="annual-trade-records"', html)
                self.assertIn('id="round-trip-cost"', html)


    def test_annual_trade_records(self):
        ja, en = (annual_trade_records(lang) for lang in ('ja','en'))
        for section in (ja, en):
            self.assertEqual(section.count('<tr>'), 15)
            self.assertEqual(section.count('<a href='), 23)
            self.assertIn('annual-trade-records', section)
            self.assertIn('https://www.nta.go.jp/publication/pamph/shotoku/kakuteishinkokukankei/kasoutuka/', section)
            self.assertIn('https://www.sbivc.co.jp/newsview/y-lpmkm6e', section)
            from xml.etree import ElementTree as ET
            rows = ET.fromstring(section.replace('<br>','<br/>')).findall('.//tbody/tr')
            self.assertEqual(len(rows),14)
            self.assertTrue(all(row.findall('.//a') for row in rows))
            for label,url in (('BitTrade','https://support.bittrade.co.jp/hc/ja/articles/360025740933'),('BTCBOX','https://support.btcbox.co.jp/hc/ja/articles/360000308401')):
                row=next(row for row in rows if row.find('th').text==label)
                self.assertEqual(len(row.findall('.//a')),2)
                self.assertIn(url,[a.get('href') for a in row.findall('.//a')])
                self.assertIn('2026', ''.join(row.itertext()))
            bn = next(row for row in rows if row.find('th').text=='Binance Japan')
            self.assertEqual(bn.find('.//a').get('href'),'https://www.binance.com/ja/support/faq/detail/990afa0a0a9341f78e7a9298a9575163')
            self.assertIn('7日間' if section is ja else 'seven days',''.join(bn.itertext()))
            mc = next(row for row in rows if ('メルコイン' in row.find('th').text or 'Mercoin' in row.find('th').text))
            self.assertEqual(mc.find('.//a').get('href'),'https://help.jp.mercari.com/guide/articles/1369/')
            self.assertIn('取引なし月' if section is ja else 'months without trades',''.join(mc.itertext()))
            okj = next(row for row in rows if row.find('th').text=='OKJ')
            self.assertEqual(len(okj.findall('.//a')),2)
            closed = next(row for row in rows if 'LINE BITMAX' in row.find('th').text)
            self.assertEqual(len(closed.findall('.//a')),1)
            self.assertIn('2026', ''.join(closed.itertext()))
            self.assertIn('https://help2.line.me/BitMax/?contentId=200000926&lang=ja', closed.find('.//a').get('href'))
            for official in ('https://www.rakuten-wallet.co.jp/news/2026/121801/',
                             'https://corp.zaif.jp/info/20261229-1',
                             'https://support.zaif.jp/hc/ja/articles/360017634874',
                             'https://support.bitbank.cc/hc/ja/articles/360016527753',
                             'https://support.okj.com/hc/ja/articles/59000199559321',
                             'https://support.okj.com/hc/ja/articles/59000177407257'):
                self.assertIn(official, section)
        self.assertIn('楽天ウォレットは1月上旬、Zaifは1月中旬〜下旬が提供予定', ja)
        self.assertIn('交付完了は未確認', ja)
        self.assertIn('PC推奨', ja)
        self.assertIn('現物売買損益を直接表示せず', ja)
        self.assertIn('spot trading P&amp;L is not shown directly', en)
        self.assertIn('Rakuten Wallet targets early January; Zaif schedules mid-to-late January', en)
        self.assertIn('issuance unconfirmed', en)
        self.assertIn('PC recommended', en)
        self.assertIn('スマホアプリ・スマホブラウザは不可', ja)
        self.assertIn('mobile apps and browsers are unsupported', en)
        self.assertIn('2027年1月上旬以降の予定', ja)
        self.assertIn('early January 2027 or later', en)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_explainers(root, ORIGIN, True, True)
            for lang in ('ja','en'):
                route = PATHS[SLUGS[2]][lang]
                html = (root / route.lstrip('/') / 'index.html').read_text()
                self.assertEqual(html.count('id="annual-trade-records"'), 1)
                self.assertEqual(html.count('href="#annual-trade-records"'), 1)
                self.assertLess(html.index('href="#annual-trade-records"'), html.index('id="transfer-cost-calculator"'))
                self.assertIn('id="round-trip-cost"', html)
                self.assertIn(annual_records_teaser(lang), html)
                self.assertNotIn(annual_trade_records(lang), html)
                self.assertNotIn('59000199559321', html)
                new_route = ANNUAL_RECORD_PATHS[lang]
                landing = (root / new_route.lstrip('/') / 'index.html').read_text()
                page=Page(landing)
                self.assertEqual(page.canonical,[ORIGIN+new_route])
                self.assertEqual(page.alternates,{'ja':ORIGIN+ANNUAL_RECORD_PATHS['ja'],
                                                 'en':ORIGIN+ANNUAL_RECORD_PATHS['en'],
                                                 'x-default':ORIGIN+ANNUAL_RECORD_PATHS['ja']})
                self.assertEqual(len(page.h1),1)
                self.assertIn(annual_trade_records(lang), landing)
                self.assertIn(new_route, Page(html).links)
                self.assertIn(route+'#annual-trade-records',page.links)
                self.assertNotIn('noindex', landing)
                self.assertIn('"dateModified": "2027-01-03"',landing)

    def test_expected_hreflang_and_context(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(set(write_explainers(root, ORIGIN, True, True)), GUIDE_ROUTES)
            for slug in SLUGS:
                paths = PATHS[slug]
                for lang, route in paths.items():
                    source = (root / route.lstrip('/') / 'index.html').read_text()
                    page = Page(source)
                    self.assertEqual(page.language, lang)
                    self.assertEqual(page.canonical, [ORIGIN + route])
                    self.assertEqual(page.alternates['ja'], ORIGIN + paths['ja'])
                    self.assertEqual(page.alternates['en'], ORIGIN + paths['en'])
                    self.assertEqual(len(page.h1), 1)
                    self.assertNotIn('noindex', source)
                    self.assertTrue(any(other_slug in link for link in page.links
                                        for other_slug in SLUGS if other_slug != slug))
                    if slug == SLUGS[1]:
                        self.assertIn(str((102 * 2 + 104 * 3) / 5), source)
                    if slug == SLUGS[2]:
                        self.assertIn('japan-crypto-listings/#spot-modes', source)
                        self.assertIn('1,099.50', source)
                        self.assertIn('1,298.50', source)
                        self.assertIn('599.55', source)
                        self.assertIn('400.45', source)
                        self.assertIn('/quote-cost.mjs', source)
                        self.assertEqual(source.count('data-cost-field='), 8)
                        self.assertIn('coin.z.com/jp/corp/guide/fees/', source)
                        self.assertIn('bitflyer.com/ja-jp/s/commission', source)
                        self.assertIn('id="official-spot-fees"', source)
                        self.assertIn('仮想通貨の手数料比較' if lang=='ja' else 'Japan Crypto Trading Fees',source)
                        for anchor in ('#official-spot-fees','#round-trip-cost','#historical-spread-evidence','#transfer-availability','#xrp-destination-tag'):
                            self.assertIn(anchor,page.links)
                        self.assertIn('id="transfer-availability"', source)
                        for section_id, source_url in (('gmo-sol-fee-change','https://coin.z.com/jp/news/2026/12/16895/'),('gmo-passkey-change','https://coin.z.com/jp/news/2026/12/16886/')):
                            self.assertEqual(source.count('id="'+section_id+'"'),1)
                            self.assertIn(source_url,source)
                        self.assertIn('2027年1月23日' if lang=='ja' else 'January 23, 2027',source)
                        self.assertIn('90円 → 50円' if lang=='ja' else '¥90 to ¥50',source)
                        self.assertIn('利用者ごとに' if lang=='ja' else 'account by account',source)
                        self.assertIn('https://coin.z.com/jp/corp/about/security/passkey/',source)
                        for anchor in ('fee-quick-links','transfer-cost-calculator','crypto-transfer-fees','jpy-price-sources'):
                            self.assertEqual(source.count('id="'+anchor+'"'),1)
                        self.assertLess(source.index('id="fee-quick-links"'),source.index('id="transfer-cost-calculator"'))
                        self.assertLess(source.index('id="transfer-cost-calculator"'),source.index('id="jpy-price-sources"'))
                        self.assertLess(source.index('id="transfer-cost-calculator"'),source.index('id="crypto-transfer-fees"'))
                        self.assertIn('#crypto-transfer-fees',page.links)
                        self.assertIn('id="xrp-destination-tag"', source)
                        for source_url in ('support.coin.z.com/hc/ja/articles/115012950248', 'bitflyer.com/ja-jp/faq/5-7', 'sbivc.co.jp/faqs/content/k90-e805d7c6', 'faq.coincheck.com/answer/685bcc1ed6e3ed45acbe6324', 'xrpl.org/docs/concepts/transactions/source-and-destination-tags'):
                            self.assertIn(source_url, source)
                        for term in ('bitflyer.com/ja-jp/faq/send_bitcoin', 'sbivc.co.jp/services/transfer', '685d3eaa9a7733bf8d59dee0', '696f0722ac700fe5e2dcc5b3', '2026年12月30日' if lang=='ja' else 'December 30, 2026'):
                            self.assertIn(term, source)
                        self.assertIn('分類AではBTC・ETHは送付対象、XRP・SOLは対象外' if lang=='ja' else 'BTC and ETH are listed for destination group A, but XRP and SOL are not',source)
                        self.assertIn('id="historical-spread-evidence"', source)
                        self.assertIn('tokei_20260930.pdf#page=35', source)
                        for observation in ('0.54', '12.85%', '0.08%', '1.05', '20.00%'):
                            self.assertIn(observation, source)
                        self.assertIn('www.sbivc.co.jp/services/fee', source)
                        self.assertIn('coincheck.com/ja/exchange/fee', source)
                        self.assertIn('BTC / ETH / XRP / DAI', source)
                        self.assertIn('ETC / IOST / FNCT', source)
                        self.assertIn('0.09%', source)
                        self.assertIn('0.10%', source)
                        self.assertIn('10–150', source)
                        self.assertIn('2026年12月27日' if lang == 'ja' else 'December 27, 2026', source)

    def test_xrp_currency_page_points_to_destination_tag_comparison(self):
        from ci.asset_pages import write_pages
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            registry = {'operators': [{'id': 'example', 'name': 'Example', 'assets': {'XRP': 'XRP'}}]}
            write_pages(root, ORIGIN, True, registry)
            for lang, prefix in (('ja', '/'), ('en', '/en/')):
                path = root / (prefix + 'assets/xrp/index.html').lstrip('/')
                rendered = path.read_text()
                self.assertIn(prefix + 'guides/japan-crypto-spot-check/#xrp-destination-tag', Page(rendered).links)
                self.assertIn('id="xrp-destination-tag-link"', rendered)

    def test_observed_fx_example_requires_aligned_exact_days_and_reconciled_values(self):
        def row(day, dollars, rate, fx_day=None):
            ending = datetime.combine(date.fromisoformat(day) + timedelta(days=1), datetime.min.time(), timezone.utc)
            return dict(day=day, fx_day=fx_day or day, end=int(ending.timestamp()), usd_price=dollars,
                        usd_per_eur=1.2, jpy_per_eur=rate*1.2, close=dollars*rate)
        points = [row('2026-12-16', 100, 150), row('2026-12-23', 105, 145)]
        series = {'ETH': {'source_urls': [KEYHOLE['eth.PriceUSD'], ECB_FX], 'rows': points}}
        for lang in ('ja', 'en'):
            html = published_currency_example(lang, series, ('eth',))
            self.assertIn('observed-fx-comparison', html)
            self.assertIn('+5.00%', html)
            self.assertIn('+1.50%', html)
            self.assertIn('-3.33%', html)
            self.assertIn('2026-12-16', html)
            self.assertIn('2026-12-23', html)
            self.assertIn('reference-fx.json', html)
            self.assertIn('crypto' + 'keyhole.com', html)
            self.assertIn('ecb.europa.eu', html)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_explainers(root, ORIGIN, True, True, reference_fx=series, slugs=('eth',))
            self.assertIn('observed-fx-comparison', (root / 'guides/japan-crypto-spot-check/index.html').read_text())
        for invalid in (
            dict(day='2026-12-22'), dict(fx_day='2026-12-24'), dict(fx_day='2026-12-14'),
            dict(close=15224), dict(usd_price=float('nan')), dict(end=points[1]['end']-1),
            dict(jpy_per_eur=0),
        ):
            corrupted = deepcopy(series)
            corrupted['ETH']['rows'][1].update(invalid)
            self.assertEqual(published_currency_example('ja',corrupted,('eth',)), '')
        repeated = deepcopy(series)
        repeated['ETH']['rows'].append(deepcopy(points[1]))
        self.assertEqual(published_currency_example('ja', repeated, ('eth',)), '')
        self.assertEqual(published_currency_example('ja', series, ('btc',)), '')
        bad_source = deepcopy(series)
        bad_source['ETH']['source_urls'][0] = 'https://example.com/'
        self.assertEqual(published_currency_example('ja',bad_source,('eth',)), '')

    def test_jpy_bank_withdrawal_fee_comparison_is_separate_and_exact(self):
        for language in ("ja","en"):
            page=jpy_withdrawal_comparison(language)
            self.assertIn('id="jpy-bank-withdrawal-fees"',page)
            for value in ("¥220 (2.2%)","¥440 (0.44%)","¥550 (5.5%)","¥770 (0.77%)","¥407 (4.07%)","¥407 (0.407%)"):
                self.assertIn(value,page)
            self.assertIn("https://coin.z.com/jp/corp/guide/deposit-withdrawal/",page)
            self.assertIn("https://www.sbivc.co.jp/services/service-overview",page)
            self.assertIn("https://bitflyer.com/ja-jp/s/commission",page)
            self.assertIn("https://coincheck.com/ja/info/fee",page)
            self.assertIn("/japan-crypto-listings/#year-end-withdrawals-2026",page)
            self.assertNotIn("year-end-withdrawals-2026",jpy_withdrawal_comparison(language,False))
            self.assertEqual(page.count("<tbody><tr>"),1)
            self.assertEqual(page.count("<tr>"),6)

    def test_minimum_order_quantity_does_not_conflate_order_increment(self):
        for lang in ('ja','en'):
            page=minimum_order_comparison(lang)
            self.assertIn('id="minimum-spot-order"',page)
            self.assertIn('0.00000001 BTC',page)
            self.assertIn('0.00001 BTC',page)
            self.assertIn('0.001 ETH',page)
            self.assertIn('0.0001 ETH',page)
            self.assertIn('0.1 XRP',page)
            self.assertIn('8,000',page)
            self.assertIn('https://www.sbivc.co.jp/services/service-overview',page)
            self.assertIn('https://bitflyer.com/ja-jp/faq/4-27',page)
            self.assertIn('https://coin.z.com/jp/corp/product/info/exchange/',page)
            self.assertIn('1円未満' if lang=='ja' else 'sub-yen',page)

    def test_observed_minimum_order_values_are_reconciled_and_never_rounded_to_zero(self):
        at="2026-12-28T12:20:49+00:00"
        receipt="2026-12-28T12:20:59+00:00"
        values={"BTC":48000,"ETH":1500,"XRP":0.75}
        m={"built_at":"2026-12-28T12:21:02+00:00",
           "indicative_usd":{s:dict(amount_usd=v,source_url=SPECTRUM_LIVE,time=at,retrieved_at=receipt) for s,v in values.items()},
           "indicative_jpy":{s:dict(amount_jpy=v*150,source_url=ECB_FX,fx_day="2026-12-24",usd_per_eur="1",jpy_per_eur="150",rate_retrieved_at=receipt) for s,v in values.items()}}
        for lang in ("ja","en"):
            page=observed_minimum_order_values(lang,m)
            self.assertIn('data-observed-assets="3"',page)
            self.assertIn("0.00000001 BTC ≈ ¥0.072",page)
            self.assertIn("0.001 ETH ≈ ¥225",page)
            self.assertIn("1 XRP ≈ ¥112.5",page)
            self.assertIn("ECB 2026-12-24",page)
            self.assertIn("2026-12-28",page)
            self.assertEqual(page.count("<tbody><tr>"),1)
            self.assertIn(SPECTRUM_LIVE,page)
            self.assertIn(ECB_FX,page)
        invalid=deepcopy(m)
        invalid["indicative_jpy"]["XRP"]["amount_jpy"]=100
        self.assertIn('data-observed-assets="2"',observed_minimum_order_values("ja",invalid))
        self.assertIn("未確認",observed_minimum_order_values("ja",invalid))
        self.assertNotIn("1 XRP ≈",observed_minimum_order_values("ja",invalid))
        self.assertEqual(observed_minimum_order_values("en",None),"")
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            write_explainers(root,ORIGIN,True,True,market=m)
            for lang in ("ja","en"):
                page=(root / PATHS[SLUGS[2]][lang].lstrip("/") / "index.html").read_text()
                self.assertIn(observed_minimum_order_values(lang,m),page)

    def test_aligned_multi_asset_fx_returns_require_identical_dates_rates_and_receipts(self):
        def point(day, price, rate):
            parsed=date.fromisoformat(day);end=datetime.combine(parsed+timedelta(days=1),datetime.min.time(),timezone.utc)
            return dict(day=day,fx_day=day,end=int(end.timestamp()),usd_price=price,close=price*rate,usd_per_eur=1,jpy_per_eur=rate)
        def series(s,prices):
            return dict(source_urls=[KEYHOLE[s.lower()+'.PriceUSD'],ECB_FX],price_retrieved_at='2026-12-26T00:00:00+00:00',
                        rate_retrieved_at='2026-12-26T00:00:00+00:00',
                        rows=[point(d,p,r) for d,p,r in zip(('2026-11-24','2026-12-17','2026-12-24'),prices,(150,150,153))])
        data={'ETH':series('ETH',(100,100,110)),'XRP':series('XRP',(100,125,100)),'SOL':series('SOL',(50,100,100))}
        for lang in ('ja','en'):
            page=aligned_currency_comparison(lang,data,('eth','xrp','sol'))
            self.assertIn('id="aligned-fx-returns"',page)
            self.assertIn('data-fx-aligned-count="3"',page)
            self.assertIn('+12.20%',page)
            self.assertIn('-18.40%',page)
            self.assertIn('2026-12-24 (ECB 2026-12-24: ¥153.0000/USD)',page)
            self.assertIn('/reference-fx.json',page)
        for bad in (dict(fx_day='2026-12-23'),dict(jpy_per_eur=155,close=15500),dict(close=0),dict(end=1798156801)):
            altered=deepcopy(data);altered['XRP']['rows'][-1].update(bad)
            self.assertEqual(aligned_currency_comparison('ja',altered,('eth','xrp','sol')),'')
        missing=deepcopy(data);missing['XRP']['rows'].pop(1)
        self.assertEqual(aligned_currency_comparison('en',missing,('eth','xrp','sol')),'')
        self.assertEqual(aligned_currency_comparison('en',data,('eth',)),'')

    @unittest.skipUnless(shutil.which('node'), 'Node is required to test the client-side calculator')
    def test_client_round_trip_calculations(self):
        subprocess.run(['node', 'tests/quote-cost.mjs'], check=True)

    def test_preview_and_optional_listings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_explainers(root, ORIGIN, False, False)
            source = (root / 'guides/japan-crypto-spot-check/index.html').read_text()
            self.assertIn('noindex,nofollow', source)
            self.assertNotIn('japan-crypto-listings/', source)
            self.assertIn('https://www.fsa.go.jp/', source)
            landing=(root / ANNUAL_RECORD_PATHS['ja'].lstrip('/') / 'index.html').read_text()
            self.assertIn('noindex,nofollow',landing)
            self.assertNotIn('japan-crypto-listings/',landing)
        self.assertIn('href="/en/guides/', crosslinks('en', (0, 2)))


if __name__ == '__main__':
    unittest.main()
