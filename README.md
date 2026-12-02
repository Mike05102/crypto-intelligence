# Crypto Intelligence

国内暗号資産の市場調査。進捗と初回公開の条件は [開発状況](DEVELOPMENT_STATUS.md) と [受入試験](ACCEPTANCE_TESTS.md) に記録。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m ci.build
python -m http.server 3000 --directory dist
```

Python 3.12。ビルドは金融庁・取引所の公開エンドポイントを読み取り、ローカルの `dist/market.json` に生成する。キャッシュと取得結果はGit管理外。HTTP失敗や日足欠損を架空データで補完しない。配信環境の設定は未完了。

ブラウザ試験はPlaywrightとChromiumが利用できる環境でサーバーを起動し、`node tests/browser.mjs`。インストール済みのChromiumを指定する場合は `CI_CHROMIUM` に実行ファイルを設定する。
