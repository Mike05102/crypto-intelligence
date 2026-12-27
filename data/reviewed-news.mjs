export default {
  "reviewed_at": "2026-12-27T14:38:37+00:00",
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
    },
    {
      "first_retrieved_at": "2026-12-27T14:37:54+00:00",
      "reviewed_at": "2026-12-27T14:38:37+00:00",
      "date_kind": "date",
      "independent_review": true,
      "priority": true,
      "feed": "LIDO-GOV-REVIEW",
      "url": "https://research.lido.fi/t/security-disclosure-launchnodes-precautionary-exits/12340",
      "date": "2026-12-26",
      "publisher": [
        "Lido Governance（運用関係者）",
        "Lido Governance (operator contributors)"
      ],
      "title": [
        "Lidoの運用関係者、Launchnodes検証者の退出状況を12月26日に更新",
        "Lido contributors update Launchnodes validator exits on December 26"
      ],
      "change": [
        "運用関係者の12月26日追記によると、Launchnodesの基盤事象を受け、1,144検証者（259,596 ETH）の退出を進めており、182,897 ETH分がオフライン。ステークを他の運用者へ移す計画です。",
        "In a December 26 update, Lido contributors reported precautionary exits of 1,144 validators holding 259,596 ETH after an infrastructure incident at Launchnodes. Validators representing 182,897 ETH were offline, and stake was being reallocated."
      ],
      "why": [
        "追記時点では検証者鍵へのアクセスやスラッシング危険増加の兆候はないと説明しています。オフライン期間のstETHのAPR影響は約9ベーシスポイント減の見込みで、実際の影響と補填額は未確定です。",
        "The update reported no indication of validator-key access or heightened slashing risk. It estimated a roughly nine-basis-point reduction in stETH APR while validators remain offline; final impact and reimbursement are not yet determined."
      ],
      "symbols": [
        "ETH"
      ],
      "category": "protocol"
    },
    {
      "first_retrieved_at": "2026-12-27T14:37:54+00:00",
      "reviewed_at": "2026-12-27T14:38:37+00:00",
      "date_kind": "date",
      "independent_review": true,
      "priority": true,
      "feed": "SBI-VC-REVIEW",
      "url": "https://www.sbivc.co.jp/newsview/antclunyhe",
      "date": "2026-12-25",
      "publisher": [
        "SBI VCトレードほか",
        "SBI VC Trade and partners"
      ],
      "title": [
        "JPYSC、1月6日にEthereum上での流通開始を予定",
        "JPYSC plans public Ethereum circulation from January 6"
      ],
      "change": [
        "SBIグループなどは、12月25日の令和9年度税制改正大綱の閣議決定を受け、信託型円建てステーブルコインJPYSCのパブリックチェーン流通を2027年1月6日に開始する予定と公表しました。",
        "SBI Group and partners announced that trust-backed yen stablecoin JPYSC is scheduled to enter public-chain circulation on January 6, 2027, following the December 25 Cabinet decision on the FY2027 tax reform outline."
      ],
      "why": [
        "SBI VCトレードの入出庫開始は同日のメンテナンス後、16時頃を予定しています。対象はEthereum本体のみで、L2等は対象外。現時点のサービス開始済みを意味せず、実際の受付は公式案内で確認してください。",
        "SBI VC Trade plans transfers after maintenance, around 16:00 JST on that date. The supported chain is Ethereum mainnet only, not layer-two networks. The announcement is a future schedule, not confirmation that transfers are already available."
      ],
      "symbols": [
        "ETH",
        "JPYSC"
      ],
      "category": "adoption"
    },
    {
      "first_retrieved_at": "2026-12-27T14:37:54+00:00",
      "reviewed_at": "2026-12-27T14:38:37+00:00",
      "date_kind": "date",
      "independent_review": true,
      "priority": true,
      "feed": "SBI-VC-REVIEW",
      "url": "https://www.sbivc.co.jp/newsview/u5b7lsfoif",
      "date": "2026-12-25",
      "publisher": [
        "SBI VCトレード",
        "SBI VC Trade"
      ],
      "title": [
        "SBI VCトレード、MEXCとの暗号資産入出庫の既存対応を公表",
        "SBI VC Trade confirms existing MEXC transfer restrictions"
      ],
      "change": [
        "12月25日の公式告知は、FinCENのMEXCに関する措置の公表時点から同社が実施している対応を説明。MEXC宛ての出庫は受付せず、MEXCからの入庫は一時保留して個別確認しています。",
        "The December 25 notice explained measures already in place since FinCEN announced its MEXC action: outbound transfers to MEXC are not accepted, and incoming transfers from MEXC are held for individual review."
      ],
      "why": [
        "FinCENは12月4日に米国側の措置発効日を2027年1月9日へ延期しましたが、SBIの告知は同社が発効前から対応している点を明示。米国側の発効延期と国内業者の運用は別です。",
        "FinCEN announced on December 4 that the US order would take effect on January 9, 2027. SBI says its own restrictions preceded that date; the US timetable and the operator’s policy are distinct."
      ],
      "symbols": [],
      "category": "regulation",
      "references": [
        {
          "url": "https://www.fincen.gov/news/news-releases/fincen-extends-effective-date-order-prohibiting-certain-transmittals-funds-involving-mexc-global",
          "label": "FinCEN, Dec. 4"
        }
      ]
    }
  ],
  "coverage_snapshot": {
    "checked_at": "2026-12-27T13:52:35.012404+00:00",
    "source_observed": 82,
    "source_expected": 86,
    "editorial_source_observed": 24,
    "editorial_source_expected": 28,
    "unavailable_sources": [
      "MSTR",
      "SEC-CRYPTO",
      "SEC-LITIGATION",
      "SOL-BLOG"
    ]
  }
};
