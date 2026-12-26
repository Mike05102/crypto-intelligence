# ソース台帳

確認日 2026-12-02。取得・分析・公開の対象は `ci/sources.py` に登録した完全一致のHTTPSエンドポイント。入力ごとの許可条件を変更した場合は、同じ台帳と試験を更新する。

- CI-NEWS01。Crypto@SECのスタッフ文書一覧からノーアクションレターの公表日と原文リンクを確認し、本文・第三者資料を転載せず独自の日英要約を掲載する。公表時刻がない資料は日付のまま保持する。 [Crypto@SEC](https://www.sec.gov/featured-topics/crypto-task-force/cryptosec) · [米政府著作物の条件](https://www.law.cornell.edu/uscode/text/17/105)
- CI-NEWS01。NEARの公式リリースでセキュリティ更新と明示された安定版は、通常の開発ログからニュース欄に昇格させる。公開時刻と版を使用し、告知の文章や障害の技術詳細は転載しない。Ethereum開発者会議は既存の公式リポジトリで、公式ボットと議題のラベルが一致する回も確認する。 [NEARの公開リリース](https://github.com/near/nearcore/releases) · [Ethereumの公式議題](https://github.com/ethereum/pm/issues)
- CI-NEWS01。BTC ETFは報道を起点に、Farsideの全銘柄表にある単日合計と発行元資料を照合。オプションは取引所の満期日程を照合した独自解説。表や時系列、Deribitの建玉・想定元本は自動収集・再配信しない。各記事では報道日時と取引・満期の日付を分ける。 [Farsideの全銘柄表](https://farside.co.uk/bitcoin-etf-flow-all-data/) · [CME公式日程](https://www.cmegroup.com/markets/cryptocurrencies/bitcoin/bitcoin/calendar/options) · [Deribitの利用条件](https://statics.deribit.com/files/TermsofServiceDeribit.pdf)

| ソース | 根拠と帰属 | 対象・限界 |
| --- | --- | --- |
| 金融庁 暗号資産交換業者登録一覧 | [金融庁ウェブサイト利用ルール](https://www.fsa.go.jp/rules/)、PDL 1.0。金融庁の資料をもとに当サイトが記号・業者情報を抽出・整形。 | [登録一覧Excel](https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx)。登録上の取扱記載。現在の購入可否や価格の裏付けには使わない。 |
| bitcoin-data Bitcoin stale blocks | [CC0 1.0](https://github.com/bitcoin-data/stale-blocks/blob/master/LICENSE-DATA)。サイトに bitcoin-data とデータURLを表示。 | [CSV](https://raw.githubusercontent.com/bitcoin-data/stale-blocks/refs/heads/master/stale-blocks.csv)。提供元が収録したstaleブロック。ヘッダー時刻は観測者の受信時刻ではない。取引数や活動アドレス数の代用にしない。 |
| Bit Primitive Ethereum transaction fees sample | [CC BY 4.0および指定帰属](https://github.com/Bit-Primitive/open-data#licence)。Bit Primitive（2026）によるサンプルを集計・加工。 | [配布バージョン](https://github.com/Bit-Primitive/open-data/releases/tag/2026-10-22)。実行手数料、取引ハッシュと送信アドレスの件数。抽出範囲に限る。 |
| Bit Primitive Solana on-chain token prices sample | [CC BY 4.0および指定帰属](https://github.com/Bit-Primitive/open-data#licence)。Bit Primitive（2026）によるサンプルからSOL行を抽出・整形。 | [配布バージョン](https://github.com/Bit-Primitive/open-data/releases/tag/2026-10-22)。凍結済みのオンチェーンUSD参考価格。国内円価格やライブ価格とは区別する。 |
| GMOコイン | [取引所サービス約款](https://coin.z.com/corp_imgs/policy/torihikijo-yakkan.pdf?ver=20261114) 第3条12項・第26条3項。 | 取得、分析、配信を停止。 |
| bitFlyer、bitbank、Coincheck、OKJ | 商用取得・再配布の許諾を公式条件で確認できず。 | 取得、分析、配信を保留。 |
| Coin Metrics Community、CoinGecko Demo、CoinPaprika Free | [Coin Metrics](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md)、[CoinGecko](https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses)、[CoinPaprika](https://coinpaprika.com/api)。無料枠で商用配信に必要な権利が不足。 | 保留。 |
| CoinMarketCap Basic | [商用規約](https://pro.coinmarketcap.com/user-agreement-commercial/) と [プラン](https://coinmarketcap.com/api/pricing/)。無料商用枠の案内あり。 | 静的公開データの再配布可否と登録が未確認。保留。 |
| Maketo Bitcoin Historical Prices and Returns | [CC BY 4.0・商用の明示許諾と帰属](https://github.com/Maketocom/bitcoin-historical-returns#licence-and-credit)。[Maketo](https://maketo.com/bitcoin/historical-returns) のUTC日足を抽出・整形。 | BTC/USDの過去終値。出来高、国内円価格、取引所別気配は収録範囲外。 |
| The Bitcoin Time Machine | [CC BY 4.0・帰属](https://thebitcointm.com/follow)・[UTC日足API](https://thebitcointm.com/api/bitcoin/price/daily)。 | Maketo取得失敗時のチャート表示専用。補完値・未確定日を除外。シグナル、時価評価、過去検証に混在させない。 |
| BitcoinVero / Kirill Kiselev UTXO v2.0.0 | [CC BY 4.0 適用範囲](https://bitcoinvero.com/data/v2.0.0/)。価格に依存しないデータのみ。 | 署名ではなくSHA-256で固定リリースを照合し、最終の部分日を除外。対象UTXOの供給量と件数は現在の流通量とは区別。 |
| Binance公開履歴、CoinLore、DIA | [Binanceの非商用規約](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md)、[CoinLore API](https://www.coinlore.com/cryptocurrency-data-api/terms)、[DIAのデータ規約](https://www.diadata.org/data-usage/)。 | 前二者のうちBinanceは非商用、CoinLoreは許諾未確認。DIAは第三者公開に別途許諾。採用保留。 |
| CryptoKeyhole | [商用再利用可能な無料CC BY 4.0系列](https://cryptokeyhole.com/methodology/#license-and-reuse)。Source: CryptoKeyholeと各チャートのリンクを表示。 | ETH/SOLの独自USD指数、ETHアーカイブノードによる活動アドレス・取引数と時価総額。時間足は確定UTC日足のみ、縮約された応答を拒否。取引所の原データは配信しない。 |
| growthepie | [一般データ規約](https://www.growthepie.com/data-terms)は原則CC BY 4.0だが[個別案内](https://www.growthepie.com/answers/most-used-ethereum-l2)にCC BY-NC 4.0の表示があり、商用運用前の連絡条項も確認。 | 採用保留。 |
| CryptoKeyhole ETH circulating supply | [無料CC BY 4.0系列と帰属](https://cryptokeyhole.com/methodology/#license-and-reuse)。 | [供給の定義とチャート](https://cryptokeyhole.com/charts/eth/?metric=eth.CirculatingSupply)。完了した日次観測のみ。 |
| CryptoKeyhole ETH spot volume | [提供条件の個別表示](https://cryptokeyhole.com/charts/eth/?metric=eth.MktSpotVolumeUSD)。 | Proの標本と最新値を無料CC BYデータとして扱えないため採用保留。 |
| ECB対ユーロ参考為替 | [ECB統計再利用条件](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)。 | 90日XMLのUSD/EURとJPY/EURの原レートを変えずに参照し、当サイトの算式で参考円換算。休業日の補間なし。 |
| 金融庁ニュースRSS | [金融庁RSS](https://www.fsa.go.jp/kouhou/rss.html)・[PDL 1.0](https://www.fsa.go.jp/rules/)。 | 記事の日時・リンクと独自日英説明。本文は取込・配信しない。 |
| XRPL公式改正一覧とXLS-66 | [公式改正一覧](https://xrpl.org/resources/known-amendments#lendingprotocol)・[仕様](https://xls.xrpl.org/xls/XLS-0066-lending-protocol.html)。 | 個別の公開事実を独自文で説明。著者の原文・票数の転載なし。 |
| XRP Ledger Operationsの個別発表 | [原投稿](https://x.com/XRPLOperations/status/2127809412936925343)。 | 公開時刻・発表の事実のみ公式埋め込みで照合し独自要約。SNS本文・画像は保存・配信しない。 |
| 業者公式リンク照合 | [JVCEA会員の公式リンク一覧](https://jvcea.or.jp/member/)・[Coinbase Japanの公式停止通知](https://www.coinbase.com/en-ca/blog/halting-operations-in-japan)。 | 業者サイトへのリンクと停止告知の事実を人手で照合。会員サイトの本文・価格データは取得系統に追加しない。 |
| CryptoKeyholeの無料USD価格指数 | [無料APIと商用再利用条件](https://cryptokeyhole.com/data-access/)・[独自系列の利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse)。 | FSA候補のASCII記号116件を監査して57件の指数を確認。移行・別資産等の照合を要する7記号を保留し50件を採用。値・単位・算出元・UTC時刻・非縮約・確定値を毎回検証。以前からのBTC系列はMaketo。 |
| 公式OSSリポジトリのリリース | [GitHub API利用条件](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms)。 | 公式リポジトリ18件の公開日、バージョン識別子と公式リンクのみ。本文・資産・作者情報は配信せず、発行日をネットワーク上での有効化日と見なさない。 |
| CryptoKeyhole独自の時価総額系列 | [無料データと帰属条件](https://cryptokeyhole.com/methodology/#license-and-reuse)。 | 既に照合した銘柄群で公開している固有系列を検証。38系列の取得対象のうち36系列で確定日足があり観測時刻と公式チャートを表示。価格×供給の独自推定による埋め合わせなし。 |

#### 次の優先入力の確認

- CoinMarketCapのKeyless Public APIは試作・評価向け。無料Basicの商用条件は認証付き一製品への組み込みと独立データ再配信を区別する。公開JSONへ接続せず、採用は保留。条件は公式の [Keyless APIガイド](https://coinmarketcap.com/api/resources/coinmarketcap-keyless-public-api-guide-developers-guide/) と [料金・ライセンス](https://coinmarketcap.com/api/pricing/) を参照。
- Bit PrimitiveのCC BY 4.0 Solana DEXスワップ標本は14,015行、2026-10-22 07:05:09〜07:06:13 UTC。CI-S01の連続21日比較に使えないため、出来高や検出の補完には使用しない。 [公式リリース](https://github.com/Bit-Primitive/open-data/releases/tag/2026-10-22)

- FET・NIGHT・TRUMPは金融庁の登録名、プロジェクト資料とCryptoKeyholeの個別指数名を照合。FETは統合後、NIGHTとTRUMPは初日の翌UTC日から確定系列を評価する。 [FET](https://cryptokeyhole.com/fetch-ai-price-history/) · [NIGHT](https://cryptokeyhole.com/midnight-price-history/) · [TRUMP](https://cryptokeyhole.com/official-trump-price-history/)
- FETの活動アドレス、移転イベント、供給はCryptoKeyholeのEthereumアーカイブノードによる契約内観測。移転イベント数はチェーン取引件数に転用しない。供給には財務・権利確定用の残高を含む。時価評価も対象残高の範囲を明示する。 [データ利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse)

- BTCの過去の日次時価評価は、確定USD終値と同じUTC日足終了時点の累積実発行量を用いた推計。使用不能コインを含む発行量を基準にし、日付の繰り越しや欠測補完は行わない。 [発行量](https://cryptokeyhole.com/charts/btc/?metric=ckh.CumulativeIssued) · [利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse) · [終値](https://github.com/Maketocom/bitcoin-historical-returns#licence-and-credit)

- ARBの初回権利確定は、Arbitrum Foundationの2024年3月12日の固定資料にあるチーム・投資家の数値と3月7日の推定流通量を引用。資料が示す開始日をUTC日付の境界で扱い、実際の配布時刻・売却・実流通量の増加とは区別する。現在の推定流通量には財団の供給方式に基づくCryptoKeyholeの確定日足を用いる。 [固定資料](https://github.com/ArbitrumFoundation/docs/blob/4f551317361e0880aab2cac1724da5834444f81c/docs/token-circulating-supply.md) · [現在の供給系列](https://cryptokeyhole.com/charts/arb/?metric=arb.CirculatingSupply)
- bitFlyerの販売所と現物板取引は、2026年9月29日更新の公式取引条件表と金融庁の登録資料を照合。注文数量・相場・CFDは掲載範囲外。 [bitFlyerの取引条件](https://bitflyer.com/ja-jp/faq/trade_bitcoin) · [金融庁の登録資料](https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx)

#### 2026-12-03 市場入力の照合

| 要件 | 商用利用と保存・加工 | 観測範囲と判定 |
| --- | --- | --- |
| CI-S01 | TON公式仕様が案内するAWS Open Data上の `dex_trades`。レジストリの公開ライセンスとAWSの商用利用条件を確認し、約定を日次に加工。 | STON.fi v2のGRAM/USDT 1プール。60日分から初回40判定日。出来高はUSDT。終値は最後の取引分の加重平均。 |
| CI-S02 | 同じ配布元の `balances_history`。ネイティブ通貨の履歴だけを日別集計し、継続した確認日は不変メンバーで比較。 | 基準日に更新された高額20アドレス。初回9日、7日差の測定2件。取引所保管・運用目的や売買は推定しない。 |
| CI-S04 | growthepieの一般条件と、取引件数の個別CC BY-NC表記および商用の事前連絡条項を確認。公開利用を保留。 | 同種5銘柄を比較対象として確保した同一時点の許諾済み利用指標が不足。条件の代用なし。 |
| CI-S07 | GMO現物約款は取引所APIの商業利用・再配信を原則禁止。bitbank、Coincheck、BitTradeの公開API説明では商用公開・保存に必要な許諾を確定できなかった。 | 同期した国内板データは公開系統に未接続。板・手数料試験は既存の判定ロジックを維持。 |

- [TON公式解析資料](https://docs.ton.org/ecosystem/analytics) · [対象パーティションの仕様](https://github.com/ton-studio/ton-etl/tree/main/datalake) · [AWSデータ登録とライセンス](https://registry.opendata.aws/aws-public-blockchain/) · [AWSの商用利用条件](https://aws.amazon.com/opendata/faqs/) · [USDT発行元のコントラクト](https://tether.to/en/supported-protocols/)
- [growthepie一般条件](https://www.growthepie.com/data-terms) · [取引件数の個別条件](https://www.growthepie.com/answers/ethereum-l2-transaction-count) · [GMO現物約款](https://coin.z.com/corp_imgs/policy/torihikijo-yakkan.pdf?ver=20261114#page=8)
- CoinSpectrumのCC BY 4.0を確認し、明示照合済みの銘柄で3市場以上による独自中央値だけを参考USD価格に採用。原市場気配、外部スナップショット、上流の時価総額や出来高は取得対象外。 [CoinSpectrum API利用条件](https://coin-spectrum.com/api/#attribution)
- CI-S04の送金型PoW候補では、CryptoKeyholeのBCH、LTC、DOGEに同じ提供元の確定時価評価と取引件数がある。DASH、ZEC、XMRで確認できたのは時価評価まで。BTCの時価評価は別途同日発行量ベースで算出するため方式の比較が必要。5件の独立比較対象を満たす合成系列は公開しない。 [CryptoKeyhole利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse)
- BCH、DOGE、LTCのCI-S03にはCryptoKeyholeの各ネイティブノード由来の確定UTC日足を使用。同じチェーンの活動アドレスと取引件数を照合し、変化率は同じチェーンの30日中央値を基準にする。 [BCH](https://cryptokeyhole.com/charts/bch/?metric=bch.TransactionCount) · [DOGE](https://cryptokeyhole.com/charts/doge/?metric=doge.TransactionCount) · [LTC](https://cryptokeyhole.com/charts/ltc/?metric=ltc.TransactionCount)
- VCTRADEの現物28銘柄、BITPOINTの既存口座向け20銘柄、楽天ウォレットの現物14銘柄、メルコインの直接取扱3銘柄とCoincheck連携の13銘柄を照合。Coincheckとメルコインの連携口座では売買終了予定の対象と時刻が異なる。予定時刻経過後は確認が取れるまで現在の取扱表示を抑止する。 [VCTRADE](https://www.sbivc.co.jp/services/service-overview) · [BITPOINT](https://www.bitpoint.co.jp/news/info/info-2026111901/index.html) · [楽天ウォレット](https://www.rakuten-wallet.co.jp/service/overview.html) · [メルコイン](https://help.jp.mercari.com/guide/articles/2036/) · [Coincheckの告知](https://corporate.coincheck.com/news/E_wqVjoR) · [連携口座の告知](https://jp-news.mercari.com/info/55777)

### 2026-12-03 追加照合

- CI-S04。CoinSpectrumが独自にP2P取得したネイティブPoWチェーンの活動アドレスだけを使用。UTC終了時点が一致する許諾済み時価評価を照合。11月30日はBTC、BCH、LTC、DASHで両指標が揃った。BTCは発行量ベースの推計。DOGEの同日の活動アドレス、DGB・VTCの許諾済み同日時価評価は未取得。使用頻度やアドレス数は決済額、利用者数、買い需要を示さない。 [指標と取得仕様](https://coin-spectrum.com/active-addresses/) · [利用条件](https://coin-spectrum.com/api/#attribution)
- CI-S07。Zaif利用規約ではAPIの商用利用・第三者への転載に事前承諾が必要。既知の板データは公開収集系に未接続。影響を受けない取扱方式は最良執行方針の公表事実から照合。 [Zaif利用規約](https://zaif.jp/terms) · [Zaif最良執行方針](https://zaif.jp/terms_best_execution_policy?lang=ja)
- CI-S01、CI-S02。TON ETL仕様のSTON.fi pTON v2とbitFlyerのネイティブGRAM表記を照合。公式文書の本番ブリッジ、保管用コレクター、ガバナンス、オラクル計15アドレスを固定群と比較。0一致で、取引所や別ブリッジの識別は未完了。 [BitFlyer](https://bitflyer.com/ja-jp/gram-chart) · [TON ETL仕様](https://github.com/ton-studio/ton-etl/tree/main/datalake) · [TONブリッジの一次資料](https://github.com/ton-community/ton-docs/blob/b1d502131156de789f5dfe7dca406dbabf29b5d2/docs/v3/documentation/infra/bridges/toncoin-addresses.mdx)
- CI-03、CI-16。BitTradeの12月1日版にあるSHXを業者確認枠に追加。表の `HRBA` は同じ説明書が示すHederaで、登録記号 `HBAR` と照合。Zaifの `CMS:XEM` と `CMS:ETH` はXEMやETHに統合しない。 [BitTrade取引説明書](https://static.bittrade.co.jp/pdf/Transaction_Instructions.pdf) · [S.BLOX取扱説明書](https://static.sblox.jp/contents/overview-of-supported-cryptocurrencies.pdf) · [ガイア](https://www.gaia-btm.com/) · [デジタルアセットマーケッツ](https://www.digiasset.co.jp/) · [BTCBOXサポート](https://support.btcbox.co.jp/)
- CI-03、CI-16。bitbankの43ペアについて販売所欄と円建て現物板を照合。価格・注文数量の転載は対象外。OSL Japanの取引金額等の公式資料には販売所5銘柄とDAIの大口取引が掲載され、Custodiemの公式FAQは現物取引の休止を案内している。 [bitbank](https://bitbank.cc/guide/pair) · [OSL Japan](https://www.osl.com/jp/public/cdn/pdf/torihikikingaku.pdf?ts=1772650732377#page=2) · [Custodiem](https://support.custodiem.com/hc/ja/articles/19334744763021)
- CI-04、CI-06、CI-16。CoinSpectrumのUSD中央値があり日足がない候補は、価格のUTC日より前に公表された直近のECB為替から参考円価格を計算。価格の観測時刻と為替公表日・取得時刻を保持。7日を超える為替では空欄とし、参考価格から価格履歴や出来高を推計しない。 [CoinSpectrum](https://coin-spectrum.com/api/#attribution) · [ECB](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.eu.html)
- CI-03、CI-16。OKJの最良執行方針で55銘柄を照合し、板のないPLTと大口対象3銘柄を区別。Coin Estateの現物説明書で20銘柄とOASの廃止、CoinTradeの契約書面で26銘柄を確認。BACKSEATは公式説明書にある4銘柄の取引方式のみ確認し、金融庁資料のXRPは方式未確認。Laser Digitalの6銘柄は法人対象。 [OKJ](https://assets.okj.com/support/doc/clause/1791508740165.pdf) · [Coin Estate](https://www.coinestate.co.jp/policy/explanatory_document/) · [CoinTrade](https://coin-trade.cc/about/rule/) · [BACKSEAT](https://www.backseat-exchange.com/policy/a2-crypt-trading-instructions) · [Laser Digital](https://www.laserdigital.com/japan/information/trading-guide)
- CI-03、CI-16。金融庁の10月31日版PDF・Excelで27業者を再照合。Gate Japanは旧取引所の終了告知、Coinbaseは日本事業の停止発表を併記。Crypto GarageのSETTLENET Proの休止はL-BTCに限定して掲載。 [金融庁](https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.pdf) · [Gate Japan](https://www.gate.com/ja-jp/about-us/news/news-20) · [Coinbase](https://www.coinbase.com/en-ca/blog/halting-operations-in-japan) · [Crypto Garage](https://cryptogarage.co.jp/news/20260909/)
- CI-S07。OKJ利用規約のAPI条項第4項は、API関連データの商用利用・第三者への転載に事前承諾を要求。公開APIの稼働や公式の取引方式・手数料の公表は、市場価格や板の再配信許諾を意味しない。 [OKJ利用規約](https://assets.okj.com/support/doc/clause/1783956430526.pdf)
- CI-03、CI-16、CI-17。HashKey JapanのBTC・ETH大口現物を確認。Binance Japanの66銘柄を公式取扱一覧と照合。TRB・GIGGLE・MEMEの販売所・板の開始資料、ATOM等5銘柄の板取引の休止発表を確認し、残る58銘柄は取扱一覧の照合に限定。COINHUBはBTC対応の表記がある一方、稼働場所は未確認。マネーパートナーズの2024年3月期開示は業務未開始と記載し、現在の購入可否は未確認。 [HashKey Japan](https://www.tokyohash.jp/) · [Binance Japan](https://www.binance.com/ja/legal/tokens-and-products) · [休止告知](https://www.binance.com/ja/support/announcement/detail/95b56ef80213461aaf0a06098a8a1cb6) · [COINHUB](https://coinhub.co.jp/en/) · [マネーパートナーズ](https://moneypartners.co.jp/docs/aboutus/disclosure_2024.pdf#page=5)
- CI-S03。CryptoKeyholeの無認証・商用利用可能なBitcoin Core由来の日次活動アドレスと非コインベース取引件数を使用。各日に同じネットワークで測定された確定値を組にする。 [使用条件](https://cryptokeyhole.com/methodology/#license-and-reuse) · [活動アドレス](https://cryptokeyhole.com/charts/btc/?metric=addresses.ActiveCount) · [取引件数](https://cryptokeyhole.com/charts/btc/?metric=transactions.Count)
- CI-04、CI-06。BTC・ETH・BCH・DOGE・LTCの公開日次手数料は、CryptoKeyholeの独自フルノードによる各ネイティブ通貨建て総額。活動指標と同じUTC日の確定値を照合し、観測終了・取得日時と出典を表示する。 [使用条件](https://cryptokeyhole.com/methodology/#license-and-reuse) · [ネットワーク別定義](https://cryptokeyhole.com/crypto-network-comparison/)

- CI-DATA01、CI-04。CoinSpectrumの複数市場の独自USD中央値とECB参考為替を日足保有銘柄にも展開。銘柄識別子・市場数・観測日時を検証。同一ティッカーが複数ある場合、単一市場の値、生の取引所データは採用しない。保存するのは6時間枠に1回、実観測があった場合のみ。 [CoinSpectrum API利用条件](https://coin-spectrum.com/api/#attribution) · [ECB再利用条件](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)
- CI-S01。TONの公開データで、STON.fi v2のpTON/USDTとDeDust v2のネイティブGRAM/USDTの直接約定を日次集計。USDT約定量、最終分のVWAP、プールと約定の件数を公開。個別トレーダーやプール内の保有者は公開しない。 [TONデータ仕様](https://docs.ton.org/ecosystem/analytics) · [AWS Open Dataの利用条件](https://registry.opendata.aws/aws-public-blockchain/)
- CI-S04。Coin Metricsの公開アーカイブはCC BY-NC 4.0のため除外。CryptoKeyholeのDGB・VTCの該当時価評価APIは確認できず、CoinSpectrum起源のアドレス数と同日のDGB・VTC評価が欠損。CI-S01もCryptoKeyholeの無料対象外の出来高標本を採用しない。 [Coin Metricsのデータライセンス](https://github.com/coinmetrics/data#license) · [CryptoKeyholeの提供条件](https://cryptokeyhole.com/data-access/)

- CI-DATA02。CoinSpectrumの `assets.json` はスラッグを確認した行の提供元集計中央値だけを使用。同一ティッカーの `live.json` 行は使用しない。直近出来高は `live.json` で銘柄識別が一意、3市場以上の中央値、正の現物出来高を確認した場合のみ採用。6時間枠で保持するデータは実際の取得・観測時刻付き。取引所別の気配、上流集計値の代替、時価評価・供給は対象外。 [API再利用条件](https://coin-spectrum.com/api/#attribution) · [市場データの算出元](https://coin-spectrum.com/about/market-data)
- CI-HOME10、CI-AN05。Alternative.meは公開APIデータの商用利用を明示している。銘柄を照合し、配信元のUSD価格と同じ観測の公表24時間騰落率を取得する。価格との積が時価総額と整合する公表流通量は、時点付き参考入力に使う。公式放出の判定は別途日時と数量を照合する。参考円にはECB公表為替を使用する。 [利用条件](https://alternative.me/crypto/api/) · [ティッカーAPI](https://api.alternative.me/v2/ticker/?limit=0)
- CI-AN08。CryptoKeyholeの無料系列から、Bitfinexの2022年開示アドレスに限ったBTC残高の確定日足を採用。版の違うアドレス群、他取引所の残高、未確定値、欠測を除く。価格成績はMaketoの日足。両者はCC BY 4.0。 [BTC残高の出典と方法](https://cryptokeyhole.com/charts/btc/?metric=ckh.ProofOfReservesBTC) · [CryptoKeyholeの利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse) · [Maketoの日足](https://maketo.com/bitcoin/historical-returns)
- CI-AN06。Binance Japanが現在の取扱一覧に記す4銘柄について、現物の開設日と公表日の事実を公式告知に照合。価格は既存の許諾済み日次指数がある日だけ検証に使用する。 [取扱一覧](https://www.binance.com/ja/legal/tokens-and-products) · [TRB・GIGGLE・MEME](https://www.binance.com/ja/support/announcement/detail/11736f7eb40e480c9d35b93572f8ba4f) · [TAO](https://www.binance.com/ja/support/announcement/detail/50f5a35ea8d9471da16081b8d7805fa4)
- CI-DATA02。CoinLoreの商用再利用に必要な許諾、CoinMarketCapの認証なしの公開APIによる本番再配信の許諾は確認できなかった。Binance VisionはCC BY-NC-SA 4.0。各系列は採用しない。 [CoinLore利用条件](https://dev.coinlore.com/terms-of-use) · [CoinMarketCap公式API](https://coinmarketcap.com/api/documentation/pro-api-reference/keyless-public-api/) · [Binance Vision規約](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md)

- CI-S03、CI-S04。CryptoKeyholeのEthereumアーカイブノードに基づく確定済みERC-20活動アドレスと移転イベントを採用。APE、AXS、GALA、IMX、MANA、SANDの評価は同じEthereum台帳上の保有トークン評価額と移転アドレスを照合する。アドレス数をユーザー数、他チェーンの活動、売買意図の推定に流用しない。 [商用再利用条件](https://cryptokeyhole.com/methodology/#license-and-reuse) · [API](https://cryptokeyhole.com/data-access/)
- CI-S03。POLのEthereumトークン契約の送受信アドレスと移転イベントを追加。移行後の確定UTC日足をPOLに使用する。旧MATIC契約やPolygon全体の件数は集計しない。 [活動アドレス](https://cryptokeyhole.com/charts/pol/?metric=pol.ActiveAddresses) · [移転イベント](https://cryptokeyhole.com/charts/pol/?metric=pol.TransferCount)
- CI-S01、CI-S02。TONの公式資料はTONをチェーン、GRAMを旧Toncoin／TONと同じネイティブ通貨と説明。現物DEXの出来高とアドレス残高はGRAM。価格検証で使用するCryptoKeyhole提供元の指数名はToncoin／TONのまま記録する。 [TON公式表記](https://ton.org/media/) · [Toncoin価格指数](https://cryptokeyhole.com/toncoin-price-history/)
- CI-DATA03、CI-S01。CoinSpectrumの自社出来高観測開始日から30日経過後、正規識別子・3市場以上・完全な30日中央値を満たした現物集計だけを参考比較に使用。別の提供元で補われた初期の系列を除外。 [CoinSpectrum API仕様](https://coin-spectrum.com/api/)
- CI-S07。bitFlyerのAPI利用条件は商用利用に書面承認を求める。bitbankのヒストリカル板はVIP向けで第三者配布を認めていない。Kamakura Quant Labの国内板は購入が必要。公式取引案内から板方式の候補を抽出し、価格・数量は取得しない。 [bitFlyer API](https://bitflyer.com/en-jp/api) · [bitbank ヒストリカル板](https://github.com/bitbankinc/bitbank-historical-orderbooks-docs/blob/main/README_JP.md) · [Market Archive](https://kamakuraquantlab.jp/tsurugaoka/)
- CI-S05、CI-03、CI-17。APTの初期計画式、ARBの2026年8月17日時点の残りの権利確定数量、BITPOINTの6銘柄取扱廃止、CoincheckのPolygon PoS経路を一次資料で照合。供給計画は実出庫日時と区別する。 [Aptos Foundation](https://aptosnetwork.com/currents/aptos-tokenomics-overview) · [Arbitrum Foundation](https://blog.arbitrum.foundation/arbitrum-foundation-reports-first-half-2026-progress-update/) · [BITPOINT](https://www.bitpoint.co.jp/news/info/info-2026090401/) · [Coincheck](https://faq.coincheck.com/answer/68756c1cda9d91b9b6ed6ae0/)
- CI-S02、CI-06。CryptoKeyholeの無料CSVは評価額1億米ドル以上の公開台帳上の移転をCC BY 4.0で提供。対象台帳と銘柄を照合した取引数だけを公開し、同一取引の同種別を重複計上しない。公開元の取引所ラベルを使用。 [CryptoKeyholeの無料範囲・利用許諾](https://cryptokeyhole.com/large-crypto-transfers/#what-each-plan-sees)
- CI-NEWS01、CI-OPS02。金融庁RSSは公共データ利用規約、SEC公式RSSは米国政府が公表するリリースの見出し・日時・リンクのみを4分以内で取得。本文と添付資料は保存しない。Ethereum Foundationの公式ブログは既定の非コード素材にCC BY 4.0を明記する一方、サイトの自動アクセスは禁止しているため、そのブログを定期取得対象から除外。編集記事では公式の公開事実を独自の文章で説明する。 [金融庁](https://www.fsa.go.jp/rules/) · [SEC公式RSS](https://www.sec.gov/about/rss-feeds) · [Ethereum Foundation利用条件](https://ethereum.org/terms-of-use/)
- CI-DATA03、CI-S07。CoinLoreの一般利用条件で無断商用再配布が制限され、Koiosの利用条件にも同様の制約がある。これらの配信データは取得元に採用していない。 [CoinLore](https://dev.coinlore.com/fr/terms-of-use) · [Koios](https://koios.rest/terms.html)
- CI-S07。マネッポの国内価格差表は手数料と板数量を収録せず、CSVは日次平均の引用向け。公開の4業者BTC価格差例もティッカー比較で、同期板の商用保存・再配布を確認できない。現行の候補一覧は、同期板・注文可能数量・手数料の利用許諾が揃った場合の照合先として保持する。 [マネッポ価格差の説明](https://coin.maneppo.com/data/arbitrage/) · [CSVの利用案内](https://coin.maneppo.com/data/spread/) · [4業者のティッカー計測例](https://zenn.dev/tetoka_po/articles/av-corp-jp-crypto-spread-radar)
- CI-DATA02、CI-DATA03。Open Crypto PricingのCC BY 4.0は研究用ファクター等に適用され、元の銘柄別相場は各提供元の規約が適用される。FairOnChainの公開価格は許諾付きだが、今回の未カバー銘柄の日足を拡充するペアがない。両者の価格データは今回の収集系統に含めていない。 [Open Crypto Pricingの利用条件](https://opencryptopricing.com/download.html) · [FairOnChain Ethereum価格の範囲](https://fair.deepmining.ch/ethereum)
- CI-06、CI-S03。growthepieの自社集計によるArbitrum One、OP Mainnet、Mantle、Polygon PoSのUTC日次取引件数と一意の送信アドレス数を使用。受信専用アドレス、合算ネットワーク、外部相場・外部換算手数料は使用しない。 [CC BY 4.0の明示範囲](https://www.growthepie.com/data-terms) · [送信アドレスの集計方法](https://www.growthepie.com/fundamentals/daily-active-addresses) · [90日の日次データ仕様](https://docs.growthepie.com/api-reference/api/fundamentals-json)
- CI-NEWS01、CI-OPS02。Fedの公式RSSから関連発表の表題・URL・日時を取得。米連邦準備制度理事会自身の公表情報はパブリックドメイン。企業・財団についてはCircleとEthereum Foundationの原典にリンクし、公表事実の独自日英解説を作成した。 [Fedの利用条件](https://www.federalreserve.gov/disclaimer.htm) · [FedのRSS一覧](https://www.federalreserve.gov/feeds/feeds.htm)
- CI-DATA02。CoinSpectrum無料APIで外部集計由来の代替価格を除外し、承認済みの複数市場集計を継続。`CYBER` の `cyber` と `cyberconnect` は、公式の名称移行とトークンの発行先を確認して許可した。`spark.json` はティッカーごとの観測に市場数と各時点の出典が含まれないため、保存済みの検証済み観測を使用する。 [Cyberの名称変更](https://cyber.co/article/cyber-announcing-our-mainnet-and-new-identity) · [CoinSpectrum API](https://coin-spectrum.com/api/)
- CI-04、CI-06。CryptoKeyholeの自社ノード由来の無料供給系列を全対象と一括照合。Ethereumの総供給量、BCH・DOGE・LTCの累計発行量、Ethereum上の焼却先を除くトークン供給量を別々の定義で公開。ARBは財団の定義による既存系列。外部提供元を参照する未確認の供給系列は追加しない。 [CryptoKeyhole利用条件](https://cryptokeyhole.com/data-access/#reusing-the-data)

## ニュース配信元の追加（2026-12-14）

| 出典 | 利用範囲 |
| --- | --- |
| [Bitcoin Optech](https://bitcoinops.org/en/about/) | MITライセンスの技術ニュースレター。版・リンクと当サイトが作成した日英要約を掲載。記事の日付は保持し、時刻が示されない号は直近24時間の件数に含めない。 |
| [Ethereum開発者会議](https://github.com/ethereum/pm/blob/master/LICENSE) | CC BY-SA 3.0。運営側が投稿した対象会議について初回公表時刻とリンクを取得し、議題の要点と利用者への影響を独自に記述。会議結果の確認は別途必要。 |
| [米通貨監督庁（OCC）](https://www.law.cornell.edu/uscode/text/17/105) | 米国政府の公開RSSから暗号資産に関係する公式発表のリンク・件名・発表時刻を取得。第三者資料は配信対象外。 |

取得成功は記事の鮮度と別に記録する。公開JSONの `publication` は、時刻付きの新着件数と最新の発表時刻を示す。同じURLの再取得や記事の更新時刻で初回公表時刻を繰り上げない。再利用を許諾していない配信元は対象外とする。

2026-12-20確認。ECB公式RSSのプレスリリースから、金利決定と暗号資産関連の発表を収録する。ECBを明記し、出典URL、RSSの発表日時、独自の要約を掲載する。署名入り論文・講演、記事本文、画像は収録しない。金利発表と価格推移の照合は、価格変動の原因を測定するものではない。 [ECBの著作権条件](https://www.ecb.europa.eu/services/disclaimer/html/index.en.html#c)

日本銀行の公式RSSから、円建て価格の背景となる金融政策決定の公開時刻と公式リンクを収録する。商用目的の転載には制限があるため、本文・原見出し・PDF・画像を転載せず、公表事実を独自の日英表現で説明する。日銀の資料には直接リンクする。 [日本銀行の著作権条件](https://www.boj.or.jp/about/copyright.htm) · [金融政策決定事項](https://www.boj.or.jp/mopo/mpmdeci/mpr_2026/)

米SECの民事手続きRSSと米連邦官報の公開APIから、暗号資産に関連する公式発表を収録する。公表日、リンク、文書種別を保存し、記事本文や裁判資料は転載しない。官報はカレンダー日付で表示し、時刻がないため24時間・72時間の速報集計には含めない。 [米SEC RSS](https://www.sec.gov/about/rss-feeds) · [米連邦官報API](https://www.federalregister.gov/developers/documentation/api/v1)

大口移転の前週比較は既存のCryptoKeyhole無料公開範囲の1億USD以上に限定する。同一日・資産・分類のトランザクションを重複集計せず、未収録期間から取引ゼロや売買意図を推定しない。

翌日の価格比較は、直近の確定移転日までの90日間を、全体と重ならない前後45日ずつで集計する。入出金が観測された銘柄の各UTC日を1標本として、日末から次の日末までの終値を照合する。両方向が記録された日は独立の分類に入れる。価格欠測の観測日数、同じUTC日のBTCとの差、往復費用0.50%のシナリオを示す。公開データの事後集計であり、取引の意図や当時の取得可能時刻は推定しない。 [CryptoKeyholeの利用範囲](https://cryptokeyhole.com/large-crypto-transfers/#what-each-plan-sees)

金融庁の英語RSSと証券取引等監視委員会の勧告RSSを追加監視する。暗号資産に直接関係する公表事実を日英の独自表現で記録し、英訳公開や一覧の更新は新規発表に数えない。速報集計では時刻確認済み件数、日付のみの件数、取得できなかった編集対象を区別する。 [金融庁英語RSS](https://www.fsa.go.jp/en/rss.html) · [証券取引等監視委員会RSS](https://www.fsa.go.jp/sesc/news/rss.html) · [利用条件](https://www.fsa.go.jp/rules/)

Bitminer.ioのCC BY 4.0の執行記録から、米司法省の公表日と一次資料へのリンクを取得する。日英ニュースでは公表日と出典を表示し、Bitminer.ioをリンク付きで明示する。カレンダー日付は時刻付き速報や60分指標に含めない。Bitcoin Optechの特別号は既存のMITライセンスのフィードから収録し、技術報告の公表日を表示する。 [Bitminer.ioの利用条件](https://bitminer.io/standards/) · [Bitcoin Optech](https://bitcoinops.org/en/about/)

Strategyの臨時報告書は、定刻実行で403を記録した旧EDGARフィードに代えて、SECが公開する提出履歴APIを取得する。EDGARの受理時刻、提出番号、対象項目、公式リンクを使う。12月14日の購入に関する独自要約は提出書類で確認。 [SECの提出履歴API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

### CoinLore v2 (independent reviewed-asset reference panel)

Official documentation: https://www.coinlore.com/cryptocurrency-data-api reviewed 2026-12-27. Personal and commercial use is free with visible attribution; no account or API key. A single batched ID request (under the 100-ID limit) runs with existing market builds and the regular official-news refresh. The site shows provider synchronization and retrieval times and links visibly to https://www.coinlore.com/. Only audited stable native IDs/names/slugs and separately verified canonical contract tokens are accepted (`data/coinlore-native-identities.json` plus `data/coinlore-additional-identities.json`; provider metadata and official protocol evidence must agree). Original 23 IDs are retained in order, followed by the first ten reviewed IDs, then six additional reviewed IDs (BOBA, COT, CYBER, FNCT, OAS, XCP). The first 33 request IDs remain unchanged. Exclude ambiguous symbols, unconfirmed contract identities, legacy aliases, separate bridge copies and wrappers. No duplicate asset request. This panel does not change or substitute for existing price, market-cap, signal, or historical research sources. Data is indicative global USD, not executable Japanese exchange prices.

### CoinLore v2 separate Bitcoin daily reference

Official [API docs](https://www.coinlore.com/cryptocurrency-data-api) specify once-daily completed UTC candles and free commercial use with visible attribution. Exact endpoint: `https://api.coinlore.net/api/v2/coin/ohlcv/?coin=90&limit=90`. The saved payload identifies BTC ID 90, 1d interval and 90 rows; retain original UTF-8 bytes/hash/retrieval clock and validate OHLC ranges, unique UTC date labels and closure. Use only 61 consecutive closes for a standalone BTC 7/30/60-day comparison; never add to primary histories, cross-asset results, market caps, price signals or trading decisions. A separate cache refresh may attempt once in the first UTC six-hour scheduled refresh (first run attempt only); persist the day marker including failures; retain old actual source receipt if unavailable. No collection from ordinary builds or hourly news. Data provided by [CoinLore](https://www.coinlore.com/).
