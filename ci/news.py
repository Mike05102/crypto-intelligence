"""Bilingual factual notes from permitted official sources."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.sources import (COINCHECK_NAC, FSA_NEWS, GMO_MNT_NOTICE, RELEASE_FEEDS, RELEASE_REPOSITORIES,
                        SNPT_LISTED_AT, SNPT_LISTING_REVIEWED_AT, ZAIF_SNPT_LISTING)

XRP = {
    'id': 'xrpl-xls-66-update-2026-12-01', 'symbol': 'XRP', 'category': 'protocol',
    'state': 'pre_activation_review', 'published_at': '2026-12-01T16:57:51+00:00', 'event_date': None,
    'reviewed_at': '2026-12-02',
    'url': 'https://x.com/XRPLOperations/status/2127809412936925343',
    'related': 'https://xls.xrpl.org/xls/XLS-0066-lending-protocol.html',
    'amendments': 'https://xrpl.org/resources/known-amendments#lendingprotocol',
    'title': ['XRPL融資機能、公開前の修正と再検証へ', 'XRPL lending requires fixes and re-verification before launch'],
    'change': ['XRPL Operationsは、有効化前の形式検証で修正すべき問題が見つかったと公表した。新しい有効化日と実際の票数は一次情報から確認できていない。',
               'XRPL Operations reported that pre-activation formal verification found issues requiring fixes. A revised activation date and the actual validator tally remain unverified from primary sources.'],
    'why': ['融資機能をいつ利用できるかは修正と独立検証に左右される。公式改正一覧の既定票は実際のバリデーター投票数を示さない。',
            'Availability depends on fixes and independent verification. The default vote in the amendments reference does not give the actual validator tally.'],
    'next': ['修正・再検証結果、改正一覧の投票・有効化状態を確認する。', 'Check the re-verification results and voting and activation status in the amendments reference.'],
}


EDITORIAL_RELEASES = (
    dict(symbol='NAC', category='listing', state='published', event_date='2026-10-08',
         url=COINCHECK_NAC, published_at='2026-10-08', reviewed_at='2026-12-03',
         title=['CoincheckがNACを取扱い、NOT A HOTEL DAOに取引基盤を提供',
                'Coincheck lists NAC and provides trading infrastructure to NOT A HOTEL DAO'],
         change=['Coincheckは10月8日にNACの取扱いを開始。NOT A HOTEL DAOが同社の組み込み取引基盤を採用したことも公表した。',
                 'Coincheck began handling NAC on October 8 and announced that NOT A HOTEL DAO adopted its embedded trading infrastructure.'],
         why=['Coincheckの公式取扱表でNACは販売所に掲載されています。販売所では注文板の指値ではなく、業者の提示価格で取引します。',
              'Coincheck lists NAC on its dealer service. Customers trade against the operator’s quotes rather than placing limit orders in an order book.'],
         next=['販売所の提示価格・最低注文額と、NOT A HOTEL DAO側で利用できる機能を確認する。',
               'Check the dealer quote and minimum order, and verify which features are available within NOT A HOTEL DAO.']),

    dict(symbol='ARB', category='protocol', state='published', event_date=None,
         url='https://github.com/OffchainLabs/nitro/releases/tag/v3.12.4',
         published_at='2026-11-19T22:21:44+00:00', reviewed_at='2026-12-03',
         title=['Nitro、条件付き取引の待機件数を制限できるように',
                'Nitro adds an optional cap on pending conditional transactions'],
         change=['Nitro v3.12.4は待機中の条件付き取引に上限を設定できるようにした。既定では上限は無効。JSON-RPC要求の集中時にブロック生成が止まる問題も修正した。',
                 'Nitro v3.12.4 lets operators cap pending conditional transactions. The cap is off by default. The release also fixes a block production stall during RPC bursts.'],
         why=['上限を有効にしたノードでは、混雑時に条件付き取引が受け付けられない場合がある。上限到達とネットワーク全体の障害を区別できる。',
              'Nodes with the cap enabled may reject conditional submissions under load. This makes it possible to distinguish a local queue limit from a network-wide incident.'],
         next=['運用者は上限設定と新設の待機・拒否メトリクスを確認する。',
               'Operators can inspect the configured cap and the new pending and rejected transaction metrics.']),
    dict(symbol='AVAX', category='protocol', state='published', event_date=None,
         url='https://github.com/ava-labs/avalanchego/releases/tag/v1.15.3',
         published_at='2026-11-05T22:47:12+00:00', reviewed_at='2026-12-03',
         title=['AvalancheGo、C-ChainのRPCでシミュレーションのガス使用量を返す',
                'AvalancheGo exposes simulation gas usage on C-Chain RPC responses'],
         change=['v1.15.3は完了したeth_callの合計ガス使用量をRPC応答ヘッダーで返す。C-Chainのフィルターとログを扱うAPIは個別に無効化できるようになった。',
                 'Version 1.15.3 adds an RPC response header with total gas used by completed eth_call simulations. C-Chain filter and log APIs can now be disabled independently.'],
         why=['アプリ開発者は呼び出しの費用見積もりを調べやすくなる。提供されるログAPIはノード運用者の設定によって異なる場合がある。',
              'App developers gain a way to inspect simulation costs. Available log APIs can vary with node configuration.'],
         next=['接続先のバージョン、Gas-Usedヘッダーの有無とログAPIの可用性を確認する。',
               'Check the node version, the Gas-Used header and log API availability at the chosen endpoint.']),

    dict(symbol='MNT', category='listing', state='published', event_date='2026-10-31',
         url=GMO_MNT_NOTICE, published_at='2026-11-18T03:11:00+00:00', reviewed_at='2026-12-03',
         title=['GMOコインでMNTの現物取扱い開始', 'GMO Coin opens spot trading for MNT'],
         change=['GMOコインは10月31日からMNTを販売所と現物板取引で扱ったと、11月18日に公表した。',
                 'On November 18, GMO Coin confirmed that its dealer service and spot order book opened for MNT on October 31.'],
         why=['円建てで購入する際に、業者提示価格と板の注文価格を比較できる取扱方式が加わった。',
              'The launch added JPY purchase routes with dealer quotes and order-book pricing.'],
         next=['最新の取扱方式と注文数量・約定条件を取引前に公式取引案内で確認する。',
               'Check the operator’s current trading guide for available order types, size and execution terms.']),

    dict(symbol='SUI', category='protocol', state='published', event_date=None,
         url='https://github.com/MystenLabs/sui/releases/tag/mainnet-v1.85.2',
         published_at='2026-12-02T20:15:12+00:00', reviewed_at='2026-12-03',
         title=['Sui、パッケージ公開・更新の料金を変更する実装を収録',
                'Sui release includes a new fee for publishing and upgrading packages'],
         change=['プロトコル143の実装では、パッケージの公開・更新ごとに1 SUI、モジュールと依存項目ごとに各0.01 SUIを課す。144では重複送信が集中した際にバリデーターが送信を分散する仕組みを有効にする。',
                 'Protocol 143 charges 1 SUI per publish or upgrade command plus 0.01 SUI for each module and dependency. Protocol 144 lets validators stagger submissions when duplicate transactions build up.'],
         why=['アプリ開発者はデプロイ時のガス予算を見直す必要がある。後者は混雑時の重複処理を抑えるための変更。',
              'App teams need to review deployment gas budgets. The validator change aims to reduce duplicate work during heavy traffic.'],
         next=['バージョン1.85.2の公開を確認。実際に適用される料金は、接続先ネットワークのプロトコル版を確認する。',
               'Version 1.85.2 is published. Check the protocol version running on the target network before applying the new fee.']),
    dict(symbol='OP', category='protocol', state='published', event_date=None,
         url='https://github.com/ethereum-optimism/optimism/releases/tag/kona-host%2Fv1.10.0',
         published_at='2026-12-02T15:18:46+00:00', reviewed_at='2026-12-03',
         title=['Optimism系の証明ツールを更新、停止するケースを修正',
                'Optimism proof tooling update fixes cases where proofs stalled'],
         change=['kona-host 1.10.0は、一部のブロックを再実行した際に証明生成が終わらない問題を修正。OP Mainnetなど4ネットワーク系統のLagoon設定を同梱した。',
                 'Kona-host 1.10.0 fixes proof generation that stalled when replaying certain blocks. It includes Lagoon configuration for four networks, including OP Mainnet.'],
         why=['取引を検証するチャレンジャーの運用に関わる。対象ネットワークの運用者は対応するkona-clientも準備する必要がある。',
              'This affects challengers that verify chain execution. Operators on the affected networks also need the matching kona-client.'],
         next=['本番向けのLagoon予定は2027年1月11日16:00 UTC。ツールの公開と、ネットワークでの有効化を区別して確認する。',
               'Lagoon is scheduled for January 11, 2027 at 16:00 UTC on the affected mainnets. Check activation separately from the tooling release.']),
)


def parse(body, retrieved):
    root = ElementTree.fromstring(body)
    channel = root.find('channel')
    if channel is None:
        raise ValueError('Unexpected RSS schema')
    notes = {}
    for item in channel.findall('item'):
        headline = item.findtext('title') or ''
        if not any(term in headline for term in ('暗号資産', '仮想通貨', 'ステーブルコイン')):
            continue
        url = item.findtext('link') or ''
        address = urlsplit(url)
        if address.scheme != 'https' or address.netloc != 'www.fsa.go.jp':
            continue
        raw = (item.findtext('pubDate') or '').replace(' JST', ' +0900')
        try:
            published = parsedate_to_datetime(raw)
        except ValueError:
            continue
        if published.tzinfo is None or published > datetime.fromisoformat(retrieved):
            continue
        warning = '無登録' in headline
        notes[url] = dict(id=url, symbol=None, category='regulation', state='published', url=url,
                          published_at=published.astimezone(timezone.utc).isoformat(), event_date=None,
                          retrieved_at=retrieved,
                          title=['金融庁が無登録交換業者への注意情報を更新', 'FSA updates notice on unregistered exchange operators']
                                if warning else ['金融庁の暗号資産関連情報', 'FSA issues a crypto-related notice'],
                          change=['無登録の交換業者に関する当局の情報が更新された。', 'Japan’s regulator updated its information on unregistered exchange operators.']
                                 if warning else ['金融庁が暗号資産に関連する情報を公表した。', 'Japan’s regulator published a crypto-related notice.'],
                          why=['国内の登録状況を確認するための資料。個別銘柄の上場を示すものではない。', 'The notice provides regulatory context. It does not establish an individual asset listing.'],
                          next=['公式資料で対象、適用日、変更内容を確認する。', 'Check the official notice for scope, effective date and details.'])
    return sorted(notes.values(), key=lambda row: row['published_at'], reverse=True)


def parse_releases(body, symbol, retrieved):
    document = json.loads(body)
    if not isinstance(document, list):
        raise ValueError('Unexpected release list')
    cutoff = datetime.fromisoformat(retrieved)
    repo = RELEASE_REPOSITORIES[symbol]
    prefix = f'/{repo}/releases/tag/'
    entries = {}
    for release in document:
        if release.get('draft') or release.get('prerelease'):
            continue
        tag = release.get('tag_name') or ''
        url = release.get('html_url') or ''
        address = urlsplit(url)
        try:
            published = datetime.fromisoformat((release.get('published_at') or '').replace('Z', '+00:00'))
        except (AttributeError, ValueError):
            continue
        if (not re.fullmatch(r'[A-Za-z0-9._/@+-]{1,96}', tag) or address.scheme != 'https'
                or address.netloc != 'github.com' or not address.path.lower().startswith(prefix.lower())
                or address.query or address.fragment or not published.tzinfo or published > cutoff):
            continue
        entries[url] = dict(
            id=url, symbol=symbol, category='protocol', state='published', url=url, technical_log=True,
            published_at=published.astimezone(timezone.utc).isoformat(), event_date=None, retrieved_at=retrieved,
            title=[f'{symbol} 関連クライアントのリリース {tag}', f'{symbol} software release {tag}'],
            change=[f'{repo} がバージョン {tag} を一般公開した。',
                    f'{repo} published version {tag}.'],
            why=['公開バージョンは運用者が更新内容を確認する手掛かり。ネットワーク上の有効化時点は別途確認が必要。',
                 'A public version lets operators review an update. Network activation requires separate evidence.'],
            next=['リンク先で変更点、対象ネットワーク、移行や署名確認の手順を確認する。',
                  'Check the linked release for changes, target networks, migration steps and signatures.'])
    return list(entries.values())


def collect_releases(symbols):
    def fetch(symbol):
        try:
            body, retrieved = get(RELEASE_FEEDS[symbol], 21600)
            return symbol, 'observed', parse_releases(body, symbol, retrieved)
        except (ValueError, KeyError, TypeError, AttributeError, URLError, TimeoutError):
            return symbol, 'unavailable', []

    candidates = sorted(RELEASE_FEEDS.keys() & symbols)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(fetch, candidates))


def collect(symbols):
    try:
        body, retrieved = get(FSA_NEWS, 21600)
        entries = parse(body, retrieved)
        state = 'observed'
    except (ValueError, TypeError, URLError, TimeoutError, ElementTree.ParseError):
        state, retrieved, entries = 'unavailable', None, []
    release_state = {}
    for symbol, status, items in collect_releases(symbols):
        release_state[symbol] = status
        entries.extend(items)
    # Keep previously collected publication facts and their original retrieval times
    # when a shared GitHub API address hits a limit or a release rolls out of the feed.
    cached = json.loads(Path('data/official-release-archive.json').read_text(encoding='utf-8'))
    live_ids = {entry['id'] for entry in entries}
    for symbol in sorted(cached.keys() & release_state.keys()):
        record = cached[symbol]
        notes = parse_releases(json.dumps(record['releases']), symbol, record['retrieved_at'])
        entries.extend(note for note in notes if note['id'] not in live_ids)
    entries.append(XRP)
    if 'SNPT' in symbols:
        entries.append(dict(
            id=ZAIF_SNPT_LISTING, url=ZAIF_SNPT_LISTING, symbol='SNPT', category='listing', state='published',
            published_at=SNPT_LISTED_AT, event_date=SNPT_LISTED_AT[:10], retrieved_at=SNPT_LISTING_REVIEWED_AT,
            title=['ZaifでSNPTの現物取扱い開始', 'Zaif started SNPT spot trading'],
            change=['Zaifは2024年12月4日18時（日本時間）の取扱開始を公表した。',
                    'Zaif confirmed an opening time of 18:00 JST on December 4, 2024.'],
            why=['上場分析の基準時刻に使える国内取扱いの記録。',
                 'The confirmation anchors a historical analysis of the domestic listing.'],
            next=['上場前後の価格推移には、別途時刻付きの許諾済み取引データが必要。',
                  'Price changes around the listing require separate licensed trade observations.']))
    for article in EDITORIAL_RELEASES:
        if article['symbol'] in symbols:
            url = article['url']
            entries = [entry for entry in entries
                       if entry['url'].replace('%2F', '/') != url.replace('%2F', '/')]
            entries.append(dict(article, id=url))
    entries.sort(key=lambda row: row['published_at'] or '', reverse=True)
    return dict(feed_state=state, retrieved_at=retrieved, release_state=release_state, items=entries)
