# Crypto Intelligence

日本で取り扱われる暗号資産の価格・分析・公式ニュースを日英で公開しています。[日本語](https://crypto-intelligence.pages.dev/) · [English](https://crypto-intelligence.pages.dev/en/) · [調査・投稿用データ](https://crypto-intelligence.pages.dev/market-brief.json)

Free bilingual research on crypto assets available in Japan, with dated market observations and a reproducible study of sharp gains and losses. [Research data](https://crypto-intelligence.pages.dev/spike-research.json)

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m ci.build
python -m http.server 3000 --directory dist
```

Python 3.12。ビルドは公開エンドポイントと保存済みの観測を読み取り、ローカルの `dist/market.json` に生成する。連携・受入試験の詳細は [開発状況](DEVELOPMENT_STATUS.md) と [受入試験](ACCEPTANCE_TESTS.md) を参照。

ブラウザ試験はPlaywrightとChromiumが利用できる環境でサーバーを起動し、`node tests/browser.mjs`。インストール済みのChromiumを指定する場合は `CI_CHROMIUM` に実行ファイルを設定する。
