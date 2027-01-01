"""Publish a small, independently refreshed index of official releases."""
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile

from ci.asset_pages import CORE_NAMES, catalog as guide_catalog
from ci.briefing import hourly_post_material, name_map, spot_symbols
from ci.market import documented_spot, get, registry
from ci.market_table import collect as collect_market_table
from ci import coinlore
from ci.news import MARKET_BRIEFINGS, parse_releases
from ci.reviewed_news import reviewed_source_row, editorial_health, independent_edition
from ci.news_context import EXPLAINERS, asset_matcher, explanation
from ci.outreach import top3_posts
from ci.share_art import POST_ART_DIR, save_top3_image
from ci.quantum import watch as watch_quantum
from ci.reference import collect as collect_rate, quote_conversion
from ci.sol_turnover import collect as collect_sol
from ci.sources import (BASE_NEWS, BITBANK_NEWS, BITMINER_CREDIT, BITMINER_ENFORCEMENT, BOE_NEWS, BOJ_NEWS, BTC_BULLETINS, CFTC_NEWS, ECB_NEWS, EF_NEWS, ETH_MEETINGS, FED_NEWS,
                        FEDERAL_REGISTER_CRYPTO, FSA, FSA_EN_NEWS, FSA_NEWS, GMO_NEWS, HOURLY_RELEASE_ASSETS, OCC_NEWS, OPTECH_NEWS, RELEASE_FEEDS,
                        RELEASE_REPOSITORIES, SEC_CRYPTO, SEC_LITIGATION, SEC_NEWS, SEC_STATEMENTS, SESC_ENFORCEMENT, SOLANA_NEWS, SOLANA_PROPOSALS,
                        SOLANA_PROPOSALS_REPO, SOL_TURNOVER, SOURCES,
                        STRATEGY_FILINGS, SUI_NEWS, ZAIF_NEWS, ZCASH_NEWS,
                        require_approved)
from ci.spectrum import IDENTITIES, collect as collect_quotes
from ci import turnover as turnover_archive
from ci import listings

ASSETS = r'\b(?:crypto[ -]?assets?|cryptocurrenc\w+|crypto|digital assets?|stablecoins?|bitcoin|ethereum|tokeni[sz]\w+|onchain lending)\b'
PROJECT_NEWS = re.compile(r'quantum|changelog|launch|upgrade|mainnet|network|payments?|security|partnership', re.I)
BRIEF_FEEDS = {
    'ECB': (ECB_NEWS, 'www.ecb.europa.eu', '', ('欧州中央銀行（ECB）', 'European Central Bank'), 'market',
            re.compile(r'^monetary policy decisions$|' + ASSETS, re.I)),
    'SEC-STAT': (SEC_STATEMENTS, 'www.sec.gov', '', ('米SEC', 'SEC'), 'regulation', re.compile(ASSETS, re.I)),
    'SEC-LITIGATION': (SEC_LITIGATION, 'www.sec.gov', '', ('米SEC', 'SEC'), 'regulation', re.compile(ASSETS, re.I)),
    'FSA-EN': (FSA_EN_NEWS, 'www.fsa.go.jp', '', ('金融庁', 'Japan FSA'), 'regulation', re.compile(ASSETS, re.I)),
    'SESC': (SESC_ENFORCEMENT, 'www.fsa.go.jp', '', ('証券取引等監視委員会', 'Japan SESC'), 'regulation',
             re.compile('暗号資産|仮想通貨|ステーブルコイン|電子決済手段')),
    'BOE': (BOE_NEWS, 'www.bankofengland.co.uk', '', ('イングランド銀行', 'Bank of England'), 'regulation', re.compile(ASSETS, re.I)),
    'BOJ': (BOJ_NEWS, 'www.boj.or.jp', '', ('日本銀行', 'Bank of Japan'), 'market',
            re.compile(r'^(?:金融市場調節方針の変更|当面の金融政策運営)について$')),
    'BITBANK': (BITBANK_NEWS, 'bitbank.cc', '', ('bitbank', 'bitbank'), 'service',
                re.compile('パスキー|入出金|出金|上場|取扱|廃止|価格乖離|セキュリティ|障害')),
    'SOL-BLOG': (SOLANA_NEWS, 'solana.com', 'SOL', ('Solana財団', 'Solana Foundation'), 'protocol', PROJECT_NEWS),
    'SUI-BLOG': (SUI_NEWS, 'www.sui.io', 'SUI', ('Sui財団', 'Sui Foundation'), 'protocol', PROJECT_NEWS),
    'ZEC-BLOG': (ZCASH_NEWS, 'zfnd.org', 'ZEC', ('Zcash財団', 'Zcash Foundation'), 'protocol', PROJECT_NEWS),
    'BASE-BLOG': (BASE_NEWS, 'www.base.org', '', ('Base', 'Base'), 'protocol', PROJECT_NEWS),
}

FEEDS = {
    'FSA': (FSA_NEWS, 'www.fsa.go.jp', re.compile('暗号資産|仮想通貨|ステーブルコイン'), None),
    'SEC': (SEC_NEWS, 'www.sec.gov', re.compile(ASSETS, re.I), None),
    'OCC': (OCC_NEWS, 'www.occ.gov', re.compile(ASSETS, re.I), None),
    'CFTC': (CFTC_NEWS, 'www.cftc.gov', re.compile(ASSETS, re.I), None),
    'FED': (FED_NEWS, 'www.federalreserve.gov', re.compile(ASSETS + r'|\bFedNow\b', re.I), None),
    'EF': (EF_NEWS, 'blog.ethereum.org', re.compile(r'\S'),
           {'Protocol Announcements', 'Research & Development', 'Ecosystem Development'}),
    'BTC-BLOG': (BTC_BULLETINS, 'bitcoincore.org', re.compile(r'\bCVE-\d{4}-\d+\b', re.I), None),
}
EXCHANGE_TOPICS = (
    (re.compile(r'上場|取扱い?(?:開始|終了|廃止|停止)'), 'listing', '現物取扱に関する告知', 'Spot availability notice'),
    (re.compile(r'ステーキング|報酬|入出金|入金|出金|送付|メンテナンス|障害|不具合|取引停止'),
     'service', 'サービス運用に関する告知', 'Service update'),
    (re.compile(r'定期情報開示|ハードフォーク'), 'protocol', '銘柄に関する告知', 'Asset disclosure'),
)
EXCHANGES = {'GMO': (GMO_NEWS, 'coin.z.com', 'GMOコイン', 'GMO Coin'),
             'ZAIF': (ZAIF_NEWS, 'corp.zaif.jp', 'Zaif', 'Zaif')}
LIMIT = 20
QUANTUM_WORDS = re.compile(r'\b(?:post[- ]quantum|quantum[- ]resistan\w*|ML-DSA|SLH-DSA|Dilithium)\b', re.I)
PROJECT_FEEDS = {symbol: RELEASE_FEEDS[symbol] for symbol in HOURLY_RELEASE_ASSETS}
URLS = ({name: config[0] for name, config in FEEDS.items()} | PROJECT_FEEDS
        | {name: config[0] for name, config in BRIEF_FEEDS.items()}
        | {name: config[0] for name, config in EXCHANGES.items()}
        | {'MSTR': STRATEGY_FILINGS, 'OPTECH': OPTECH_NEWS, 'ETH-PM': ETH_MEETINGS, 'SOL-SIMD': SOLANA_PROPOSALS,
           'FEDERAL-REGISTER': FEDERAL_REGISTER_CRYPTO, 'BITMINER': BITMINER_ENFORCEMENT, 'SEC-CRYPTO': SEC_CRYPTO})
NOTES = {
    'https://coin.z.com/jp/news/2026/12/16867': (
        'GMOコイン、取引サービスの障害を公表し同日復旧', 'GMO Coin reports a trading outage and same-day recovery'),
    'https://coin.z.com/jp/news/2026/12/16851': (
        'GMOコイン、ステーキング報酬の配布完了を発表', 'GMO Coin says it completed a staking payout'),
    'https://corp.zaif.jp/info/20261208-1': (
        'Zaif、Symbolネットワークの事象がXYMの報酬に及ぼす影響を公表',
        'Zaif reports how a Symbol network incident affects XYM staking rewards'),
    'https://www.sec.gov/Archives/edgar/data/1050446/000119312526488929/0001193125-26-488929-index.htm': (
        'Strategy、株式売却を原資にビットコインを追加取得',
        'Strategy reports additional bitcoin purchases funded through stock sales'),
}
FEED_PUBLISHERS = {
    'EF': ('ETH', ('イーサリアム財団', 'Ethereum Foundation')),
    'BTC-BLOG': ('BTC', ('Bitcoin Coreの技術告知', 'Bitcoin Core bulletins')),
    'FSA': ('', ('金融庁', 'Japan FSA')),
    'SEC': ('', ('米SEC', 'U.S. SEC')),
    'OCC': ('', ('米通貨監督庁', 'U.S. OCC')),
    'CFTC': ('', ('米商品先物取引委員会', 'U.S. CFTC')),
    'FED': ('', ('米連邦準備制度理事会', 'Federal Reserve')),
}


def catalog():
    feeds = []
    for name, (_, domain, _, _) in FEEDS.items():
        asset, label = FEED_PUBLISHERS[name]
        feeds.append(dict(id=name, host=domain, asset=asset, category='protocol' if asset else 'regulation', name=label))
    feeds.extend(dict(id=symbol, host='github.com', asset=symbol, category='protocol',
                      name=[RELEASE_REPOSITORIES[symbol]] * 2) for symbol in PROJECT_FEEDS)
    feeds.extend(dict(id=name, host=host, asset='', category='service', name=[ja, en])
                 for name, (_, host, ja, en) in EXCHANGES.items())
    feeds.extend(dict(id=name, host=host, asset=asset, category=category, name=labels)
                 for name, (_, host, asset, labels, category, _) in BRIEF_FEEDS.items())
    feeds.append(dict(id='MSTR', host='www.sec.gov', asset='BTC', category='adoption',
                      name=['Strategy（SEC提出資料）', 'Strategy (SEC filings)']))
    feeds.append(dict(id='OPTECH', host='bitcoinops.org', asset='BTC', category='protocol',
                      name=['Bitcoin Optech', 'Bitcoin Optech']))
    feeds.append(dict(id='ETH-PM', host='github.com', asset='ETH', category='protocol',
                      name=['Ethereum開発者会議', 'Ethereum core developers']))
    feeds.append(dict(id='SOL-SIMD', host='github.com', asset='SOL', category='protocol',
                      name=['Solana改善提案', 'Solana Improvement Documents']))
    feeds.append(dict(id='FEDERAL-REGISTER', host='www.federalregister.gov', asset='', category='regulation',
                      name=['米連邦官報', 'U.S. Federal Register']))
    feeds.append(dict(id='BITMINER', host='www.justice.gov', asset='', category='regulation',
                      name=['米司法省（Bitminer.io収録）', 'U.S. Justice Department (indexed by Bitminer.io)']))
    feeds.append(dict(id='SEC-CRYPTO', host='www.sec.gov', asset='', category='regulation', name=['米SEC', 'U.S. SEC']))
    return [dict(row, source=URLS[row['id']], terms=SOURCES[URLS[row['id']]]['terms']) for row in feeds]


def item_key(url):
    parsed = urlsplit(url)
    query = urlencode(sorted((key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                             if not key.lower().startswith('utm_')))
    path = parsed.path.rstrip('/') or '/'
    if parsed.netloc == 'www.ecb.europa.eu':
        path = '/' + path.lstrip('/')
    return parsed._replace(path=path, query=query, fragment='').geturl()


def entries(body, domain, terms, retrieved_at, categories=None, *, feed=None, match_assets=None):
    root = ElementTree.fromstring(body)
    channel = root.find('channel')
    if root.tag != 'rss' or channel is None:
        raise ValueError('Unexpected regulator feed format')
    now = datetime.fromisoformat(retrieved_at)
    result = {}
    for item in channel.findall('item'):
        title = ' '.join((item.findtext('title') or '').split())
        url = (item.findtext('link') or '').strip()
        parsed = urlsplit(url)
        if feed == 'BOJ' and parsed.netloc == domain and parsed.scheme == 'http':
            parsed = parsed._replace(scheme='https')
            url = parsed.geturl()
        subject = title + ' ' + (item.findtext('description') or '') if feed == 'SEC-LITIGATION' else title
        if not terms.search(subject) or parsed.scheme != 'https' or parsed.netloc != domain:
            continue
        if categories and not categories.intersection(element.text for element in item.findall('category')):
            continue
        try:
            published = parsedate_to_datetime((item.findtext('pubDate') or '').replace(' JST', ' +0900'))
        except ValueError:
            continue
        if published.tzinfo is None or published > now or not 0 < len(title) <= 300:
            continue
        url = item_key(url)
        row = dict(url=url, published_at=published.astimezone(timezone.utc).isoformat(), retrieved_at=retrieved_at)
        inferred = match_assets(title) if match_assets else []
        if inferred:
            row['symbols'] = inferred
        if feed in BRIEF_FEEDS:
            _, _, _, publisher, category, _ = BRIEF_FEEDS[feed]
            if feed == 'ECB' and not urlsplit(url).path.startswith('/press/pr/date/'):
                continue
            if feed == 'BOJ' and not re.fullmatch(r'/mopo/mpmdeci/mpr_\d{4}/[a-z0-9]+\.pdf', parsed.path):
                continue
            if feed == 'FSA-EN' and (not parsed.path.startswith('/en/news/') or re.search(r'\b(?:updated|translation)\b', title, re.I)):
                continue
            if feed == 'SESC' and not re.fullmatch(r'/sesc/news/c_\d{4}/\d{4}/\d{8}(?:-\d+)?\.html', parsed.path):
                continue
            if feed == 'SEC-LITIGATION':
                if not parsed.path.startswith(('/enforcement-litigation/litigation-releases/', '/litigation/litreleases/')):
                    continue
                row.update(category=category, title_ja='米SEC、暗号資産に関連する民事手続きの資料を公表',
                           title='SEC publishes materials on a crypto-related civil proceeding',
                           change=('米SECの民事手続き一覧に、暗号資産に言及する公表資料が掲載されました。',
                                   'The SEC posted a civil proceeding release that refers to crypto assets.'),
                           why=('申立て、和解、裁判所の判断は手続き上の段階が異なります。公表資料で段階と対象を確認できます。',
                                'A complaint, a settlement and a court decision represent different stages. The linked release documents the stage and scope.'))
            elif feed == 'SESC':
                row.update(category=category, title_ja='証券取引等監視委員会、暗号資産に関する勧告を公表',
                           title='Japan SESC publishes a crypto-related enforcement recommendation',
                           change=('証券取引等監視委員会が、暗号資産に関連する勧告を公表しました。',
                                   'Japan’s securities watchdog published a recommendation in a crypto-related matter.'),
                           why=('勧告は最終処分と区別されます。対象となる行為と勧告の内容は公表資料で確認できます。',
                                'A recommendation is an enforcement step. The release identifies the conduct and recommended action.'))
            else:
                row.update(explanation(row, publisher, category, title))
            if feed == 'BASE-BLOG':
                # Base supplies calendar publication dates padded to midnight.
                row['date_kind'] = 'date'
        elif feed in EXCHANGES:
            _, _, ja, en = EXCHANGES[feed]
            topic = next((topic for topic in EXCHANGE_TOPICS if topic[0].search(title)), None)
            if topic is None or re.search('キャンペーン|プレゼント', title):
                continue
            row['category'] = topic[1]
            row['symbols'] = sorted(set(inferred) | set(re.findall(r'[（(]([A-Z][A-Z0-9-]{1,11})[）)]', title))
                                    | ({'XYM'} if 'XYMステーキング' in title else set()))
            row['title_ja'], row['title'] = NOTES.get(url, (f'{ja}、{topic[2]}を公表', f'{en} publishes a {topic[3].lower()}'))
            if url == 'https://coin.z.com/jp/news/2026/12/16867':
                row['change'] = ['一部の利用者が取引サービスを使いづらくなり、同日16:05 JSTに復旧が発表されました。',
                                 'Some customers could not use trading services normally. The exchange announced recovery at 16:05 JST.']
                row['why'] = ['取引サービスは復旧済みです。影響を受けた注文の状況は口座で確認できます。',
                              'Trading services were restored. Affected users can check their order status in their accounts.']
            if confirmed := listings.announcement(title, row, feed):
                row['listing'] = confirmed
        elif feed == 'BTC-BLOG':
            if '/disclose-' not in parsed.path:
                continue
            notice = terms.search(title).group(0).upper()
            row['title_ja'] = f'Bitcoin Coreがセキュリティ情報を公開（{notice}）'
            row['title'] = f'Bitcoin Core publishes a security bulletin ({notice})'
        else:
            row['title'] = title
            if feed in FEED_PUBLISHERS:
                _, label = FEED_PUBLISHERS[feed]
                copy = explanation(row, label, 'protocol' if feed == 'EF' else 'regulation', title)
                row.update({key: value for key, value in copy.items() if key != 'title'})
        result[url] = row
    return result


def sec_crypto_actions(body, retrieved_at):
    html = body.decode('utf-8')
    if not re.search(r'<th>Date</th>\s*<th>Speaker/Division</th>\s*<th>Statement</th>', html, re.I):
        raise ValueError('Crypto@SEC action table is missing')
    today = datetime.fromisoformat(retrieved_at).date()
    result = {}
    for date, link, title in re.findall(
            r'<tr>\s*<td>(\d{1,2}/\d{1,2}/\d{2})</td>\s*<td>[^<]+</td>\s*'
            r'<td>\s*<a href="([^"]+)"[^>]*>([^<]+)</a>\s*</td>', html, re.I):
        if not link.startswith('/rules-regulations/no-action-interpretive-exemptive-letters/'):
            continue
        if not re.search(r'\bno[ -]action\b', title, re.I):
            continue
        published = datetime.strptime(date, '%m/%d/%y').date()
        if not today - timedelta(days=45) <= published <= today:
            continue
        url = urljoin(SEC_CRYPTO, unescape(link))
        row = dict(url=url, published_at=published.isoformat() + 'T00:00:00+00:00',
                   retrieved_at=retrieved_at, date_kind='date', category='regulation')
        if url in EXPLAINERS:
            row.update(explanation(row, ('米SEC', 'U.S. SEC'), 'regulation', title))
        else:
            row.update(title_ja='米SECスタッフ、暗号資産関連の見解を文書で公表',
                       title='SEC staff publishes a crypto-related no-action letter',
                       change=('米SECの暗号資産ページに、スタッフのノーアクションレターが掲載されました。',
                               'The SEC crypto hub lists a staff no-action letter.'),
                       why=('スタッフの見解が適用される取引や前提条件は、原文で確認できます。',
                            'The letter identifies the transactions and conditions covered by the staff position.'))
        result[url] = row
    return result


def federal_register(body, retrieved_at):
    entries = json.loads(body)['results']
    if not isinstance(entries, list):
        raise ValueError('Unexpected Federal Register API results')
    result = {}
    today = retrieved_at[:10]
    kinds = {'Rule': ('規則', 'Rule'), 'Proposed Rule': ('規則案', 'Proposed rule'), 'Notice': ('通知', 'Notice')}
    for entry in entries:
        title = entry.get('title') or ''
        url = entry.get('html_url') or ''
        published = entry.get('publication_date') or ''
        parsed = urlsplit(url)
        kind = kinds.get(entry.get('type'))
        if (not kind or not re.search(ASSETS, title, re.I) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', published)
                or published > today or parsed.scheme != 'https' or parsed.netloc != 'www.federalregister.gov'
                or not parsed.path.startswith('/documents/' + published.replace('-', '/') + '/')):
            continue
        date = datetime.fromisoformat(published).replace(tzinfo=timezone.utc).isoformat()
        url = item_key(url)
        result[url] = dict(url=url, published_at=date, retrieved_at=retrieved_at, date_kind='date', category='regulation',
                           title_ja=f'米連邦官報、暗号資産に関する{kind[0]}を掲載',
                           title=f'{kind[1]} related to crypto assets published in the U.S. Federal Register',
                           change=('暗号資産に関する文書が米連邦官報に掲載されました。',
                                   'The U.S. Federal Register published a document covering digital assets.'),
                           why=('文書の種類、対象、発効日や意見募集期限は公式資料で確認できます。',
                                'The official document identifies the scope, effective dates and any comment period.'))
        if url in EXPLAINERS:
            result[url].update(explanation(result[url], ('米連邦官報', 'U.S. Federal Register'), 'regulation', title))
    return result


MEETING_TOPICS = (
    (r'All Core Devs - Execution \(ACDE\) #\d+', 'Ethereumの実行層開発会議', 'Ethereum’s core execution-layer development call',
     ('実行層の更新に向け、実装や試験の進み具合を確認する会議です。',
      'The call tracks implementation and testing for execution-layer upgrades.')),
    (r'RPC Standards #\d+', 'Ethereumの取引照会ルール', 'Ethereum’s node API standards meeting',
     ('取引や手数料をアプリが取得するための共通ルールを議論します。',
      'The meeting covers the shared rules apps use to query transactions and fees.')),
    (r'PQ-CL Breakout #\d+', 'Ethereumの耐量子署名に関する技術会議', 'Ethereum’s post-quantum consensus meeting',
     ('バリデーターの署名を将来の量子コンピューターに備えて見直す取り組みです。',
      'The work focuses on making validator signatures more resilient to future quantum computers.')),
    (r'PQAI Community Call:', 'Ethereumの耐量子化に関する開発者会議', 'Ethereum’s post-quantum community call',
     ('耐量子化に向けた変更がアプリやウォレットに与える影響を検討します。',
      'The group is exploring how post-quantum upgrades would affect apps and wallets.')),
)


def ethereum_meetings(body, retrieved_at):
    records = json.loads(body)
    if not isinstance(records, list):
        raise ValueError('Unexpected Ethereum meetings response')
    now = datetime.fromisoformat(retrieved_at)
    result = {}
    for row in records:
        url = row.get('html_url', '')
        if 'pull_request' in row or not re.fullmatch(r'https://github.com/ethereum/pm/issues/[0-9]+', url):
            continue
        labels = {label.get('name') for label in row.get('labels', [])}
        project_calendar = (row.get('user', {}).get('login') == 'github-actions[bot]'
                            and {'protocol-call', 'ACD', 'Execution'} <= labels)
        if row.get('author_association') not in {'OWNER', 'MEMBER', 'COLLABORATOR'} and not project_calendar:
            continue
        topic = next((topic for topic in MEETING_TOPICS if re.match(topic[0], row.get('title', ''))), None)
        if topic is None:
            continue
        try:
            published = datetime.fromisoformat(row.get('created_at', ''))
        except ValueError:
            continue
        if published.tzinfo is None or published > now:
            continue
        _, ja, en, why = topic
        change = ('開発者が会議の議題を公開しました。', 'Core developers published the meeting agenda.')
        if url.endswith('/2347'):
            change = ('取引を試算する際の処理上限や、アプリに返す手数料情報のルールが議題です。',
                      'The agenda covers gas limits for transaction simulations and how nodes report fees.')
            why = ('アプリが取引前に確認する実行結果や手数料の見積もりに関わります。',
                   'The rules affect what apps can tell users about execution and fees before they submit a transaction.')
        result[url] = dict(url=url, title_ja=ja + 'の議題を公開', title='Agenda for ' + en, change=change, why=why,
                           technical_log=False, published_at=published.astimezone(timezone.utc).isoformat(),
                           retrieved_at=retrieved_at)
    return result


OPTECH_EDITORIAL = {
    '436': (
        ('Bitcoin Optechが2026年の技術動向を振り返る', 'Bitcoin Optech reviews Bitcoin development in 2026'),
        ('Bitcoin Optechがビットコインとライトニングの技術動向をまとめた年次特集を公開しました。',
         'Bitcoin Optech published its annual review of Bitcoin and Lightning development.'),
        ('稼働中の機能と提案段階の変更を分けて確認できます。',
         'It helps readers distinguish features already in use from proposals still under discussion.'),
    ),
    '435': (
        ('ビットコインの署名を更新する新しい提案', 'A proposal to upgrade Bitcoin signatures'),
        ('開発者グループは、既存の署名とは別に、ハッシュ関数を使う耐量子署名で資金を移せる設計を示しました。',
         'Developers proposed a spending path using hash-based post-quantum signatures alongside a separate existing-style signature path.'),
        ('署名方式を切り替える選択肢が増えます。現時点は設計案で、実装と有効化の日程は未定です。',
         'This would give users another way to migrate signatures. The design is a proposal with no activation date.'),
    )
}


def optech_newsletters(body, retrieved_at):
    root = ElementTree.fromstring(body)
    if root.tag != '{http://www.w3.org/2005/Atom}feed':
        raise ValueError('Unexpected Bitcoin Optech feed')
    now = datetime.fromisoformat(retrieved_at)
    result = {}
    for entry in root.findall('{*}entry'):
        title = entry.findtext('{*}title', '')
        issue = re.fullmatch(r'Bitcoin Optech Newsletter #(\d+)(?:: .+)?', title)
        if not issue:
            continue
        url = next((link.get('href', '') for link in entry.findall('{*}link') if link.get('rel') == 'alternate'), '')
        if not re.fullmatch(r'https://bitcoinops[.]org/en/newsletters/[0-9]{4}/[0-9]{2}/[0-9]{2}/', url):
            continue
        try:
            published = datetime.fromisoformat(entry.findtext('{*}published', ''))
        except ValueError:
            continue
        if published.tzinfo is None or published > now:
            continue
        edition = issue[1]
        row = dict(url=url, title=title, title_ja=f'Bitcoin Optechの技術動向 第{edition}号',
                   published_at=published.astimezone(timezone.utc).isoformat(), retrieved_at=retrieved_at,
                   date_kind='date')
        if edition in OPTECH_EDITORIAL:
            headline, row['change'], row['why'] = OPTECH_EDITORIAL[edition]
            row['title_ja'], row['title'] = headline
        result[url] = row
    return result


def bitminer_enforcement(body, retrieved_at):
    ledger = json.loads(body)
    if ledger['license']['url'] != 'https://creativecommons.org/licenses/by/4.0/':
        raise ValueError('Unexpected Bitminer ledger licence')
    fields = ledger['fields']
    columns = [fields.index(key) for key in ('date', 'agency', 'document')]
    today = datetime.fromisoformat(retrieved_at).date()
    result = {}
    for row in ledger['rows']:
        day, agency, url = (row[index] for index in columns)
        if agency != 'DOJ' or not re.fullmatch(r'https://www\.justice\.gov/(?:opa|usao-[a-z]+?)/pr/[a-z0-9-]+', url):
            continue
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day) or not today - timedelta(days=14) <= datetime.fromisoformat(day).date() <= today:
            continue
        if url.endswith('/cash-app-operator-block-charged-violating-bank-secrecy-act'):
            title = ('米司法省、Cash App運営会社の資金洗浄対策を巡る合意を発表', 'U.S. Justice Department announces agreement with Cash App operator')
            change = ('Blockは資金洗浄対策の不備を巡り、9億6400万ドル超の支払いと対策の見直しを含む訴追延期合意を結びました。',
                      'Block entered a deferred prosecution agreement involving more than $964 million and changes to its anti-money-laundering program.')
            why = ('暗号資産にも対応する決済サービスの管理体制に関わる事例です。',
                   'The case concerns compliance at a payment service that also supports crypto.')
        elif url == 'https://www.justice.gov/opa/pr/dual-israeli-and-russian-national-pleads-guilty-laundering-proceeds-nearly-3m-virtual':
            title = ('Nomad Bridgeの2022年の流出事件、資金洗浄3件で有罪を認める',
                     'Nomad Bridge theft: defendant pleads guilty to three laundering counts')
            change = ('米司法省は12月22日、2022年のNomad Bridgeからの約289万ドルの暗号資産流出に関する資金洗浄事件で、被告が有罪を認めたと発表しました。',
                      'On December 22, the Justice Department announced a guilty plea in a laundering case involving approximately $2.89 million stolen from Nomad Bridge in 2022.')
            why = ('量刑は2027年3月22日の予定です。新たな流出や現在のネットワーク停止を知らせる発表ではありません。',
                   'Sentencing is scheduled for March 22, 2027. The release does not report a new theft or current network outage.')
        elif url == 'https://www.justice.gov/usao-dc/pr/scam-center-strike-force-announces-seizure-48-web-domains-used-ponzi-scheme-targeting':
            title = ('米司法省、暗号資産投資詐欺に使われた48ドメインを押収',
                     'U.S. authorities seize 48 domains used in crypto investment fraud')
            change = ('米司法省は12月21日、PO Wealth SharingとVantapeakのポンジ型投資詐欺に使われた48のウェブドメインを押収したと発表しました。',
                      'On December 21, the Justice Department announced the seizure of 48 website domains associated with the PO Wealth Sharing and Vantapeak Ponzi scheme.')
            why = ('押収は被害金の返還完了を意味しません。FBIは別の経路で勧誘が続く可能性を警告しています。',
                   'The seizure does not establish that victims have been repaid. The FBI warned that recruitment could continue through other channels.')
        else:
            title = ('米司法省が暗号資産関連の事件を公表', 'U.S. Justice Department publishes a crypto-related case')
            change = ('暗号資産に関連する米司法省の公表資料が、Bitminer.ioの台帳に登録されました。',
                      'Bitminer.io indexed a U.S. Justice Department release on a crypto-related case.')
            why = ('訴追、合意、判決では手続きの意味が異なります。現在の段階は一次資料で確認できます。',
                   'Charges, agreements, and judgments are different procedural steps. Check the primary document for the stage.')
        result[url] = dict(url=url, published_at=day, retrieved_at=retrieved_at, date_kind='date',
                           title_ja=title[0], title=title[1], category='regulation', change=change, why=why,
                           credit=BITMINER_CREDIT, priority=title[0] != '米司法省が暗号資産関連の事件を公表',
                           **({'publisher': ['米司法省', 'U.S. Justice Department']} if url in ('https://www.justice.gov/opa/pr/dual-israeli-and-russian-national-pleads-guilty-laundering-proceeds-nearly-3m-virtual',
                              'https://www.justice.gov/usao-dc/pr/scam-center-strike-force-announces-seizure-48-web-domains-used-ponzi-scheme-targeting') else {}))
    return result


def news_edition(sources, now, editorial=()):
    articles = {}
    for feed in catalog():
        for row in sources.get(feed['id'], {}).get('items', []):
            if not row.get('change') or not row.get('why') or row.get('technical_log'):
                continue
            date = row['published_at'][:10] if row.get('date_kind') == 'date' else row['published_at']
            published = datetime.fromisoformat(date)
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            if not now - timedelta(days=14) <= published <= now:
                continue
            url = item_key(row['url'])
            article = dict(url=url, date=date, publisher=row.get('publisher', feed['name']),
                           title=[row['title_ja'], row['title']], change=row['change'], why=row['why'],
                           symbols=sorted(set(row.get('symbols', ())) | ({feed['asset']} if feed['asset'] else set())),
                           priority=row.get('priority', True), credit=row.get('credit'),
                           category=row.get('category', feed['category']))
            if row.get('reviewed_at'):
                article['reviewed_at']=row['reviewed_at']
                article['first_retrieved_at']=row.get('first_retrieved_at',row['retrieved_at'])
            prior = articles.get(url)
            if not prior or (len(date) > 10, not article['credit']) > (len(prior['date']) > 10, not prior['credit']):
                articles[url] = article
    for row in editorial:
        date = row['published_at']
        if not now - timedelta(days=14) <= datetime.fromisoformat(date) <= now:
            continue
        url = item_key(row['url'])
        articles[url] = dict(url=row['url'], date=date, date_kind=row.get('date_kind'),
                             publisher=['Crypto Intelligence', 'Crypto Intelligence'], title=row['title'],
                             change=row['change'], why=row['why'], symbols=[row['symbol']], priority=True,
                             category=row['category'], event_date=row.get('event_date'), references=row.get('references', []))
    for article in independent_edition(now):
        articles.setdefault(item_key(article['url']),article)
    return sorted(articles.values(), key=lambda row: (row['date'], row['priority'], row['url']), reverse=True)[:12]


def strategy_filings(body, retrieved_at):
    document = json.loads(body)
    if document['cik'] != '0001050446':
        raise ValueError('Unexpected EDGAR issuer')
    recent = document['filings']['recent']
    columns = tuple(recent[key] for key in ('form', 'accessionNumber', 'items', 'acceptanceDateTime'))
    if not all(isinstance(column, list) for column in columns) or len({len(column) for column in columns}) != 1:
        raise ValueError('Mismatched EDGAR filing columns')
    result = {}
    cutoff = datetime.fromisoformat(retrieved_at)
    for form, accession, items, accepted in zip(*columns):
        if form != '8-K' or not {'7.01', '8.01'} <= set(re.findall(r'\d+\.\d+', items or '')):
            continue
        if not accession or not re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}', accession):
            continue
        try:
            publication = datetime.fromisoformat(accepted)
        except (TypeError, ValueError):
            continue
        if publication.tzinfo is None or publication > cutoff:
            continue
        url = ('https://www.sec.gov/Archives/edgar/data/1050446/' + accession.replace('-', '')
               + '/' + accession + '-index.htm')
        ja, en = NOTES.get(url, ('Strategy、重要事象に関する臨時報告書を提出',
                                 'Strategy files a current report on material events'))
        row = dict(url=url, title=en, title_ja=ja, category='adoption',
                   published_at=publication.astimezone(timezone.utc).isoformat(), retrieved_at=retrieved_at)
        if url in EXPLAINERS:
            row.update(explanation(row, ('Strategy', 'Strategy'), 'adoption', en))
        result[url] = row
        if len(result) == LIMIT:
            break
    return result


def solana_proposals(body, retrieved_at):
    records = json.loads(body)
    if not isinstance(records, list):
        raise ValueError('Unexpected Solana proposal response')
    now = datetime.fromisoformat(retrieved_at)
    proposals = {}
    for record in records:
        title = record.get('title') or ''
        url = record.get('html_url') or ''
        number = record.get('number')
        if (record.get('author_association') not in {'OWNER', 'MEMBER', 'COLLABORATOR', 'CONTRIBUTOR'}
                or record.get('draft') is True or not isinstance(number, int) or number < 1 or not QUANTUM_WORDS.search(title)
                or not re.search(r'\bSIMD[ -]?\d+\b', title, re.I)
                or url != f'https://github.com/{SOLANA_PROPOSALS_REPO}/pull/{number}'):
            continue
        published = datetime.fromisoformat(record['created_at'])
        if published.tzinfo is None or published > now:
            continue
        row = dict(url=url, published_at=published.astimezone(timezone.utc).isoformat(),
                   retrieved_at=retrieved_at, technical_log=False, quantum=True)
        row.update(explanation(row, ('Solana開発者', 'Solana developers'), 'protocol', title))
        proposals[url] = row
    return proposals


def refresh(previous, now, fetch=get, *, trigger=None, run_id=None, names=None, alternate_names=None, editorial=()):
    cutoff = (now - timedelta(days=45)).isoformat()
    match_assets = asset_matcher(names or {}, alternate_names or {})

    def collect(name):
        earlier = previous.get('sources', {}).get(name, {})
        articles = {item_key(row['url']): row for row in earlier.get('items', [])}
        last_success = earlier.get('last_success')
        error = None
        try:
            body, retrieved_at = fetch(URLS[name], 900)
            if name in PROJECT_FEEDS:
                releases = json.loads(body)
                relevant = {row.get('html_url') for row in releases
                            if QUANTUM_WORDS.search((row.get('name') or '') + ' ' + (row.get('body') or ''))}
                current = {item_key(row['url']): dict(url=row['url'], title=row['title'][1], title_ja=row['title'][0],
                           published_at=row['published_at'], retrieved_at=row['retrieved_at'], quantum=row['url'] in relevant)
                           for row in parse_releases(body, name, retrieved_at)}
                if name == 'NEAR':
                    for release in releases:
                        row = current.get(release.get('html_url'))
                        if row and re.search(r'^SECURITY_UPGRADE:\s*TRUE\s*$', release.get('body') or '', re.M | re.I):
                            version = release.get('tag_name', '')
                            if not re.fullmatch(r'v?\d+\.\d+\.\d+', version):
                                continue
                            row.update(technical_log=False, category='protocol',
                                title_ja=f'NEAR、ノードのセキュリティ更新 {version} を公開',
                                title=f'NEAR publishes node security update {version}',
                                change=('NEARはノード向けソフトウェアのセキュリティ修正版を公式リリースとして公開しました。',
                                        'NEAR released a security update for its node software.'),
                                why=('ノード運用者は公式の更新案内を確認できます。ネットワーク全体の停止が確認されたという発表ではありません。',
                                     'Node operators can consult the official upgrade guidance. The release does not announce a network-wide outage.'))
            elif name in EXCHANGES:
                _, domain, _, _ = EXCHANGES[name]
                current = entries(body, domain, re.compile(r'\S'), retrieved_at, feed=name, match_assets=match_assets)
            elif name in BRIEF_FEEDS:
                _, domain, _, _, _, terms = BRIEF_FEEDS[name]
                current = entries(body, domain, terms, retrieved_at, feed=name, match_assets=match_assets)
            elif name == 'MSTR':
                current = strategy_filings(body, retrieved_at)
            elif name == 'ETH-PM':
                current = ethereum_meetings(body, retrieved_at)
            elif name == 'SOL-SIMD':
                current = solana_proposals(body, retrieved_at)
            elif name == 'OPTECH':
                current = optech_newsletters(body, retrieved_at)
            elif name == 'FEDERAL-REGISTER':
                current = federal_register(body, retrieved_at)
            elif name == 'BITMINER':
                current = bitminer_enforcement(body, retrieved_at)
            elif name == 'SEC-CRYPTO':
                current = sec_crypto_actions(body, retrieved_at)
            else:
                _, domain, terms, categories = FEEDS[name]
                current = entries(body, domain, terms, retrieved_at, categories, feed=name, match_assets=match_assets)
            for row in current.values():
                key = item_key(row['url'])
                previous_row = articles.get(key)
                if previous_row and previous_row['published_at'] < row['published_at']:
                    row['published_at'] = previous_row['published_at']
                if previous_row:
                    row['retrieved_at'] = previous_row['retrieved_at']
                if row != previous_row:
                    articles[key] = row
            last_success = retrieved_at
            status = 'observed'
        except (ValueError, KeyError, TypeError, AttributeError, URLError, TimeoutError, ElementTree.ParseError) as exc:
            status = 'unavailable'
            error = f'HTTP {exc.code}' if isinstance(exc, HTTPError) else type(exc).__name__
        items = sorted((reviewed_source_row(name,row) for row in articles.values() if row['published_at'] >= cutoff),
                       key=lambda row: (row['published_at'], row['url']), reverse=True)
        return name, dict(status=status, last_success=last_success, latest_published_at=items[0]['published_at'] if items else None,
                          items=items[:8 if name in PROJECT_FEEDS or name in BRIEF_FEEDS else LIMIT], **({'error': error} if error else {}))

    with ThreadPoolExecutor(max_workers=8) as pool:
        sources = dict(pool.map(collect, URLS))
    timed_rows = {item_key(row['url']): row for name, source in sources.items() for row in source['items']
                  if (name not in PROJECT_FEEDS or row.get('technical_log') is False) and row.get('date_kind') != 'date'}
    recent = {url for url, row in timed_rows.items()
              if now - timedelta(days=1) <= datetime.fromisoformat(row['published_at']) <= now}
    report = dict(version=1, checked_at=now.isoformat(), sources=sources, edition=news_edition(sources, now, editorial),
                  publication=dict(newest_at=max((row['published_at'] for row in timed_rows.values()), default=None),
                                   confirmed_past_24h=len(recent)))
    report['editorial_health']=editorial_health(sources,report['edition'],now,PROJECT_FEEDS)
    story_rows = {url: item for url, item in timed_rows.items()
                  if now - timedelta(hours=72) <= datetime.fromisoformat(item['published_at']) <= now}
    on_time = sum(timedelta(0) <= datetime.fromisoformat(item['retrieved_at'])
                  - datetime.fromisoformat(item['published_at']) <= timedelta(hours=2)
                  for item in story_rows.values())
    observed = [name for name, result in sources.items() if result['status'] == 'observed']
    project_observed = sum(name in PROJECT_FEEDS for name in observed)
    editorial_observed = len(observed) - project_observed
    unavailable_editorial = sorted(name for name in sources if name not in observed and name not in PROJECT_FEEDS)
    date_only_recent = {item_key(row['url']) for name, source in sources.items() if name not in PROJECT_FEEDS
                        for row in source['items'] if row.get('date_kind') == 'date'
                        and (now - timedelta(days=1)).date() <= datetime.fromisoformat(row['published_at']).date() <= now.date()}
    report['news_health'] = dict(
        retrieved=editorial_observed,
        expected=len(sources) - len(PROJECT_FEEDS),
        source_breakdown={
            'editorial_feeds': dict(expected=len(sources) - len(PROJECT_FEEDS), retrieved=editorial_observed),
            'project_release_feeds': dict(expected=len(PROJECT_FEEDS), retrieved=project_observed),
            'all_feeds': dict(expected=len(sources), retrieved=len(observed)),
        },
        publication_basis=dict(confirmed_24h=len(recent), date_only_today_or_yesterday=len(date_only_recent),
                               unavailable_editorial=unavailable_editorial),
        verified_past_72h=len(story_rows), retrieved_within_two_hours=on_time,
        matched_assets=sorted((names or {}).keys()))
    scheduled = previous.get('last_scheduled')
    history = previous.get('scheduled_history', [scheduled] if scheduled else [])
    if trigger in {'schedule', 'workflow_dispatch', 'workflow_run', 'push'} and re.fullmatch(r'[0-9]{1,20}', run_id or ''):
        receipt = dict(trigger=trigger, run_id=run_id, checked_at=now.isoformat(), source_count=len(sources),
                       retrieved=observed)
        report['run'] = receipt
        if trigger == 'schedule':
            scheduled = receipt
            history = [*filter(lambda run: run['run_id'] != run_id, history), receipt]
    if scheduled:
        report['last_scheduled'] = scheduled
    report['scheduled_history'] = history[-48:]
    return report


def market_readings(now, previous, inbox=None, *, ranking_symbols=()):
    quotes, volumes, audit = collect_quotes(set(IDENTITIES), now)
    if inbox is not None:
        saved = turnover_archive.append(turnover_archive.read(inbox), volumes, datetime.now(timezone.utc).isoformat(),
                                        ranking_symbols=ranking_symbols)
        turnover_archive.write(saved, inbox)
        print('Turnover inbox:', len(saved), 'slots;',
              len(saved[-1]['values']) if saved else 0, 'assets in latest slot')
    _, converted, rates = collect_rate({}, now.date(), quotes)
    prices = dict(previous.get('price', {}))
    turnover = dict(previous.get('volume', {}))
    for symbol, quote in quotes.items():
        if symbol in converted and quote['time'] >= prices.get(symbol, {}).get('time', ''):
            prices[symbol] = dict(quote, value=converted[symbol]['amount_jpy'])
    for symbol, quote in volumes.items():
        value = quote_conversion(dict(quote, amount_usd=quote['volume_usd_24h']), rates, None)
        if value and quote['time'] >= turnover.get(symbol, {}).get('time', ''):
            turnover[symbol] = dict(quote, value=value['amount_jpy'])
    if alt := collect_sol(datetime.now(timezone.utc)):
        when = datetime.fromtimestamp(alt['observed'], timezone.utc).isoformat()
        value = quote_conversion(dict(time=when, amount_usd=alt['usd']), rates, None)
        if value and when >= turnover.get('SOL', {}).get('time', ''):
            turnover['SOL'] = dict(time=when, retrieved_at=datetime.fromtimestamp(alt['retrieved'], timezone.utc).isoformat(),
                                   value=value['amount_jpy'], volume_usd_24h=alt['usd'], source_url=SOL_TURNOVER)
    cutoff = (now - timedelta(days=7)).isoformat()
    return dict(feed=audit['feeds']['live']['state'], price={s:q for s,q in prices.items() if q['time'] >= cutoff},
                volume={s:q for s,q in turnover.items() if q['time'] >= cutoff},
                table=collect_market_table(previous.get('table', {}), rates, cutoff),
                coinlore=coinlore.collect())


def workflow_fetch(url, ttl):
    endpoint = urlsplit(url)
    if endpoint.netloc != 'api.github.com' or not os.getenv('GH_TOKEN'):
        return get(url, ttl)
    require_approved(url)
    # Use the workflow's built-in GitHub credentials only for approved public
    # GitHub API requests. The independent index contains just public facts.
    path = endpoint.path + ('?' + endpoint.query if endpoint.query else '')
    try:
        result = subprocess.run(['gh', 'api', '--hostname', 'github.com', path], check=True,
                                capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as error:
        raise URLError('GitHub API request failed') from error
    return result.stdout, datetime.now(timezone.utc).isoformat()


def publish_posts(path, report):
    origin = 'https://crypto-intelligence.pages.dev'
    now = datetime.now(timezone.utc)
    try:
        source, _ = get(FSA, 3600)
        _, operators = registry(source)
        _, supplemental, notices, _ = documented_spot(operators, now)
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, StopIteration, BadZipFile):
        operators, supplemental, notices = [], {}, []
    names = name_map(dict(operators=operators, supplemental_assets=supplemental))
    news = {}
    for feed in catalog():
        for row in report['sources'][feed['id']]['items']:
            for symbol in {feed['asset']} - {''} | set(row.get('symbols', [])):
                news.setdefault(symbol, []).append(dict(url=row['url'], published_at=row['published_at'],
                    title={'ja':row.get('title_ja') or row['title'], 'en':row['title']}))
    for items in news.values():
        items.sort(key=lambda item:item['published_at'], reverse=True)
    post = top3_posts(report['market'], spot_symbols(notices), names, news, datetime.now(timezone.utc), origin,
                      (report.get('run') or {}).get('run_id'))
    post['image'] = save_top3_image(path.parent / POST_ART_DIR, post)
    payload = json.dumps(post, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n'
    if len(payload.encode()) > 32 * 1024:
        raise ValueError('Market posts exceed the size budget')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(path)
    print('Shareable 24h gainers:', [row['symbol'] for row in post['items']])


def main():
    import sys
    path = Path(sys.argv[1])
    previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    guides = guide_catalog()
    alternate_names = dict(CORE_NAMES, **{symbol: row['name'] for symbol, row in guides.items() if 'name' in row})
    ranking_symbols = set()
    try:
        source, _ = get(FSA, 3600)
        _, operators = registry(source)
        from ci.operators import SUPPLEMENTAL_ASSETS
        names = name_map(dict(operators=operators, supplemental_assets=SUPPLEMENTAL_ASSETS))
        # The hourly inbox often captures a slot before the market build. Save
        # contemporaneous provider medians there too, using the same verified
        # domestic spot eligibility. Never infer a median for an old slot.
        _, _, notices, _ = documented_spot(operators, datetime.now(timezone.utc))
        ranking_symbols = spot_symbols(notices)
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, StopIteration, BadZipFile):
        names = {}
    names = {symbol: names.get(symbol, symbol) for symbol in guides}
    report = refresh(previous, datetime.now(timezone.utc), fetch=workflow_fetch, trigger=os.getenv('GITHUB_EVENT_NAME'),
                     run_id=os.getenv('GITHUB_RUN_ID'), names=names, alternate_names=alternate_names,
                     editorial=MARKET_BRIEFINGS)
    if report.get('run'):
        if os.getenv('CI_NEWS_SCHEDULE'):
            report['run']['schedule'] = os.environ['CI_NEWS_SCHEDULE']
        if os.getenv('CI_NEWS_RECOVERY') == 'true':
            report['run']['requested_by'] = ('scheduled_news_recovery' if report['run']['trigger'] == 'schedule'
                                             else 'failed_schedule_recovery')
        elif os.getenv('CI_MARKET_RECOVERY') == 'true':
            report['run']['requested_by'] = 'scheduled_market_recovery'
        elif os.getenv('CI_FRESHNESS_WATCHDOG') == 'true':
            report['run']['requested_by'] = 'freshness_watchdog'
    report['quantum'] = watch_quantum(previous.get('quantum', {}), report['sources'], datetime.now(timezone.utc),
                                      fetch=workflow_fetch)
    report['market'] = market_readings(datetime.now(timezone.utc), previous.get('market', {}),
                                       path.with_name('turnover-observations.json'), ranking_symbols=ranking_symbols)
    report['post_material'] = hourly_post_material(report['market']['table'], datetime.now(timezone.utc),
                                                   'https://crypto-intelligence.pages.dev')
    publish_posts(path.with_name('market-posts.json'), report)
    official = listings.save(path.with_name('official-listings.json'), (
        item['listing'] for source in report['sources'].values() for item in source['items'] if 'listing' in item))
    print('Confirmed spot listing notices archived:', len(official))
    body = json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n'
    if len(body.encode()) > 256 * 1024:
        raise ValueError('Official release index exceeds its limit')
    temp = path.with_suffix('.tmp')
    temp.write_text(body, encoding='utf-8')
    temp.replace(path)
    edition = {key: report[key] for key in ('checked_at', 'edition', 'editorial_health')}
    path.with_name('news-edition.json').write_text(
        json.dumps(edition, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print('Checked at', report['checked_at'], 'publication', report['publication'])
    print({name: dict(status=source['status'], items=len(source['items']), last_success=source['last_success'])
           for name, source in report['sources'].items()})


if __name__ == '__main__':
    main()
