// Original descriptions, based on project documentation.
import {protocolGuides} from './guides-protocols.mjs';
export const guides = {
  ...protocolGuides,
  SHX: {
    name: 'Stronghold SHx',
    source: 'https://stronghold.co/shx',
    ja: [
      '決済事業者Strongholdが発行し、2018年末に既存利用者へ一部を配布した。',
      'Stellar上の発行資産。移転の確定はStellar Consensus Protocolに依存し、発行体の決済サービスとは別に動く。',
      '対応する決済サービスの報酬や、ガバナンスへの参加に用いられる。発行体が示す最大供給量は1,000億SHXで、取引可能な流通量は別に確認する。',
      '対応事業者を通じた決済との接点がある。利用できるサービス、発行体への依存、保管先・取引所のネットワーク指定、流動性に注意が必要。',
    ],
    en: [
      'Payments company Stronghold created SHx and distributed part of the supply to early users at the end of 2018.',
      'SHx is an issued asset on Stellar. Transfers are finalized through Stellar Consensus Protocol, separately from the issuer’s payment services.',
      'SHx supports rewards in participating payment services and participation in governance. Stronghold gives a maximum supply of 100 billion SHX. Check circulating supply separately.',
      'The token connects with participating payment services. Service availability, issuer reliance, the network supported by wallets or exchanges, and liquidity all carry risks.',
    ],
  },
  BTC: {
    source: 'https://bitcoin.org/bitcoin.pdf',
    ja: [
      '2008年の論文発表を経て2009年にネットワークが稼働した。中央発行者を必要としない電子的な価値移転を目指した。',
      '未使用トランザクション出力（UTXO）を署名で使用し、プルーフ・オブ・ワークでブロックの順序を確定していく。',
      '主な用途は価値の保有と送金。新規発行はブロック報酬として配分され、21万ブロックごとに補助金が半減する。発行上限は約2,100万BTC。',
      '単純な発行規則と検証可能性が強み。価格変動、秘密鍵紛失、混雑時の手数料、採掘の集中に注意が必要。',
    ],
    en: [
      'A 2008 paper preceded the network launch in 2009. Bitcoin was designed for electronic value transfer without a central issuer.',
      'Transactions spend signed unspent outputs (UTXOs). Proof of work determines the ordering of blocks.',
      'BTC is used for holding and transferring value. The block subsidy halves every 210,000 blocks, with issuance capped at roughly 21 million BTC.',
      'Verifiable issuance is a strength. Price volatility, lost keys, congestion fees and mining concentration are risks.',
    ],
  },
  ETH: {
    source: 'https://ethereum.org/en/what-is-ethereum/',
    ja: [
      '2015年にネットワークが稼働し、2022年にプルーフ・オブ・ステークへ移行した。',
      'Ethereum Virtual Machineがスマートコントラクトを実行し、バリデーターがステークを使って合意を形成する。',
      '送金、トークン発行、分散型金融などに使われる。ETHには固定の最大供給量がなく、報酬による発行と基本手数料の焼却が供給を変える。',
      '公開されたプログラムを組み合わせやすい。コントラクトの欠陥、ブリッジ障害、手数料変動、ステーキングの集中がリスクとなる。',
    ],
    en: [
      'Ethereum launched in 2015 and switched to proof of stake in 2022.',
      'The Ethereum Virtual Machine runs smart contracts, while validators use staked ETH to participate in consensus.',
      'The network supports transfers, token issuance and decentralized finance. Validator issuance and base-fee burning shape ETH supply, which has no fixed cap.',
      'Public contracts can be combined into new applications. Contract bugs, bridge failures, variable fees and staking concentration are material risks.',
    ],
  },
  SOL: {
    source: 'https://solana.com/docs',
    ja: [
      'Solanaのメインネットベータは2020年に始動した。取引処理量と応答速度を重視する汎用チェーン。',
      'プルーフ・オブ・ステークを基盤とし、Proof of Historyで順序付けを補助する。競合しないアカウントを使う命令は並列処理できる。',
      'SOLは手数料やステーキングに使う。ネットワークは決済、取引、NFT等を扱い、供給はインフレ報酬と手数料の仕組みで変動する。',
      '小さな取引を頻繁に実行しやすい。ネットワーク障害、混雑、バリデーター運用負荷、アプリ固有の欠陥がリスクとなる。',
    ],
    en: [
      'Solana launched its mainnet beta in 2020. The general-purpose network prioritizes transaction throughput and responsiveness.',
      'Proof of stake supports consensus, and Proof of History helps order events. Instructions using non-conflicting accounts can execute in parallel.',
      'SOL is used for fees and staking. The network supports payments, trading and NFTs. Inflation rewards and fee mechanics affect supply.',
      'Frequent small transactions are practical. Outages, congestion, validator operating demands and application defects remain risks.',
    ],
  },
  XRP: {
    source: 'https://xrpl.org/docs/introduction/what-is-xrp',
    ja: [
      'XRP Ledgerは2012年に稼働を始めた。XRPはその台帳で手数料や価値移転に使うネイティブ資産。',
      'サーバーが信頼するバリデーターの投票を参照して台帳を確定する。組み込みの分散型取引機能と発行トークンを備える。',
      '発足時に1,000億XRPが作られ、追加発行は行われない。取引手数料のXRPは焼却され、エスクローの解放は流通の構成を変え得る。',
      '少額の取引費用と短い台帳確定時間が特徴。保有集中、取引相手の発行資産の信用、取引所の流動性は別に検討する必要がある。',
    ],
    en: [
      'The XRP Ledger began operating in 2012. XRP is its native asset for fees and transferring value.',
      'Servers use votes from trusted validators to finalize the ledger. The protocol supports issued assets and an integrated decentralized exchange.',
      'The initial supply of 100 billion XRP was created at launch. Fees are burned, while escrow releases can change how much is available to circulate.',
      'Low transaction fees and short settlement times are features. Concentrated holdings, issuer credit risk and venue liquidity remain relevant.',
    ],
  },
  ADA: {
    source: 'https://docs.cardano.org/about-cardano/learn/monetary-policy',
    ja: [
      'Cardanoは2017年に稼働を始め、段階的にステーキング、スマートコントラクト、オンチェーンの統治を導入した。',
      'Ouroboros系のプルーフ・オブ・ステークと拡張UTXOを使う。スマートコントラクトの状態は明示的な入出力に結び付く。',
      'ADAは手数料・委任・ガバナンスに使われる。上限は450億ADAで、準備金からの配分と手数料が報酬を構成する。',
      '入出力モデルは検証可能性に利点がある。アプリや市場の流動性、ステーク集中、利用するコントラクトの実装には固有のリスクがある。',
    ],
    en: [
      'Cardano launched in 2017. Staking, smart contracts and on-chain governance were introduced in successive phases.',
      'It combines Ouroboros proof of stake with an extended UTXO ledger. Smart-contract state is attached to explicit inputs and outputs.',
      'ADA pays fees and supports delegation and governance. Supply is capped at 45 billion ADA. Reserves and transaction fees fund rewards.',
      'The input-output model supports verifiable execution. Application liquidity, stake concentration and contract implementation carry risks.',
    ],
  },
  DOGE: {
    source: 'https://dogecoin.com/dogepedia/articles/history-of-dogecoin/',
    ja: [
      'Dogecoinは2013年に登場。コミュニティの寄付や少額の送金で普及した。',
      'Scryptのプルーフ・オブ・ワークを採用し、対応する採掘者はLitecoinなどとのマージマイニングで同じ計算作業を利用できる。',
      'DOGEは送金やチップに使われる。現行の新規発行は1ブロックあたり1万DOGEで、固定の総供給上限を置かない。',
      '低額の送金に使える一方、価格は話題性や市場流動性に影響される。秘密鍵や取引所での保管にもリスクがある。',
    ],
    en: [
      'Dogecoin launched in 2013 and became known for community fundraising and small transfers.',
      'It uses Scrypt proof of work. Compatible miners can reuse work through merged mining with networks including Litecoin.',
      'DOGE is used for payments and tipping. The current subsidy is 10,000 DOGE per block, with no fixed total supply cap.',
      'It can serve small transfers. Attention and market liquidity affect price. Key management and exchange custody carry separate risks.',
    ],
  },
};
