# 本番公開とAdSense

## 公開判定

本番は独立した Cloudflare Pages Free プロジェクト。既存GCFI、GPD、Spatial Signのプロジェクト、DNS、トークンは流用しない。公開ホスト名は `crypto-intelligence.pages.dev`。GitHub PagesのプロジェクトURLは別サイトとホスト名のルートを共有し、独立したルート `ads.txt` の設置に適さない。

2026-12-02時点で Public Suffix List に `pages.dev` を確認した。Googleはリスト掲載プラットフォームのサブドメインをサイト追加対象に挙げている。プロジェクトのルートでファイルを配信できる候補。所有権確認、ポリシー審査と承認はGoogleが行う。

- [Google AdSenseのサイト追加条件](https://support.google.com/adsense/answer/12170421)
- [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat)
- [Cloudflare Pagesの制限](https://developers.cloudflare.com/pages/platform/limits/)
- [Googleの ads.txt FAQ](https://support.google.com/adsense/answer/9785052)

実データの公開前に各出典の商用表示・再配布条件を確認し、出典別に許可範囲を記録する。旧版の `dist/market.json` は評価用データを含んでいたため除去。現行ビルドは [ソース台帳](SOURCES.md) に登録された許諾済みソースのみ。GitHubの検証ジョブは取得と検証だけを実行し、キャッシュとデータの成果物はアップロードしない。CIのスケジュールは1日4回。Cloudflareへの初回公開済み。定期更新の設定と検証は下記に記載。

## データ利用条件

| 出典 | 確認結果 |
| --- | --- |
| 金融庁 | 公式登録一覧を照合に使用。現物の受付状態は各事業者で確認。 |
| GMOコイン | 取引所約款第3条12項に公開板・銘柄を含むAPIの定義、第26条3項に商業利用・再配信等の制限。明示許諾または代替データが必要。 |
| bitFlyer、bitbank、Coincheck、OKJ | 無認証APIの到達性を確認。商業再配布を許諾する条件は未確認。 |
| Coin Metrics Community | 非商用公開データ。商用サイト向け取得系統には採用しない。 |
| CoinGecko Demo | 商用利用には有料契約が必要。採用しない。 |
| CoinMarketCap Basic | 現行の公式案内では無料Basicに1製品の商用利用枠。再配布の制約があるためアプリ内表示と公開JSONの許諾範囲は別途確認。国内の取扱可否・板の代替にはならない。 |

- [GMOコイン取引所サービス約款](https://coin.z.com/corp_imgs/policy/torihikijo-yakkan.pdf?ver=20261114)
- [Coin Metrics Community API](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md)
- [CoinGecko APIライセンス](https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses)
- [CoinMarketCapプラン](https://coinmarketcap.com/api/pricing/)
- [CoinMarketCap商用規約](https://pro.coinmarketcap.com/user-agreement-commercial/)

## 公開後の所有者操作

無料のCloudflare Web Analyticsは「Web Analytics → Add a site」で `crypto-intelligence.pages.dev` を追加し、「Manage site」のスニペットから公開ビーコンの `token` の値だけを取得する。「Workers & Pages → crypto-intelligence → Settings → Variables and Secrets」のProductionに `CI_CF_WEB_ANALYTICS_TOKEN` として設定し、次の本番ビルド後に受信を確認する。検索の表示回数・クリック・登録状況を共有する場合は、Google Search Consoleで当該プロパティを選び、「設定 → ユーザーと権限 → ユーザーを追加」から閲覧アカウントに制限付き権限を付与する。iPhoneで項目が見えない場合はSafariでデスクトップ用Webサイトを表示する。 [Cloudflare Web Analytics](https://developers.cloudflare.com/web-analytics/get-started/) · [Search Consoleの権限](https://support.google.com/webmasters/answer/7687615)

`/market-brief.json` の `hourly_post_material` は、JST 06:00・12:00・21:00の投稿素材となる独立更新先とフィールド `post_material` を示す。主要10銘柄の適格なUSD建て24時間変動率を、日英の短文、観測時刻、出典、UTM、チャートのURLとともに収録する。投稿時点が `expires_at` 以降の場合は `fallback` の `spike_study` を参照する。上昇例と下落例の件数、比較群、分割時点、出典を取得できる。

`rankings` は参考出来高倍率と正式判定を別に提供する。観測日時、`expires_at`、`condition`、`attribution` を投稿に残す。`share_urls` はX、Reddit、note、Substack用の日英UTMリンク。銘柄解説の該当箇所に着地し、集客元の区別に使える。引用には出典ごとの許諾が適用され、キャラクター原画への共有用リンクも提供する。外部SNSの投稿は所有者側で実施する。

朝昼夜の投稿素材タスクは `/market-brief.json` の `hourly_top3` から軽量な `market-posts.json` を読む。投稿済み `observation_id` と `expires_at` を照合し、未使用かつ有効な個別銘柄を選ぶ。該当がなければ `fallback` の日英研究を使う。`post` は日英X本文、`graph.svg` は公表騰落率から算出した2時点の指数比較図。`turnover` と `official_news` は入手できた適格な観測のみ返す。SNSへの送信は含まない。

`image.url` は3枠の横並びPNG。`expires_at`、`observation_ids`、`sha256` は素材と同じ観測を使っていることの照合に使用する。`image` が空または期限切れの場合は個別の適格データまたは研究素材を使用する。公開ブランチに保持するPNGは最大8件、1枚96 KiB以下。`post` の価格と出来高の観測時刻は個別に記載し、公式発表が確認できた銘柄には `news_post` の日英追記を添える。

IndexNowの公開認証キーは `web/c299903fff1c97381b6cec5dc4f45e9e.txt`。本番でキー本文を照合してから、更新した本番canonical URLを参加検索エンジンへ通知する。Googleへの直接通知には使わない。Google向けには日英の初期HTML、内部リンク、canonical・hreflang、既存サイトマップと通常の自動クロールを使う。受理と検索への掲載は別に確認する。 [IndexNow仕様](https://www.indexnow.org/documentation)

既存のニュース定刻実行は2系統で約30分間隔の取得を目指し、25分未満の重複実行を省く。日英のcanonicalニュースページは同じ公開索引の短い記事一覧から初期HTMLを組み立て、取得できない場合はビルド時の掲載分を返す。定刻ジョブは重要記事の公表から公開確認までの60分達成件数を記録する。時刻不明と記事未検出は別集計とし、未検出の重要ニュース全体に対する捕捉率は推定しない。新規の重要記事を日英両ページで確認できた場合にのみ、2 URLをIndexNowへ通知する。

定期運用では、ニュースページの新着と公開確認時刻を確認する。検索改善の判断には、取得可能なSearch Consoleの日本・米国モバイル向け表示回数、クリック、掲載順位と、別途測定した訪問数を使う。未取得の値やIndexNowの受付を順位・流入実績として記録しない。

AI検索の取得調査では、検索用のOAI-SearchBot、PerplexityBot、Googlebot、Bingbotと、回答時の取得に使われるChatGPT-User・Perplexity-Userを確認する。robots.txtの公開指定と、Cloudflare側の管理ルール・チャレンジ、実際のAI回答の引用先を個別に確認する。公開ページの応答試験には検索用UAを使い、真正ボットの判定はCloudflareのAI Crawl Controlやイベント記録で確認する。学習用エージェントの設定やサイト全体の保護はこの確認で変更しない。 [OpenAIのクローラー](https://platform.openai.com/docs/bots) · [GoogleのAI検索](https://developers.google.com/search/docs/appearance/ai-features) · [Perplexityのクローラー](https://docs.perplexity.ai/docs/resources/perplexity-crawlers) · [Cloudflare AI Crawl Control](https://developers.cloudflare.com/ai-crawl-control/)

1. Google AdSenseにログインし、本番 `crypto-intelligence.pages.dev` を追加する。Googleが求める認証、運営者・支払い・本人情報の登録を行う。
2. 発行された公開パブリッシャーIDを `CI_ADSENSE_PUBLISHER=pub-…`、確定したURLを `CI_SITE_ORIGIN` に指定すると、日英トップ・主要調査・通貨解説に認証用メタタグが入り、ルートの `ads.txt` とIDが一致する。公開検証では `ads.txt` の応答形式と主要ページの一致を確認する。未発行時は空欄。
3. Googleは、所有権確認方法として広告コード、`ads.txt`、メタタグを受け付ける。審査中は既存のメタタグを使い、所有確認と審査状況はGoogle側で区別する。本番の日英ページはインデックスを許可している。
4. サイトが `Ready` になり、Googleの「プライバシーとメッセージ」で対象地域の認定CMPを公開済みであることを確認した後、下記の配信設定を使用する。

- [Google AdSenseのサイト接続](https://support.google.com/adsense/answer/7584263)
- [GoogleのCMP要件](https://support.google.com/adsense/answer/13554116)

## Git連携と定期更新

本番は [Crypto Intelligence](https://crypto-intelligence.pages.dev/) の Cloudflare Pages Free プロジェクト。`main` にGit連携済み。

- ビルドコマンドは `pip install -r requirements.txt && CI_PUBLIC_BUILD=1 CI_SITE_ORIGIN=https://crypto-intelligence.pages.dev python -m ci.build`。出力は `dist`。
- `CF_PAGES_COMMIT_SHA` を公開版に記録し、GitHub Actions がコミット、日英ルート、ads.txt、サイトマップ、市場データの生成時刻と出典を照合する。
- 定期ジョブは1日4回。収集・試験が成功すると、そのUTC 6時間枠を示すマーカーを `main` に書き込み、既存のGit連携を通じてCloudflareを起動する。マーカーは観測データを含まない。登録済み連携とActionsの標準トークンを使う。
- 更新コミットには起動種別、Actions実行ID、更新枠を記録し、同じ内容を公開版の `snapshot.json` と照合する。定刻実行の確認には `schedule` の実行記録と、その更新コミットの公開が必要。
- 手動更新は `gh workflow run verify.yml --repo Mike05102/crypto-intelligence --ref main -f refresh=true`。6時間枠で重複抑止し、通常月の定期ビルドは最大124回。現行のFree枠は500ビルド/月（アカウント全体）。追加の手動コードpushと他プロジェクトの消費は別途カウントされる。
- 公開版照合は `python -m ci.live <Git SHA>`。Cloudflare側のビルド失敗時は直前の公開版が残り、GitHubで照合が失敗する。

公開版が更新されない場合は Cloudflare Pages の **Deployments** で最新 `main` SHA の有無を調べる。SHAの記録がなければ **Settings → Builds & deployments** のproduction branchと自動デプロイを確認する。ビルド記録が失敗なら記録の最初のエラーを診断する。既存のGit連携を使用し、APIトークンの新規発行は不要。公開検証クライアントは[Cloudflare公式ガイド](https://developers.cloudflare.com/pages/platform/known-issues/#browser-integrity-check-on-pages)に合わせてアプリ名を識別する。

権限修復後の初回更新試験では、旧版が未配信のまま残した6時間マーカーと区別するためマーカー形式を `v2:YYYY-MM-DD/N` に変更。既に現行形式で更新済みの枠では書き込みを省略し、チェックアウトした `main` が公開に反映されているか照合する。

### 承認後の広告配信

既定は広告停止。配信を開始するときは当該サイトのAdSenseステータス `Ready`、認定CMPメッセージの公開、対象サイトで自動広告がオフであることを確認する。Privacy & messagingで対象サイトのプライバシーポリシーを指定し、欧州向けに配信する場合は同意・拒否・選択変更をGoogleのプレビューで検証する。

Cloudflare PagesのProductionで、ビルドと実行時の両方に既存の `CI_ADSENSE_PUBLISHER`、確認済みの `CI_ADSENSE_SITE_READY=1` と `CI_ADSENSE_CMP_PUBLISHED=1`、管理画面で作成したレスポンシブ広告ユニットの `CI_ADSENSE_HOME_SLOT`（10桁）を設定する。 `CI_ADSENSE_REGIONS=jp` は日本のみ、`jp-europe` は日本・欧州経済領域・英国・スイスを対象とする。広告配信対象かどうかはCloudflareの国コードで判定し、国が不明な場合は配信しない。欧州の同意選択と取り消しはGoogle認定CMPが処理する。

配信対象の日英ホームに、Google公式スクリプトと本文末尾の広告ユニット1枠を追加する。GoogleのCSP仕様に従って応答ごとにnonceを発行し、広告を含むHTMLはキャッシュしない。検証用の `revision` 付きURLは静的HTMLを返す。停止時は `CI_ADSENSE_SITE_READY` を外して再公開するとホームの通常リクエストにFunctionsを使用しない。稼働時はCloudflareの無料Functions枠内で運用し、上限到達時に静的HTMLを配信する設定を使用する。 [GoogleのCSP手順](https://support.google.com/adsense/answer/16283098) · [Googleの欧州メッセージ](https://support.google.com/adsense/answer/10960768) · [Pagesの無料枠と静的配信](https://developers.cloudflare.com/pages/functions/routing/#fail-open--closed)

承認後の確認順序は、まず `node tests/adsense.mjs` で承認・CMP・地域の制御を確認し、日本限定で配信を始める。通常URLの日英ホームで広告枠1つ、地域外の応答で広告スクリプトが配信されないこと、プライバシー表示を確認する。欧州向けに広げる場合はGoogleのプレビューで同意・拒否・選択変更を確認する。配信開始はAdSenseの広告表示回数、収益発生はAdSenseの収益レポートで個別に判定する。検証で表示や同意に問題が見つかった場合はProductionの `CI_ADSENSE_SITE_READY` を外して配信を停止する。

### AdSenseのサイト追加条件の再確認

GoogleはPublic Suffix Listに掲載されるプラットフォームのサブドメインを「サイト」の対象に挙げている。2026年12月3日に公式リストで `pages.dev` の掲載を再確認した。したがって `crypto-intelligence.pages.dev` は公開されているホスト名の条件を満たす。アカウント上の追加受付、所有確認、コンテンツ審査は別の段階となる。

通貨解説は `/assets/` と `/en/assets/` を入口として、各通貨の静的な本文を固有URLに公開する。サイトマップに両言語を含め、検索ロボットにcanonicalと相互の言語URLを提示する。Search Consoleの認証ファイル `web/google220f539104775fea.html` は編集せず、既存のサイトマップURLを継続使用する。

Search Consoleのサイトマップ取得状態は対象プロパティの最終読み込み日時とエラーの内訳で追跡する。送信済みのXML・テキストは同じURLのまま配信する。Googleはrobots.txtからの発見にも対応し、大きな変更がなければ再送信を求めていない。手動インデックス登録の日次枠はサイトマップ取得と別の機能。 [Googleのサイトマップレポート](https://support.google.com/webmasters/answer/7451001)

- [Googleのサイト種別の説明](https://support.google.com/adsense/answer/12170421)
- [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat)
- [AdSenseへのサイト追加](https://support.google.com/adsense/answer/12169212)
- [認定CMPの対象地域と要件](https://support.google.com/adsense/answer/13554116)

### サイトマップの測定とGoogle側の状態

正規の `/sitemap.xml` は全URLを保持する。主要ページ限定XMLは `/sitemap-core.xml`、UTF-8の全URLリストは `/sitemap.txt`。公開robots.txtから3つに到達できる。Search Consoleのプロパティ `https://crypto-intelligence.pages.dev/` の「サイトマップ」で短いXMLを送信できる。URL検査の「インデックス登録をリクエスト」は別機能で、割り当て量の超過はページのライブテストの合否とは別に記録する。Googleによる取得・検索掲載はレポートで確認する。 [Googleのサイトマップ仕様](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) · [GoogleのURL検査](https://support.google.com/webmasters/answer/9012289) · [Yahoo!検索の更新](https://support.yahoo-net.jp/SccSearch/s/article/H000010324)

#### 公開HTTPとGoogle側の取得記録

2026-12-04、Pythonライブラリ既定のUser-Agentで本番サイトマップはHTTP 403・Cloudflare 1010を返した。アプリ識別子、Googlebot形式、Google検査ツール形式の公開試験ではHTTP 200。Cloudflare公式資料では、pages.devのBrowser Integrity Checkは無効化できない。検証クライアントは自分の識別子を送信する。User-Agentを変えた公開試験はGoogle本体の取得を示さない。Search Consoleはサインイン画面まで確認し、レポートの取得を確認できていない。 [Cloudflare 1010の仕様](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1010/)

2026-12-04 07:21 UTC、Googleの公開ライブ検査で本番トップと正規XMLを直接検査した。Google Inspection Toolのスマートフォン設定で両方とも取得成功、クロール許可を確認。Search Consoleの定期取得・検出URL数・インデックス登録は別の処理であり、当該プロパティの最新レポートは未確認。同じ登録操作は実施していない。 [トップの検査](https://search.google.com/test/rich-results/result?id=-lzjdr-myrRj2-7h8qnOLA) · [正規XMLの検査](https://search.google.com/test/rich-results/result?id=NQ7xLAijiOKO5VeJdJJE0w)

#### Google自然検索の一回取得

`python -m ci.search_console --start YYYY-MM-DD --end YYYY-MM-DD --output ../ci-search-console.json` は、確定済みのWeb検索レポートから期間合計・日別・クエリ別・ページ別のクリック数、表示回数、CTR、平均掲載順位を取得する。Search Consoleの対象プロパティを閲覧できる認証に読み取り専用の `webmasters.readonly` スコープが必要。既存のGoogleアプリケーションデフォルト認証と `google-auth`・`requests` を使うか、既存のOAuthアクセストークンを実行環境の `CI_GSC_ACCESS_TOKEN` に設定する。資格情報と出力はサイトやリポジトリに公開しない。 [Google Search Console APIの認証](https://developers.google.com/webmaster-tools/v1/how-tos/authorizing)

`--inspect-sitemap` は全サイトマップURLの検査結果、Googleが選んだ正規URL、判定別件数を追記する。プロパティ全体の登録件数は「ページのインデックス登録」のグラフCSVを `--page-indexing-chart` で読み込む。APIの権限がない場合は、検索タイプをWebに設定してエクスポートしたZIPを `--performance-export` で読み込める。クエリは匿名化やAPIの上位行制限を伴い、クエリ行の合計にはサイト全体の集計値を使わない。 [検索パフォーマンスAPI](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) · [ページのインデックス登録](https://support.google.com/webmasters/answer/7440203)

集客の主指標は既存のWeb AnalyticsでGoogle検索を参照元とする日別の訪問。Search Consoleのクリックは検索側の指標として別に記録する。比較期間の日数とタイムゾーンを揃え、アクセス権やデータがなければ未取得として扱う。 [Googleの指標の比較](https://developers.google.com/search/docs/monitor-debug/google-analytics-search-console)

### 公式ニュースの独立更新

`news.yml` は毎時37分に起動し、直前の成功から45分以内の重複取得を避ける。毎時53分の `verify.yml` は、索引が65分以上経過した場合、全出典で取得に失敗した場合などに、同じジョブで自動復旧する。主ジョブが失敗・タイムアウトした場合も `verify.yml` が復旧を試みる。取得処理の実行エラーは同じ起動内で1回再試行する。主系と復旧系は同じ同時実行グループを使う。公開状態の読み取りは `python -m ci.refresh_watch check`。定刻起動と復旧は公開実行ID、cron、受付理由で区別する。GitHub Actionsの定刻イベント全体が遅延・欠落する場合は、次に届いた定刻イベントで回復する。 [GitHubの定刻実行](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

日英反映が確認できない場合は、キャッシュ更新を待って最大3回再確認する。確認できない記事は `news-index` の `news-delivery-pending.json` に残し、次の定刻取得で、引き続きニュースページの掲載対象となっている記事を再確認する。発表時刻付きの60分達成件数は日英両ページの掲載を初めて確認した時刻で集計し、日付のみの記事は別集計とする。

日英ホームとニュースタブは `/news/?format=edition` からニュース版を取得する。日英ニュースページのHTMLも同じニュース版から生成する。ホームには日本時間で当日を含む直近3日分を表示し、報道時刻・日付のみの記事も掲載する。一次資料の発表時刻を確認できた記事のみを24時間・60分の指標に使う。市場報道を起点に確認した独自解説は `ci/news.py` の `MARKET_BRIEFINGS` に記録し、報道日時と取引日・予定日を分ける。

公式索引、量子耐性の日次確認、投稿素材、出来高の6時間枠を `news-index` に保存する。公式索引は256 KiB、6時間履歴は90日・2 MiBを上限とし、更新コミットには `[CF-Pages-Skip]` を付ける。公開検証はコミット固定URLと公開ブランチのニュース・TOP3を照合する。公開ブランチの一方のURLに古い内容が残る場合は、ブラウザと監視がもう一方のURLの公開時刻を照合する。市場の6時間更新では未収録枠を取り込み、日次基準枠と取得時点付きネットワーク観測を年別に保存する。市場の復旧判定はGitHub上の記録と公開スナップショットの実行IDを照合する。記録から25分たって公開が確認できない場合は枠内で1回再デプロイする。 [Cloudflareのデプロイ省略設定](https://developers.cloudflare.com/pages/configuration/git-integration/github-integration/)

### 2026-12-10 公開設定の確認

所有者はAdSenseの初期設定と支払いプロフィールの完了を確認済み。公開側の認証メタタグとads.txtは接続準備の証拠として利用する。サイトの審査承認と認定CMPの公開を確認できた場合に配信を開始する。Google Search ConsoleとBing Webmaster Toolsの登録・順位・流入は、それぞれの管理画面で判断する。Yahoo!検索も実際の掲載を確認してから記録する。

### サイトマップの独立した配信経路

本番のrobots.txtは、従来のXMLインデックスと、GitHub Rawの一括XML・UTF-8テキスト版を案内する。既存の市場更新ジョブが `dist/sitemap.{xml,txt}` を `data/sitemap-mirror.{xml,txt}` に同期する。手動リリースで公開URLを追加・削除する場合は、生成した両ファイルを同じコミットに含める。GitHub RawのXML応答のContent-Typeは `text/plain; charset=utf-8`。本番検証でXMLの名前空間、重複の有無、正規URL集合、テキスト版の内容を照合する。Googleの定期処理はSearch Console側で確認する。 [Googleの別ホスト配信手順](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap#cross-submit)

### 日本・米国のモバイル検索の比較

既存のSearch Console CLIで `--mobile-targets` を指定すると、主要語と出来高・国内取扱の複合語を含む23語について、日本・米国のモバイル検索を同じ長さの2期間で比較する。クリック・表示・CTR・平均掲載順位の差分と、次に確認する施策の候補を出力する。Googleの行が返らない語は未計測。平均掲載順位は期間中の表示に基づく集計値で、検索結果の特定時刻の順位とは異なる。認証・出力は既存の読み取り専用経路を使用し、公開Actionsのログや公開サイトには指標を書き出さない。 [Search Consoleの集計仕様](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)

既存のリリース検証は `python -m ci.seo_audit dist` で公開ページのタイトル、見出し、説明、canonical、相互hreflang、構造化データ、内部リンクを確認する。検索順位とインデックス登録の測定にはSearch Consoleの権限が必要。

### Sitemap editorial dates
`data/editorial-lastmod.json` records known substantive page edits with their public Git commit, UTC date and exact canonical paths. Keep it updated only when primary content, structured data or navigation links materially change; never substitute a deploy timestamp or update it just to request recrawling. The sitemap combines these verified date floors with valid source-observation dates and omits unknown dates. The full, core and grouped XML sitemaps must agree. This is an indexing hint, not proof of Google indexing or position.
