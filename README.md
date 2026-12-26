# Crypto Intelligence

日本で取り扱われる暗号資産の価格・分析・公式ニュースを日英で公開しています。[日本語](https://crypto-intelligence.pages.dev/) · [English](https://crypto-intelligence.pages.dev/en/) · [調査・投稿用データ](https://crypto-intelligence.pages.dev/market-brief.json)

Free bilingual research on crypto assets available in Japan, with dated market observations and a reproducible study of sharp gains and losses. [Research data](https://crypto-intelligence.pages.dev/spike-research.json)

| Research / 調査 | 日本語 | English | Reuse and provenance |
| --- | --- | --- | --- |
| Crypto volume and price signals / 出来高と値動き | [7日間の検証](https://crypto-intelligence.pages.dev/price-move-research/#volume-surge) | [Seven-day backtest](https://crypto-intelligence.pages.dev/en/price-move-research/#volume-surge) | [Results JSON](https://crypto-intelligence.pages.dev/spike-research.json) · [Method](ci/spike_research.py) |
| Large exchange transfers / 取引所への大口入出金 | [大口移転の比較](https://crypto-intelligence.pages.dev/price-move-research/#large-exchange-transfers) | [Large transfer counts](https://crypto-intelligence.pages.dev/en/price-move-research/#large-exchange-transfers) | [Market brief JSON](https://crypto-intelligence.pages.dev/market-brief.json) · [Method](ci/large_transfers.py) |
| Reading a volume spike / 出来高急増の読み方 | [価格・市場・時間で照合](https://crypto-intelligence.pages.dev/guides/crypto-volume-spike/) | [Read a volume spike](https://crypto-intelligence.pages.dev/en/guides/crypto-volume-spike/) | [Historical evidence](https://crypto-intelligence.pages.dev/price-move-research/#volume-surge) |
| Order-book liquidity / 板・スプレッド | [架空の板で平均約定価格を計算](https://crypto-intelligence.pages.dev/guides/crypto-order-book-liquidity/) | [Spread, depth and execution](https://crypto-intelligence.pages.dev/en/guides/crypto-order-book-liquidity/) | [Operator data definitions](https://api.coin.z.com/docs/en/) |
| Checking a JPY quote / 国内の円価格を照合 | [参考値と取引可能な気配の違い](https://crypto-intelligence.pages.dev/guides/japan-crypto-spot-check/) | [Verify a JPY spot quote](https://crypto-intelligence.pages.dev/en/guides/japan-crypto-spot-check/) | [Japan FSA](https://www.fsa.go.jp/policy/virtual_currency/) |
| Japan spot listings / 国内の現物取扱 | [現物板取引と販売所の比較](https://crypto-intelligence.pages.dev/japan-crypto-listings/#spot-modes) | [Order book and dealer coverage](https://crypto-intelligence.pages.dev/en/japan-crypto-listings/#spot-modes) | [Register and operators’ sources](https://crypto-intelligence.pages.dev/en/japan-crypto-listings/) · [119-asset evidence CSV](https://crypto-intelligence.pages.dev/japan-spot-evidence.csv) |
| Post-quantum migration / 量子耐性への移行 | [対応段階の比較](https://crypto-intelligence.pages.dev/quantum-readiness/) | [Deployment stages by network](https://crypto-intelligence.pages.dev/en/quantum-readiness/) | [Primary sources and dates](https://crypto-intelligence.pages.dev/en/quantum-readiness/) |

The Japan spot-listings report includes a ticker, asset-name and operator-name filter over the full static evidence table. The CSV distinguishes documented access from missing documentation; it does not contain live executable quotes or fee offers.

To cite a result, include the report URL and the data cutoff or evidence review date shown on the page. Source-specific reuse terms are in the [source ledger](SOURCES.md).

## News feed / ニュース購読

新着の公式発表と独自の要約・背景解説をRSSリーダーで購読できます。 / Follow the dated news explanations and source links in your RSS reader. [日本語 RSS](https://crypto-intelligence.pages.dev/news/?format=rss) · [English RSS](https://crypto-intelligence.pages.dev/en/news/?format=rss).

## MCP

Crypto Intelligence runs a free, read-only Model Context Protocol (MCP) server at `https://crypto-intelligence.pages.dev/mcp`. It supports Streamable HTTP without an API key or account. Clients can discover `get_market_brief`, `get_signal_coverage`, and `get_spike_research` with `tools/list`.

AIクライアントから、相場概況、8分析のデータ範囲、急騰・急落の過去検証を参照できます。ツールは公開JSONを読み取ります。 `get_spike_research` の `report_links.ja` / `report_links.en` は、検証結果・方法・限界を読める日英レポートへのリンクです（従来の `source`、`website`、`note`、`data` は変更なし）。 The spike research result also includes bilingual evidence report links; check observation timestamps and limitations before citing findings. [Server manifest](server.json) · [公開API仕様](https://crypto-intelligence.pages.dev/openapi.json)

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m ci.build
python -m http.server 3000 --directory dist
```

Python 3.12。ビルドは公開エンドポイントと保存済みの観測を読み取り、ローカルの `dist/market.json` に生成する。連携・受入試験の詳細は [開発状況](DEVELOPMENT_STATUS.md) と [受入試験](ACCEPTANCE_TESTS.md) を参照。

ブラウザ試験はPlaywrightとChromiumが利用できる環境でサーバーを起動し、`node tests/browser.mjs`。インストール済みのChromiumを指定する場合は `CI_CHROMIUM` に実行ファイルを設定する。

### 日足取得障害時のチャート表示 / Price-chart availability

CryptoKeyholeの無料・商業再利用可能な確定UTC日足（[CC BY 4.0](https://cryptokeyhole.com/data-access/)）について、直近最大90観測/銘柄を元の取得時刻・出典URL・観測日とともに保持します。初期保全は2026-12-26 21:15 JSTに公開確認した市場スナップショットの56銘柄・5,040件です。6時間ごとの正規の観測保存で更新し、取得失敗時には旧データをチャート専用の別経路で表示します。現在の正規履歴が取得できればそれを優先します。保全値は価格、時価総額、シグナル、研究・成績検証に算入しません。

We retain up to 90 observed closed UTC days of the approved free CryptoKeyhole price series, with the original retrieval time and source. If primary history is missing, an explicitly dated chart-only fallback can be displayed; current prices, market caps, signals and research never use retained records. Regular successful observations take precedence.

### 24時間騰落の市場全体比較 / Market breadth

国内個人口座で公式資料の現物取扱を確認した銘柄を対象に、Alternative.meの米ドル建て24時間変化率を集計します。同一データ元・最新観測から10分以内・集計時の1時間以内で10銘柄以上の同時点比較のみ表示し、対象総数と実測数を併記します。横ばいは±0.01%以内、BTCとの差はBTCの騰落率 − 対象中央値（ポイント）。全世界市場や値動きの原因とはみなしません。再取得できない時は取得済みの観測時刻を明示します。

Market breadth uses the same USD 24-hour return source and documented domestic spot universe, with a ten-minute observation window, minimum ten observations, one-hour calculation freshness, exact coverage counts, a ±0.01% flat band, and BTC minus median in percentage points. Saved observations retain their original timestamps and are never represented as fresh market readings.

### 同一30日間の最大下落率 / Historical 30-day drawdown

国内の現物取扱確認銘柄について、CryptoKeyholeの許諾済USD日足終値31日分が同じ期間に揃う場合だけ、30日騰落率・高値からその後の安値までの最大下落率・期間末の終値から期間内最高値へ戻るための必要上昇率を比較します。計算窓の終端はUTC日界の2日前を固定。欠損補完、保存チャート、日中高安、他のデータ元は使わず、予測や売買推奨ではありません。

The historical report compares identical 30-day windows (31 daily closes) with an end fixed two UTC boundaries before the build date. Maximum drawdown respects time order; recovery is the gain from the final close to the window's highest close. It uses licensed primary USD history only and is neither a forecast nor a trade recommendation.

### 主要仮想通貨の用途と供給の違い / Major crypto asset comparison

既存の日英銘柄解説一覧で、BTC・ETH・XRP・SOL・ADA・DOGEの代表的な用途、合意方式、供給の仕組みを一次公式資料リンク付きで比較します。国内の取扱根拠は現物資料確認済みの登録業者を重複なく集計し、取引可能性を保証しません。同じ定義のネイティブ取引に関する取得済観測がある場合のみアクティブアドレス数・取引件数を時刻・出典付き表示します。アドレス数は人数ではなく、異なるチェーンの利用実績ランキングにも使用しません。

The asset guide directory compares representative utility, consensus, and supply mechanisms of six major assets with official protocol links. Domestic spot-access operator evidence is deduplicated; native-transaction observations are dated and source-linked when collected, and missing measurements are not zero activity. Different networks' observations are not ranked.

### 読者の目的から探す / Reader research paths

トップページには、保存時点のBTC参考円価格観測・比較可能な24時間騰落観測の対象数・ニュース取得確認時刻を別々に明示します。現在価格や記事発表時刻とは区別しています。既存の根拠付き調査へのリンクを「今日の市場」「国内現物取扱」「過去の検証」「銘柄・技術」に整理し、既存ランキングへのリンクは正規ホームからのフラグメントに統一します。旧クエリ付きURLは互換を維持し、正規URLを増やしません。

The homepage separates saved BTC indicative-price observations, the comparable 24-hour return sample and the news-check timestamp. Existing research is organized by market, access, history and asset questions. Ranking links use the canonical home route plus its fragment; old query links remain compatible without creating more canonical pages.

### 別配信のUSD参考値 / Independent USD references

CoinLore API v2 は商用無料・出典表示条件に基づき、明示した正規基軸資産と公式契約照合済みのトークンのIDだけを1回の一括取得で扱います。国内現物取扱の公式資料確認済みとの共通部分を別表にし、同期時刻と取得時刻、価格・時価総額の実測件数を表示。Alternative.meとの価格差は同一USD・同一銘柄・10分以内の時刻でのみ計算。CoinLoreを既存の市場価格・シグナル・研究・ランキングに混ぜません。適格な実観測が取得できた時だけ別表を公開し、取得できない場合は空の比較表を表示しません。
