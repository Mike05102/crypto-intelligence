"""Bilingual factual notes from permitted official sources."""
import json
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.reviewed_news import editorial_facts
from ci.listings import listing_news
from ci.market_topics import NEWS as TOPIC_NEWS, QUANTUM
from ci.operators import (BACKSEAT_HOURS, BACKSEAT_MODES, BINANCE_JP_BOOK_PAUSE, BINANCE_JP_PAUSED,
                          BITPOINT_CLOSURE, BITPOINT_DELIST, BITPOINT_DELIST_AT, BITPOINT_DELISTED, BITPOINT_END,
                          BTCBOX_LIMITS, BITTRADE_END, BITTRADE_ENDING, BITTRADE_MODE_END, BITTRADE_SPOT, COINCHECK_END,
                          COINCHECK_ENDING, COINCHECK_SPOT_END, GAIA_PAUSE, LASER_ASSETS, LASER_LAUNCH,
                          MERCOIN_BROKERAGE_END, MERCOIN_END, MERCOIN_ENDING)
from ci.sources import (COINCHECK_NAC, FSA_NEWS, GMO_MNT_NOTICE, HOURLY_RELEASE_ASSETS, RELEASE_FEEDS, RELEASE_REPOSITORIES,
                        SBLOX_LISTING, SNPT_LISTED_AT, SNPT_LISTING_REVIEWED_AT, ZAIF_SNPT_LISTING)

RELEASE_ARCHIVE = Path('data/official-release-archive.json')
MAX_RELEASES_PER_ASSET = 12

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


MARKET_BRIEFINGS = (
    dict(symbol='ETH', category='protocol', state='scheduled',
         url='https://github.com/ethereum/pm/issues/2353',
         published_at='2026-12-19T09:10:14+00:00', event_date='2026-12-29',
         title=['Ethereum、次回の実行層開発会議の議題を公開', 'Ethereum posts its next execution-layer developer agenda'],
         change=['開発チームは12月29日の次回会議を案内しました。12月17日の会議記録では、次期更新Hegotáでアカウントの耐量子化に向けた変更を取り上げる方針が示されました。',
                 'Developers posted the agenda for the December 29 call. The December 17 meeting record shows that Hegotá is scheduled to include work on migration to post-quantum accounts.'],
         why=['会議での採用方針と本番稼働は別の段階です。ウォレットの対応時期は今後の試験と正式発表で確認できます。',
              'Scheduling a change is one step toward rollout. Tests and activation announcements will clarify when wallets can support it.'],
         references=[dict(label='Ethereum development calendar', url='https://pq.ethereum.org/calendar/')]),
    dict(symbol='BTC', category='market', date_kind='reported',
         url='https://farside.co.uk/bitcoin-etf-flow-all-data/',
         published_at='2026-12-20T11:12:00+00:00', event_date='2026-12-18',
         title=['米国の現物ビットコインETF、12月18日は小幅な資金流入', 'U.S. spot Bitcoin ETFs had a small net inflow on December 18'],
         change=['12月20日の報道が取り上げた12月18日の米国取引分について、Farsideの全銘柄集計では純流入が1,260万ドルでした。',
                 'Farside’s full table shows a net inflow of $12.6 million for the December 18 U.S. session, as covered on December 20.'],
         why=['ETFへの資金の出入りは投資家需要の一つの目安です。週末の取引やビットコイン価格の方向とは区別して見ます。',
              'ETF flows are one measure of investor demand. The figure covers Friday’s fund flows and does not establish a direction for Bitcoin prices.'],
         references=[dict(label='iShares IBIT', url='https://www.ishares.com/us/products/333011/ishares-spot-bitcoin-trust-etf'),
                     dict(label='CryptoSlate', url='https://cryptoslate.com/blackrocks-bitcoin-etf-drew-19-million-the-other-11-had-6-million-in-net-outflows/')]),
    dict(symbol='BTC', category='market', date_kind='reported', state='scheduled',
         url='https://www.cmegroup.com/markets/cryptocurrencies/bitcoin/bitcoin/calendar/options',
         published_at='2026-12-19T17:34:00+00:00', event_date='2026-12-24',
         title=['BTCオプション、年末の満期日はCMEとDeribitで異なる', 'CME and Deribit Bitcoin options have different Christmas expiries'],
         change=['取引所の契約日程では、CMEの12月限は12月24日、Deribitの12月25日限は25日17:00（日本時間）に満期を迎えます。',
                 'CME lists December 24 for its December contract. Deribit’s December 25 series expires on December 25 at 08:00 UTC.'],
         why=['両市場のポジションやヘッジ調整の締切が異なります。満期の日程から価格の上昇・下落は判断できません。',
              'Positions and hedges have different deadlines across the two venues. The expiry dates alone do not indicate a price direction.'],
         references=[dict(label='Deribit settlement', url='https://support.deribit.com/hc/en-us/articles/29734325712413-Settlement'),
                     dict(label='TokenPost', url='https://www.tokenpost.com/news/investing/78909')]),
)


EDITORIAL_RELEASES = (
    dict(symbol='FIL', category='protocol', state='published',
         url='https://github.com/filecoin-project/lotus/releases/tag/v1.39.2',
         published_at='2026-12-10T20:01:09+00:00', retrieved_at='2026-12-10T20:46:42+00:00',
         event_date='2026-12-10', reviewed_at='2026-12-10',
         title=['FilecoinのLotus更新、Ethereum向け接続機能を標準で有効化',
                'Filecoin’s Lotus update enables Ethereum RPC by default'],
         change=['Lotus v1.39.2は、Ethereum互換RPCとイベント検索に使う索引を標準で有効にした。索引の保存期間は初期設定で7日になる。',
                 'Lotus v1.39.2 enables Ethereum-compatible RPC and event indexing by default. The index now defaults to seven days of retention.'],
         why=['一部の既存設定では更新後にノードが起動しない。RPCを提供する事業者やアプリの接続先に影響しうる。',
              'Some existing configurations prevent nodes from starting after the update. This may affect RPC providers and the apps that connect to them.'],
         next=['ノード運用者は索引の設定と保存期間を確認する。アプリ開発者は接続先が提供する履歴の範囲を確認する。',
               'Node operators should check index and retention settings. App developers should confirm how much history their provider serves.']),
    dict(symbol='DOT', category='protocol', state='published',
         url='https://github.com/paritytech/polkadot-sdk/releases/tag/polkadot-stable2606-6',
         published_at='2026-12-10T16:57:02+00:00', retrieved_at='2026-12-10T20:46:41+00:00',
         event_date='2026-12-10', reviewed_at='2026-12-10',
         title=['Polkadot SDK、再起動時に最終確定の同期が止まる問題を修正',
                'Polkadot SDK fixes a finality sync stall after restart'],
         change=['安定版SDKの修正には、再起動後にブロックの最終確定を追えなくなる場合への対処が含まれる。今回は開発ライブラリの配布で、実行ファイルやコンテナは提供されない。',
                 'The stable SDK patch addresses a case where a restarted node can stop tracking finalized blocks. The release provides development libraries and ships without binaries or containers.'],
         why=['この修正が利用者に届く時期は、各ネットワークのノードが新しいSDKでビルドされ、更新される時期による。',
              'Users benefit when networks rebuild their node software with the updated SDK and roll it out.'],
         next=['利用するネットワークのノード更新告知と採用バージョンを確認する。',
               'Watch for node upgrade notices and check the SDK version adopted by the network you use.']),
    dict(symbol=None, symbols=['BTC', 'ETH'], category='regulation', state='published',
         url='https://www.cftc.gov/PressRoom/PressReleases/9331-26',
         published_at='2026-11-23T22:00:00+00:00', event_date='2026-11-23', reviewed_at='2026-12-10',
         title=['米CFTCスタッフ、デリバティブ事業者の暗号資産算入を整理',
                'CFTC staff clarifies crypto assets in derivatives operators’ financial resources'],
         change=['CFTCスタッフは、一部の事業者がBTC・ETH・決済用ステーブルコインを、適切な評価減を適用したうえで12か月分の事業費用を賄う財務要件に算入できると説明した。別枠の流動性要件には算入できない。',
                 'CFTC staff said eligible operators could count bitcoin, ether and payment stablecoins toward resources covering 12 months of operating costs, subject to haircuts. These assets do not qualify for the separate liquidity requirement.'],
         why=['規制下のデリバティブ事業者が保有資産をどう評価するかに関わる。見解はスタッフ文書の段階で、拘束力のある新規則と区別する。',
              'This affects how regulated derivatives operators value their holdings. The publication is a staff view and carries a different status from a binding rule.'],
         next=['評価減の適用実務と、委員会が今後正式な規則や追加文書を出すかを確認する。',
               'Watch how firms apply haircuts and whether the Commission issues a formal rule or further guidance.']),
    dict(symbol=None, symbols=['BTC', 'BCH', 'LTC', 'ETH'], category='service', state='published',
         url=BTCBOX_LIMITS, published_at='2026-09-16', event_date='2026-09-21', reviewed_at='2026-12-04',
         title=['BTCBOXの現物取引所は指値注文に制限', 'BTCBOX restricts order-book trading to limit orders'],
         change=['9月21日から、成行注文とAPIの利用を停止し、市場価格から5%を超えて離れる注文を制限すると告知した。',
                 'From September 21, the operator announced suspension of market orders and API access, and a price band within 5% of its market reference.'],
         why=['板取引の操作には指値と価格範囲の条件がある。販売所の提示価格による売買とは条件が異なる。',
              'Order-book users need to enter a limit price inside the stated range. The dealer service has its own trading conditions.'],
         next=['制限解除や注文価格の範囲を、BTCBOXの最新の取引案内で確認する。',
               'Check the operator’s latest notice for lifting of restrictions and its accepted price range.']),
    dict(symbol='HBAR', symbols=['BNB'], category='listing', state='published',
         url='https://www.binance.com/ja/support/announcement/detail/8ca07e356efe4fcbb3daebf1d88b3417',
         published_at='2026-11-18', event_at='2026-11-20T12:00:00+09:00', event_date='2026-11-20',
         reviewed_at='2026-12-04',
         title=['Binance Japan、HBAR/BNBの現物ペアを終了', 'Binance Japan removes the HBAR/BNB spot pair'],
         change=['11月20日正午（日本時間）に、現物のHBAR/BNBペアと同ペア向け取引ボットを終了すると公表した。',
                 'The operator announced the end of the HBAR/BNB spot pair and its associated trading bots at noon JST on November 20.'],
         why=['対象はHBARとBNBの組み合わせ。残る取引ペアや販売所の利用状況は方式別に確認する必要がある。',
              'The change applies to this specific pair. Remaining spot pairs and dealer availability require separate checks.'],
         next=['HBARの取引を比較する場合は、利用できる取引ペアと決済通貨を確認する。',
               'Check available pairs and their quote currencies when comparing HBAR markets.']),
    dict(symbol=None, category='service', state='resolved',
         url='https://www.binance.com/ja/support/announcement/detail/5413cdde278f421ba537de2256033a15',
         published_at='2026-12-02', event_at='2026-12-01T22:30:00+09:00', event_date='2026-12-01',
         reviewed_at='2026-12-04',
         title=['Binance Japan、約1時間の暗号資産出庫障害を復旧', 'Binance Japan restores withdrawals after an approximately one-hour incident'],
         change=['12月1日22時30分ごろから出庫しづらい状態が約1時間続いた。翌日の公式告知では原因となった技術的な問題は解消し、滞留分は順次処理中だった。',
                 'Withdrawals were disrupted for about an hour from 22:30 JST on December 1. The operator reported that it had resolved the technical problem and was processing the backlog.'],
         why=['システムの復旧後も、障害中に送信した出庫リクエストには順次処理の待ち時間が残る場合があった。',
              'Requests submitted during the incident could remain queued after the service recovered.'],
         next=['当時の出庫は、業者側の処理状況と対象チェーンのトランザクションを照合できる。',
               'For an affected request, compare the operator’s withdrawal status with the corresponding on-chain transaction.']),

    dict(symbol=None, symbols=sorted(BINANCE_JP_PAUSED), category='listing', state='published',
         event_at='2026-10-30T12:00:00+09:00', event_date='2026-10-30',
         url=BINANCE_JP_BOOK_PAUSE, published_at='2026-10-27', reviewed_at='2026-12-03',
         title=['Binance Japan、BTC建て6ペアを廃止し5銘柄の板取引を一時停止',
                'Binance Japan removes six BTC pairs and pauses order-book trading for five assets'],
         change=['流動性と取引量の低下を理由に、10月30日正午にBTC建て6ペアを廃止。ATOM、ETC、RENDER、THETA、XTZは取引所方式を一時停止対象とした。',
                 'Citing lower liquidity and volume, the operator removed six BTC pairs at noon JST on October 30 and paused order-book trading for ATOM, ETC, RENDER, THETA and XTZ.'],
         why=['同じ発表に含まれるTAO/BTCの廃止はペア単位。TAOはこの発表の銘柄単位の板取引休止対象に含まれない。',
              'The same announcement removed the TAO/BTC pair. Its asset-level pause list does not include TAO.'],
         next=['板取引の再開告知と、銘柄ごとに利用できる注文方式を確認する。',
               'Check for a reopening announcement and confirm available order types by asset.']),
    dict(symbol=None, symbols=list(BACKSEAT_MODES), category='listing', state='published', event_date='2026-12-04',
         url=BACKSEAT_HOURS, published_at='2026-11-27', reviewed_at='2026-12-03',
         title=['BACKSEAT、12月4日から取引システムの営業時間を平日9〜21時に変更',
                'BACKSEAT sets weekday trading platform hours to 09:00–21:00 JST from December 4'],
         change=['祝日と年末年始を除く平日9〜21時が営業時間となる。時間外はログイン、発注と取消し、出金などができないと案内している。',
                 'The new hours are 09:00–21:00 JST on weekdays, excluding holidays and the year-end break. Login, order entry and cancellation, and withdrawals are unavailable outside those hours.'],
         why=['営業時間外は業者の提示価格が更新されず、外部市場が指値に達しても事前注文は約定しない。',
              'The platform does not update its quotes outside business hours, so a pending limit order cannot fill then even if an external market reaches the price.'],
         next=['利用する取引方式の受付時間と、次の営業日に注文を見直せる時間を確認する。',
               'Check order hours for the relevant service and when orders can next be reviewed.']),
    dict(symbol=None, symbols=list(LASER_ASSETS), category='listing', state='published', event_date='2026-09-15',
         url=LASER_LAUNCH, published_at='2026-09-15', reviewed_at='2026-12-03',
         title=['Laser Digital Japan、法人向け現物OTCの提供を開始',
                'Laser Digital Japan launches institutional spot OTC trading'],
         change=['9月15日に国内登録業者として暗号資産の大口相対取引を開始した。取引説明書には円建て6銘柄が掲載されている。',
                 'The registered Japanese operator launched bilateral crypto trading on September 15. Its trading guide lists six yen-denominated assets.'],
         why=['対象は法人。国内登録情報を確認する際に、個人が購入できる販売所や板取引と区別する必要がある。',
              'The service is limited to institutional clients and does not add retail access to the listed assets.'],
         next=['取引説明書で対象銘柄、口座要件、決済条件を確認する。',
               'Check the trading guide for eligible assets, account requirements and settlement terms.']),
    dict(symbol='SHX', category='listing', state='published', event_date='2026-12-01',
         url=BITTRADE_SPOT, published_at='2026-12-01', reviewed_at='2026-12-03',
         title=['BitTradeの取引説明書でSHX/JPYの販売所取扱いを確認',
                'BitTrade’s disclosure confirms SHX/JPY dealer trading'],
         change=['12月1日改定の現物取引説明書にSHX/JPYが販売所の取扱ペアとして掲載された。',
                 'The spot-trading disclosure revised on December 1 lists SHX/JPY as a dealer pair.'],
         why=['現物取引方式の確認に使える国内業者の一次資料。金融庁の取得済みスナップショットにないため、業者資料による追加候補として掲載する。',
              'This primary source identifies how SHX can be traded through a Japanese operator. The asset is tracked from this disclosure while the retrieved FSA snapshot omits it.'],
         next=['実際に対応する入出庫ネットワークと購入条件を、取引前に業者の最新資料で確認する。',
               'Check supported deposit and withdrawal networks and current purchase terms before trading.']),
    dict(symbol=None, symbols=sorted(BITTRADE_ENDING), category='listing', state='scheduled',
         event_at=BITTRADE_END, event_date=BITTRADE_END[:10],
         url=BITTRADE_MODE_END, published_at='2026-11-09', reviewed_at='2026-12-03',
         title=['BitTrade、4銘柄で一部の取引方式を12月9日に終了予定',
                'BitTrade schedules changes to trading modes for four assets on December 9'],
         change=['12月9日15時に、BAT・ASTR・COTの板取引と、JASMYの販売所取引を終了する予定。',
                 'The operator plans to end order-book trading in BAT, ASTR and COT and dealer trading in JASMY at 15:00 JST on December 9.'],
         why=['BAT・ASTR・COTは販売所、JASMYは板取引での取扱いが続く。利用できる注文方法や価格の決まり方が変わる。',
              'BAT, ASTR and COT remain on the dealer service, and JASMY remains in the order book. The change affects available order types and price formation.'],
         next=['停止時刻と、継続する取引方式の注文条件を最新の業者告知で確認する。',
               'Check the cutoff and each remaining service’s order conditions in the current operator notice.']),
    dict(symbol=None, symbols=['ADA', 'NIGHT'], category='listing', state='published', event_date='2026-08-24',
         url=SBLOX_LISTING, published_at='2026-09-10', reviewed_at='2026-12-03',
         title=['S.BLOX、NIGHTとADAを販売所で取扱い開始',
                'S.BLOX adds NIGHT and ADA to its dealer service'],
         change=['8月24日にNIGHT/JPYとADA/JPYを販売所に追加した。9月10日更新の告知によると、NIGHTはCardano上のcNIGHTを取り扱う。',
                 'The dealer service added NIGHT/JPY and ADA/JPY on August 24. The notice updated on September 10 specifies the Cardano-network version, cNIGHT.'],
         why=['同一ティッカーでも送付先ネットワークが合わないと入庫できない場合がある。上場記録ではネットワークを区別する。',
              'The same ticker can refer to assets on different networks. A transfer can fail if the receiving service does not support the chosen network.'],
         next=['入出庫の可否とネットワーク指定を、販売所の最新の利用案内で確認する。',
               'Check the dealer’s current deposit and withdrawal status and network requirements.']),
    dict(symbol=None, symbols=['ADA', 'BTC', 'ETH'], category='listing', state='published', event_date='2026-12-02',
         url=GAIA_PAUSE, published_at='2026-12-02', reviewed_at='2026-12-03',
         title=['ガイア、外部トラベルルール障害でWEB両替を一時停止',
                'Gaia suspends online exchange after a travel-rule service outage'],
         change=['交換業者間の通知に使うSygna Bridgeに不具合が生じ、ガイアは12月2日からWEB両替を一時停止した。',
                 'Gaia suspended online exchange from December 2 because an issue with Sygna Bridge disrupted notifications between crypto asset operators.'],
         why=['告知が対象とするのはWEB両替。現金両替機を使う場合は、設置場所ごとの稼働状況と取扱いを確認する必要がある。',
              'The notice covers online exchange. Cash-machine customers need to check operating status and supported assets at their chosen location.'],
         next=['ガイアが外部サービスの復旧と安全性を確認した後の再開告知を確認する。',
               'Check Gaia’s next notice for an online restart after it confirms the external service is working safely.']),
    dict(symbol=None, category='listing', state='scheduled', event_at=BITPOINT_END, event_date=BITPOINT_END[:10],
         url=BITPOINT_CLOSURE, published_at='2026-11-19', reviewed_at='2026-12-03',
         title=['BITPOINT、12月23日に終了しVCTRADEへ移管予定',
                'BITPOINT schedules December 23 closure and transfer to VCTRADE'],
         change=['BITPOINTは12月23日13時にサービスを終了し、口座と資産をVCTRADEへ移管する予定。暗号資産の入出金と日本円の入金は11月30日13時に終了した。',
                 'BITPOINT plans to end service at 13:00 JST on December 23 and transfer accounts and assets to VCTRADE. Crypto deposits and withdrawals and JPY deposits ended at 13:00 JST on November 30.'],
         why=['日本円を新たに入金しての購入はできず、日本円の出金終了日時も移管日に応じて異なる。',
              'New yen deposits are closed, and the yen withdrawal deadline varies by transfer date.'],
         next=['既存利用者ごとに案内される移管日、出金期限、VCTRADEでの取引開始を確認する。',
               'Check the account-specific transfer date, withdrawal deadline and trading availability in VCTRADE.']),
    dict(symbol=None, symbols=sorted(COINCHECK_ENDING), category='listing', state='scheduled',
         event_at=COINCHECK_END, event_date=COINCHECK_END[:10],
         url=COINCHECK_SPOT_END, published_at='2026-11-06', reviewed_at='2026-12-03',
         title=['Coincheck、GRT・IMXなど6銘柄の売買停止を予定',
                'Coincheck schedules trading halt for six assets, including GRT and IMX'],
         change=['GRT、IMX、LSK、MANA、MASK、SANDの現物売買は12月10日14時に停止予定。SANDは販売所のみが対象。外部への送金は12月17日14時までの予定。',
                 'Spot trading in GRT, IMX, LSK, MANA, MASK and SAND is scheduled to stop at 14:00 JST on December 10. SAND trades only through the dealer service. External transfers are scheduled to remain open until 14:00 JST on December 17.'],
         why=['売買と送金は締切が異なる。送金期限後の対象残高は、Coincheckが指定する方法で円に換金する予定。',
              'Trading and transfer deadlines differ. Coincheck plans to convert remaining balances to yen after the transfer deadline.'],
         next=['利用している取引方式の締切、送金先登録にかかる時間と、公式告知の更新を確認する。',
               'Check the trading deadline for the relevant service, address registration lead times and any updates to the notice.']),
    dict(symbol=None, symbols=sorted(MERCOIN_ENDING), category='listing', state='scheduled',
         event_at=MERCOIN_END, event_date=MERCOIN_END[:10],
         url=MERCOIN_BROKERAGE_END, published_at='2026-11-06', reviewed_at='2026-12-03',
         title=['メルカリの連携口座、GRT・MANA・SANDの取扱いを終了予定',
                'Mercari’s linked account schedules an end to GRT, MANA and SAND trading'],
         change=['Coincheck連携口座の3銘柄は12月10日12時に売買停止予定。Coincheckで直接取引する口座の予定時刻は同日14時。',
                 'Trading in the three assets through the Coincheck-linked account is scheduled to stop at noon JST on December 10. Direct Coincheck accounts have a 14:00 JST deadline on the same day.'],
         why=['停止時点で連携口座に残っている対象銘柄はCoincheckが換金し、2027年1月中旬を目安にアプリ内の円残高へ反映する予定。',
              'Coincheck plans to convert holdings remaining in linked accounts and credit in-app yen balances around mid-January 2027.'],
         next=['利用している口座の種類、取引期限、アプリ内の残高反映に関する通知を確認する。',
               'Check the account type, its applicable deadline and notifications about in-app credits.']),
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

    dict(symbol=None, symbols=list(BITPOINT_DELISTED), category='listing', state='published',
         url=BITPOINT_DELIST, published_at='2026-09-04', event_at=BITPOINT_DELIST_AT,
         event_date=BITPOINT_DELIST_AT[:10], reviewed_at='2026-12-04',
         title=['BITPOINTで6銘柄の取扱終了', 'BITPOINT ends support for six assets'],
         change=['10月7日16時に6銘柄の買付受付を終了し、10月28日13時に売却・出庫を終了した。時刻は日本時間。',
                 'Purchases ended at 16:00 JST on October 7, followed by sales and withdrawals at 13:00 JST on October 28.'],
         why=['同じ法人のVCTRADEとBITPOINTは別サービス。告知時点でOSHIを扱う他の国内業者は掲載されていない。',
              'BITPOINT and VCTRADE are separate services run by the same company. The notice listed no other domestic venue for OSHI at publication.'],
         next=['当時保有していた場合は、業者の換金結果と口座履歴を確認する。',
               'For positions held at the cutoff, check the operator’s conversion notice and the account ledger.']),
    dict(symbol='APT', category='protocol', state='published', event_date=None,
         url='https://aptosnetwork.com/currents/encrypted-mempool-mainnet',
         published_at='2026-10-12', reviewed_at='2026-12-04',
         title=['Aptos、取引内容を確定順序が決まるまで暗号化できるように',
                'Aptos adds optional transaction encryption before ordering'],
         change=['Aptosはメインネットに暗号化メンプールを導入したと発表。利用者が取引ごとに選ぶと、送信内容を端末で暗号化し、ブロックの順序確定後にバリデーターが共同で復号する。',
                 'Aptos announced encrypted mempool support on mainnet. When a user opts in, their device encrypts the payload and validators jointly decrypt it after the block order is final.'],
         why=['実行前に注文内容を読まれる時間を減らせる。送信者と手数料は送信時点から見え、実行後の記録も公開される。',
              'It reduces advance visibility into orders. The sender and fee remain visible, and the executed transaction is public.'],
         next=['ウォレットの署名画面に暗号化の選択肢があるか確認する。開発者向けTypeScript SDKでは7.0.0以降が対応。',
               'Check whether the wallet exposes the encryption option at signing. Aptos lists TypeScript SDK 7.0.0 or later for app integration.']),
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


def archived_releases(record, symbol):
    for release in record['releases']:
        retrieved = release.get('retrieved_at') or record['retrieved_at']
        yield from parse_releases(json.dumps([release]), symbol, retrieved)


def update_release_archive(news, path=RELEASE_ARCHIVE):
    archive = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    additions = {}
    for item in news['items']:
        symbol = item.get('symbol')
        if not item.get('technical_log') or symbol not in RELEASE_FEEDS:
            continue
        tag = unquote(urlsplit(item['url']).path).partition('/releases/tag/')[2]
        row = dict(tag_name=tag, html_url=item['url'], published_at=item['published_at'],
                   retrieved_at=item['retrieved_at'])
        if parse_releases(json.dumps([row]), symbol, row['retrieved_at']):
            additions.setdefault(symbol, {})[unquote(row['html_url'])] = row
    for symbol, added in additions.items():
        record = archive.get(symbol, {'retrieved_at': None, 'releases': []})
        cached = {unquote(row['html_url']): row for row in record['releases']}
        for url, row in added.items():
            if url not in cached or row['published_at'] != cached[url]['published_at']:
                cached[url] = row
        releases = sorted(cached.values(), key=lambda row: (row['published_at'], row['html_url']), reverse=True)
        archive[symbol] = dict(retrieved_at=record['retrieved_at'], releases=releases[:MAX_RELEASES_PER_ASSET])
    payload = json.dumps(archive, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n'
    if len(payload.encode()) > 256 * 1024:
        raise ValueError('Official release archive exceeds its size budget')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(path)


def collect(symbols):
    try:
        body, retrieved = get(FSA_NEWS, 21600)
        entries = parse(body, retrieved)
        state = 'observed'
    except (ValueError, TypeError, URLError, TimeoutError, ElementTree.ParseError):
        state, retrieved, entries = 'unavailable', None, []
    release_state = dict.fromkeys(symbols.intersection(HOURLY_RELEASE_ASSETS), 'hourly')
    # Keep previously collected publication facts and their original retrieval times
    # when a shared GitHub API address hits a limit or a release rolls out of the feed.
    cached = json.loads(RELEASE_ARCHIVE.read_text(encoding='utf-8'))
    live_ids = {unquote(entry['id']) for entry in entries}
    for symbol in sorted(cached.keys() & release_state.keys()):
        notes = archived_releases(cached[symbol], symbol)
        entries.extend(note for note in notes if unquote(note['id']) not in live_ids)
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
    for article in (*MARKET_BRIEFINGS, *EDITORIAL_RELEASES, *TOPIC_NEWS, *listing_news(symbols), *editorial_facts()):
        if article['symbol'] is None or article['symbol'] in symbols:
            url = article['url']
            entries = [entry for entry in entries
                       if entry['url'].replace('%2F', '/') != url.replace('%2F', '/')]
            entries.append(dict(article, id=url))
    entries.sort(key=lambda row: row['published_at'] or '', reverse=True)
    return dict(feed_state=state, retrieved_at=retrieved, release_state=release_state, topics=[QUANTUM], items=entries)


if __name__ == '__main__':
    update_release_archive(json.loads(Path('dist/market.json').read_text(encoding='utf-8'))['news'])
