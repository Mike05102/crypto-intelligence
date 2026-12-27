export default {
  "reviewed_at": "2026-12-27T06:39:42+00:00",
  "source_snapshot": {
    "checked_at": "2026-12-27T06:24:19.481474+00:00",
    "unreviewed_timed_candidates_72h": 2,
    "reviewed_candidate_urls": [
      "https://corp.zaif.jp/info/20261225-1",
      "https://github.com/sei-protocol/sei-chain/releases/tag/v6.8.1"
    ]
  },
  "articles": [
    {
      "feed": "ZAIF",
      "url": "https://corp.zaif.jp/info/20261225-1",
      "date": "2026-12-25T07:05:44+00:00",
      "first_retrieved_at": "2026-12-25T08:19:00+00:00",
      "reviewed_at": "2026-12-27T06:39:42+00:00",
      "publisher": [
        "Zaif",
        "Zaif"
      ],
      "title": [
        "Zaif、COT・MONA・XCP・SKEBの取扱廃止予定を発表",
        "Zaif announces planned delisting of COT, MONA, XCP and SKEB"
      ],
      "change": [
        "Zaifは4銘柄の板取引を2027年1月22日13時、取扱全体を2月3日13時に終える予定です（日本時間）。COTとMONAの販売所は既に停止しています。",
        "Zaif plans to end order-book trading for the four assets at 13:00 JST on January 22, 2027, and discontinue overall handling at 13:00 JST on February 3. Dealer trading for COT and MONA is already suspended."
      ],
      "why": [
        "SKEBの出金申請は1月25日14時まで、通常出金終了は2月1日15時。COT・MONA・XCPの通常出金は2月3日13時終了予定です。現在の受付可否・日程変更は公式案内を確認してください。",
        "SKEB withdrawal requests close at 14:00 JST on January 25 and withdrawals at 15:00 on February 1. Normal withdrawals for COT, MONA and XCP are scheduled to end February 3 at 13:00. Check the official notice for availability and schedule changes."
      ],
      "symbols": [
        "COT",
        "MONA",
        "XCP",
        "SKEB"
      ],
      "priority": true,
      "category": "listing"
    },
    {
      "feed": "SEI",
      "url": "https://github.com/sei-protocol/sei-chain/releases/tag/v6.8.1",
      "date": "2026-12-25T06:37:06+00:00",
      "first_retrieved_at": "2026-12-25T06:52:25.499944+00:00",
      "reviewed_at": "2026-12-27T06:39:42+00:00",
      "publisher": [
        "Sei開発チーム",
        "Sei developers"
      ],
      "title": [
        "Sei、RPCノードのトレース出力修正 v6.8.1 を公開",
        "Sei releases v6.8.1 to correct RPC trace output"
      ],
      "change": [
        "Seiはv6.8.1で、同一ブロックの別取引間で状態情報が混入し、実際の実行と異なるトレースを返す場合がある問題を修正しました。RPCノードには更新が必要と説明しています。",
        "Sei v6.8.1 fixes a trace-output issue in which state from one transaction could leak into traces of another transaction in the same block. The release requires RPC nodes to upgrade."
      ],
      "why": [
        "残高や送金履歴をRPCトレースに依存するサービスは更新案内を確認できます。公式発表はチェーンの一斉停止や実際の残高変更を示すものではありません。",
        "Services using RPC traces for transaction information can consult the upgrade guidance. The announcement does not report a coordinated chain halt or an actual balance change."
      ],
      "symbols": [
        "SEI"
      ],
      "priority": true,
      "category": "protocol"
    },
    {
      "feed": "EF",
      "url": "https://blog.ethereum.org/en/2026/12/23/ethbench",
      "date": "2026-12-23",
      "date_kind": "date",
      "first_retrieved_at": "2026-12-23T14:23:41+00:00",
      "reviewed_at": "2026-12-27T06:39:42+00:00",
      "publisher": [
        "イーサリアム財団",
        "Ethereum Foundation"
      ],
      "title": [
        "イーサリアム財団、AIのプロトコル実装能力を測るEthBenchを公開",
        "Ethereum Foundation releases EthBench to evaluate AI protocol implementation"
      ],
      "change": [
        "財団は17種類のAIモデル、5つの実行・合意クライアント、195件の独自プロトコル仕様を使う評価の初版を公開しました。公開課題に対して非公開の検証を行います。",
        "The foundation released an evaluation using 17 AI models, five execution and consensus clients, and 195 custom protocol specifications. Public tasks are evaluated with private checks."
      ],
      "why": [
        "AIによるEthereum開発を検証する研究基盤です。本番Ethereumへの新仕様導入や、モデルによる安全性の保証を発表したものではありません。",
        "This supplies evidence for evaluating AI-assisted Ethereum development. It does not introduce new mainnet rules or guarantee the safety of any model."
      ],
      "symbols": [
        "ETH"
      ],
      "priority": true,
      "category": "protocol"
    }
  ]
};
