# 本番公開とAdSense

## 公開判定

本番は独立した Cloudflare Pages Free プロジェクトを使用する候補。既存GCFI、GPD、Spatial Signのプロジェクト、DNS、トークンは流用しない。公開ホスト名はプロジェクト作成時に確定する。GitHub PagesのプロジェクトURLは別サイトとホスト名のルートを共有し、独立したルート `ads.txt` の設置に適さない。

2026-12-02時点で Public Suffix List に `pages.dev` を確認した。Googleはリスト掲載プラットフォームのサブドメインをサイト追加対象に挙げている。プロジェクトのルートでファイルを配信できる候補。所有権確認、ポリシー審査と承認はGoogleが行う。

- [Google AdSenseのサイト追加条件](https://support.google.com/adsense/answer/12170421)
- [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat)
- [Cloudflare Pagesの制限](https://developers.cloudflare.com/pages/platform/limits/)
- [Googleの ads.txt FAQ](https://support.google.com/adsense/answer/9785052)

実データの公開前に各出典の商用表示・再配布条件を確認し、出典別に許可範囲を記録する。現行の `dist/market.json` は評価用データを含むため公開対象外。GitHubの検証ジョブは取得と検証だけを実行し、キャッシュとデータの成果物はアップロードしない。CIのスケジュールは1日4回。Cloudflare公開・自動更新は未接続。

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

1. Google AdSenseにログインし、本番 `https://<project>.pages.dev/` を追加する。Googleが求める認証、運営者・支払い・本人情報の登録を行う。
2. 発行された公開パブリッシャーIDを `CI_ADSENSE_PUBLISHER=pub-…`、確定したURLを `CI_SITE_ORIGIN` に指定すると、ビルドがサイト認証用メタタグとルートの `ads.txt` を生成する。アカウントの秘密鍵は不要。未発行時は空欄。
3. Googleが提示するサイト所有権確認を完了し、審査を依頼する。認証ファイルは現在のビルドで試験可能だが、本番用のnoindex解除とクロール確認は公開前に行う。
4. 承認後、Googleのプライバシーとメッセージ機能または適合する認定CMPを接続し、同意の適用を確認して広告表示を有効化する。現行のビルドは広告スクリプトを読み込まない。

- [Google AdSenseのサイト接続](https://support.google.com/adsense/answer/7584263)
- [GoogleのCMP要件](https://support.google.com/adsense/answer/13554116)
