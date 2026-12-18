import {addCompanion} from './portrait-companions.mjs';
import {GAINER_PORTRAIT_SIZES, gainerPortraitSrcset} from './market-gainers.mjs';

export function portraitRenderer(node, t) {
    const portraits = {
      BTC: ['btc.webp', 0, t('時計仕掛けの探検家と黄金の獅子', 'Clockwork explorer and golden lion')],
      ETH: ['eth.webp', 1, t('水晶の学者と紫水晶の竜', 'Crystal scholar and amethyst dragon')],
      SOL: ['sol.webp', 2, t('飛行レーサーと光速の隼', 'Flight racer and lightspeed falcon')],
      XRP: ['xrp.webp', 0, t('白銀の橋を持つ案内人と折り鶴', 'Silver bridge keeper and origami crane')],
      ADA: ['ada.webp', 1, t('天球儀を持つ技師と知恵のフクロウ', 'Astrolabe engineer and wise owl')],
      DOGE: ['doge.webp', 2, t('紫の飛行服を着た案内人と柴犬', 'Purple flight suit and Shiba Inu')],
      LTC: ['ltc.webp', 0, t('銀の配達員と雪ウサギ', 'Silver courier and snow hare')],
      LINK: ['link.webp', 1, t('オラクル技師と青いオオカミ', 'Oracle engineer and blue wolf')],
      AVAX: ['avax.webp', 2, t('雪山の地図職人とユキヒョウ', 'Mountain cartographer and snow leopard')],
      POL: ['pol.webp', null, t('軌道探査員と宝石ガメ', 'Orbital explorer and gem tortoise')],
      RENDER: ['render.webp', null, t('映像監督と水晶クジャク', 'Art director and crystal peacock')],
      SKY: ['sky.webp', null, t('整備士と真鍮のムササビ', 'Engineer and brass flying squirrel')],
      KAIA: ['kaia.webp', null, t('航海士と水の麒麟', 'Navigator and water qilin')],
      ATOM: ['atom.webp', null, t('旅する天文学者と星のレッサーパンダ', 'Traveling astronomer and stellar red panda')],
      DOT: ['dot.webp', null, t('中継を指揮する導師と七色の蝶', 'Relay conductor and iridescent butterfly')],
      SUI: ['sui.webp', null, t('水路の技師と水晶のアホロートル', 'Waterway engineer and crystal axolotl')],
      XTZ: ['xtz.webp', null, t('仕立て職人と回路角のヒツジ', 'Tailor and circuit-horned ram')],
      ALGO: ['algo.webp', null, t('幾何学者と折り紙の雪フクロウ', 'Geometer and origami snow owl')],
      NEAR: ['near.webp', null, t('道案内人と黄金のセンザンコウ', 'Wayfinder and golden pangolin')],
      HBAR: ['hbar.webp', null, t('評議会の案内役と斑点のジェネット', 'Council steward and spotted genet')],
      FIL: ['fil.webp', null, t('記録保管士と装甲アルマジロ', 'Archivist and armored armadillo')],
      APT: ['apt.webp', null, t('資料司書と真紅のハチドリ', 'Resource librarian and crimson hummingbird')],
      ARB: ['arb.webp', null, t('橋の設計士と白いヤギ', 'Bridge architect and white mountain goat')],
      OP: ['op.webp', null, t('公共基盤の技師と赤いパフィン', 'Public-goods engineer and red puffin')],
      XLM: ['xlm.webp', null, t('星間配達人と銀のアマツバメ', 'Interstellar courier and silver swift')],
      TRX: ['trx.webp', null, t('通信管制員と黄金のチーター', 'Network dispatcher and golden cheetah')],
      BNB: ['bnb.webp', null, t('整備士と真鍮色のラーテル', 'Mechanic and brass honey badger')],
      ETC: ['etc.webp', null, t('記録の守り手と緑のイグアナ', 'Continuity keeper and green iguana')],
      TON: ['ton.webp', null, t('シャードの航海士と氷のイッカク', 'Shard navigator and icy narwhal')],
      BCH: ['bch.webp', null, t('決済商人とアマガエル', 'Payments merchant and tree frog')],
      ASTR: ['astr.webp', null, t('星の舞台役者と黒テン', 'Star-stage performer and dark stoat')],
      BERA: ['bera.webp', null, t('流動性の巡視員と小さなクロクマ', 'Liquidity ranger and black bear cub')],
      GRT: ['grt.webp', null, t('索引の司書と宝石グモ', 'Index librarian and jewel spider')],
      IMX: ['imx.webp', null, t('甲冑の彫刻家と金属のカブトムシ', 'Armor sculptor and metal beetle')],
      FET: ['fet.webp', null, t('分散エージェントの技師とミーアキャット', 'Agent engineer and meerkat')],
      NIGHT: ['night.webp', null, t('天文台の観測員と月光のガ', 'Observatory keeper and moon moth')],
      GALA: ['gala.webp', null, t('遊技場の設計士とカワウソ', 'Arcade architect and otter')],
      MASK: ['mask.webp', null, t('仮面の配達人とカササギ', 'Masked courier and magpie')],
      MNT: ['mnt.webp', null, t('積層の技師とフェネック', 'Layered-systems engineer and fennec')],
      PEPE: ['pepe.webp', null, t('絵具の職人とカエル', 'Paint artisan and frog')],
      APE: ['ape.webp', null, t('ギャラリーの学芸員とオマキザル', 'Gallery curator and capuchin')],
      AXS: ['axs.webp', null, t('飛行士と金色のグリフォン', 'Aviator and golden griffin')],
      BAT: ['bat.webp', null, t('グラフィックデザイナーと桃色のコウモリ', 'Graphic designer and peach bat')],
      CHZ: ['chz.webp', null, t('審判とヤツガシラ', 'Referee and hoopoe')],
      CYBER: ['cyber.webp', null, t('記者と機械仕掛けのカワセミ', 'Reporter and mechanical kingfisher')],
      ENJ: ['enj.webp', null, t('鍛冶師と黒曜石のアンキロサウルス', 'Blacksmith and obsidian ankylosaur')],
      JASMY: ['jasmy.webp', null, t('同意を守る鍵職人とガラスのサンショウウオ', 'Consent locksmith and glass salamander')],
      LPT: ['lpt.webp', null, t('配信技師と冠羽のコトドリ', 'Broadcast engineer and crowned lyrebird')],
      MANA: ['mana.webp', null, t('テラリウム設計士と宝石のシャコ', 'Terrarium architect and jewel mantis shrimp')],
      NEO: ['neo.webp', null, t('公文書の司書と翡翠のスイギュウ', 'Civic archivist and jade water buffalo')],
      OKB: ['okb.webp', null, t('台帳修復士と銀のクロテン', 'Ledger conservator and silver sable')],
      ONT: ['ont.webp', null, t('本人認証の地図職人と透き通る蝶', 'Identity cartographer and glasswing butterfly')],
      SAND: ['sand.webp', null, t('粘土の造形師とトビネズミ', 'Clay sculptor and desert jerboa')],
      SEI: ['sei.webp', null, t('潜水調査員と真紅のオニイトマキエイ', 'Diver and crimson manta ray')],
      SHIB: ['shib.webp', null, t('竹の曲芸師と柴犬', 'Bamboo acrobat and Shiba Inu')],
      TAO: ['tao.webp', null, t('学習装置の技師と銅細工のカモノハシ', 'Learning instrument builder and copper platypus')],
      THETA: ['theta.webp', null, t('映写技師と紫のスズメガ', 'Projectionist and violet hummingbird hawkmoth')],
      TRUMP: ['trump.webp', null, t('祭礼の鐘職人とオオツノヒツジ', 'Ceremonial bellmaker and bighorn sheep')],
      XDC: ['xdc.webp', null, t('航海装置の技師とカンムリワシ', 'Maritime instrument designer and crested eagle')],
      CC: ['cc.webp', null, t('同期時計の技師とジャッカル', 'Clock synchronization engineer and jackal')],
      FLR: ['flr.webp', null, t('電波観測員と発光するホタルの幼虫', 'Signal observer and luminous glowworm')],
      BSV: ['bsv.webp', null, t('巻物の記録係とオオアリクイ', 'Scroll archivist and giant anteater')],
      QTUM: ['qtum.webp', null, t('幾何学の設計士とアジサシ', 'Geometric architect and tern')],
      GMT: ['gmt.webp', null, t('ランナーとガゼル', 'Runner and gazelle')],
      GRAM: ['gram.webp', null, t('決済地図の調査員と透き通るコウイカ', 'Payments cartographer and glass cuttlefish')],
      NAC: ['nac.webp', null, t('宿泊施設の設計士とカモシカ', 'Hotel grounds architect and Japanese serow')],
      WBTC: ['wbtc.webp', null, t('金庫の点検官と銅のアルマジロ', 'Vault inspector and copper armadillo')],
      FPL: ['fpl.webp', null, t('織物職人と霜色のカイコガ', 'Textile artisan and frost-colored moth')],
      BRIL: ['bril.webp', null, t('ゲーム照明技師と模様入りのヤモリ', 'Game lighting designer and marbled gecko')],
      FNCT: ['fnct.webp', null, t('コミュニティの案内役とプレーリードッグ', 'Community host and prairie dog')],
      IOTX: ['iotx.webp', null, t('センサー技師とグリーンアノール', 'Sensor mechanic and green anole')],
      JOC: ['joc.webp', null, t('公共設計の技師とタヌキ', 'Civic engineer and tanuki')],
      IOST: ['iost.webp', null, t('ネットワークの進行係とヘビクイワシ', 'Network scheduler and secretary bird')],
      MONA: ['mona.webp', null, t('書店の挿絵画家と三毛猫', 'Bookshop illustrator and calico bobtail')],
      OAS: ['oas.webp', null, t('ゲーム世界の庭師と苔を背負うカピバラ', 'Game world gardener and moss-backed capybara')],
      NIDT: ['nidt.webp', null, t('舞台技師とオーストラリアガマグチヨタカ', 'Concert technician and tawny frogmouth')],
      A: ['a.webp', null, t('資源配分の調査員とハチクイ', 'Resource allocation researcher and bee-eater')],
      BOBA: ['boba.webp', null, t('中継便の操縦士と翼のあるフェネック', 'Relay pilot and winged fennec')],
      BORA: ['bora.webp', null, t('ゲーム小道具の職人とナキウサギ', 'Game prop artisan and pika')],
      COT: ['cot.webp', null, t('衣装仕立て師とベニエボシクマゲラ', 'Costume tailor and scarlet-headed woodpecker')],
      EFI: ['efi.webp', null, t('デジタル記念品の学芸員とハナカマキリ', 'Digital memorabilia curator and orchid mantis')],
      'BCC': ['bcc.webp', null, t('旧ティッカーの記録係とノウサギ', 'Legacy-ticker archivist and grass hare')],
      'CICC': ['cicc.webp', null, t('電子取引の配達員とセーブルアンテロープ', 'Trade courier and sable antelope')],
      'CRTS': ['crts.webp', null, t('投票の進行役とオオハシ', 'Poll host and turquoise toucan')],
      'DAI': ['dai.webp', null, t('担保の保管官と真珠色の海馬', 'Collateral conservator and pearl hippocamp')],
      'DEP': ['dep.webp', null, t('ゲーム報酬の伝令と羽飾りのオセロット', 'Game rewards messenger and feathered ocelot')],
      'ELF': ['elf.webp', null, t('台帳の道具職人と霧ガラスの竜', 'Ledger toolmaker and glass wyrm')],
      'FCR': ['fcr.webp', null, t('沖縄のサッカー指導員とヤンバルクイナ', 'Football scout and Okinawan rail')],
      'FSCC': ['fscc.webp', null, t('帳簿係と七宝のアメリカオシ', 'Bookkeeper and enameled wood duck')],
      'FTT': ['ftt.webp', null, t('台帳の保管官と古い冠のメガネフクロウ', 'Ledger conservator and spectacled owl')],
      'GIGGLE': ['giggle.webp', null, t('奨学活動の案内役とタマリン', 'Scholarship mentor and tamarin')],
      'JMY': ['jmy.webp', null, t('ティッカーの記録係とヤドクガエル', 'Ticker archivist and dart frog')],
      'KLAY': ['klay.webp', null, t('旧チェーンの地図職人とキバノロ', 'Legacy-chain cartographer and water deer')],
      'L-BTC': ['l-btc.webp', null, t('サイドチェーンの連結係とシュモクザメ', 'Sidechain switch tender and hammerhead shark')],
      'LSK': ['lsk.webp', null, t('ロールアップの移行技師とシロガシラトビ', 'Rollup migrator and whistling kite')],
      'MATIC': ['matic.webp', null, t('旧ネットワークの設計士とツノトカゲ', 'Legacy-network architect and horned lizard')],
      'MEME': ['meme.webp', null, t('ネット文化の収集家とヘラオヤモリ', 'Internet anthology collector and leaf-tailed gecko')],
      'MKR': ['mkr.webp', null, t('準備資産の審議役とヒクイドリ', 'Reserve governance arbiter and cassowary')],
      'NCXC': ['ncxc.webp', null, t('工業センサーの技師とチンチラ', 'Industrial sensor technician and chinchilla')],
      'NEIRO': ['neiro.webp', null, t('保護施設の世話係と立ち耳の保護犬', 'Shelter worker and rescue dog')],
      'OMG': ['omg.webp', null, t('ブリッジの設計士と灰色のツル', 'Bridge designer and gray crane')],
      'OSHI': ['oshi.webp', null, t('ファンイベントの企画係とコザクラインコ', 'Fan-event organizer and peach-faced lovebird')],
      'PLT': ['plt.webp', null, t('ゲームの画材職人と熱帯のカエル', 'Game artist and tropical frog')],
      'RNDR': ['rndr.webp', null, t('照明監督とあかね色のハヤブサ', 'Set-lighting director and ember-colored peregrine')],
      'SKEB': ['skeb.webp', null, t('イラスト依頼の調整係とミーアキャット', 'Illustration commission coordinator and meerkat')],
      'SNPT': ['snpt.webp', null, t('街歩きの撮影係とアライグマ', 'Neighborhood photographer and raccoon')],
      'SVL': ['svl.webp', null, t('お祭りの照明技師とハチドリ', 'Stage-lighting technician and hummingbird')],
      'TRB': ['trb.webp', null, t('データ観測員とシャチ', 'Data oracle observer and orca')],
      'UPC': ['upc.webp', null, t('決済端末の担当者とアオサギ', 'Payment checkpoint operator and heron')],
      'WILD': ['wild.webp', null, t('仮想都市の設計士とオオヤマネコ', 'Virtual-city architect and knotted-fur lynx')],
      'XCP': ['xcp.webp', null, t('資産の記録係と角のあるリンサン', 'Asset inscription scribe and horned linsang')],
      'XEM': ['xem.webp', null, t('台帳の修復士と橙銀のオオカミ', 'Historical archivist and silver-orange wolf')],
      'XYM': ['xym.webp', null, t('署名の司書と青緑のウーパールーパー', 'Signing librarian and turquoise axolotl')],
      'ZAIF': ['zaif.webp', null, t('トークンの保管係とフクロウ顔のサル', 'Token curator and owl-faced monkey')],
      'ZPG': ['zpg.webp', null, t('金の品位鑑定士と金色のアイベックス', 'Gold assayer and golden ibex')],
      'ZPGAG': ['zpgag.webp', null, t('銀の分析技師と銀色のキツネ', 'Silver assay specialist and silver fox')],
      'ZPGPT': ['zpgpt.webp', null, t('プラチナの計測技師と白いリャマ', 'Platinum metrologist and pale llama')],
      'SHX': ['shx.webp', null, t('決済の配達員とカンムリバト', 'Payments courier and crowned pigeon')],
      ZIL: ['zil.webp', null, t('結晶研究者とエリマキトカゲ', 'Crystal researcher and frilled lizard')],
    };
  return function makePortrait(symbol, loading = 'lazy', compact = false) {
    if (!Object.hasOwn(portraits, symbol)) return null;
    const [file, panel, caption] = portraits[symbol];
    const portrait = node('figure', null, 'asset-portrait');
    const art = node('img');
    art.alt = caption;
    art.loading = loading;
    art.decoding = 'async';
    const individual = panel === null;
    art.width = 512;
    art.height = individual ? 512 : 1024;
    portrait.classList.toggle('asset-portrait-single', individual);
    portrait.dataset.character = symbol;
    art.addEventListener('error', () => {
      if (art.hasAttribute('srcset')) {
        art.removeAttribute('srcset');
        return;
      }
      if (individual || art.dataset.fallback) return;
      art.dataset.fallback = 'true';
      const sheet = ['BTC', 'ETH', 'SOL'].includes(symbol) ? 'asset-trio.webp'
        : ['XRP', 'ADA', 'DOGE'].includes(symbol) ? 'asset-trio-2.webp' : 'asset-trio-3.webp';
      portrait.style.setProperty('--fallback-offset', (-100 * panel / 3) + '%');
      art.src = new URL('./art/' + sheet, import.meta.url);
    });
    portrait.append(art);
    addCompanion(portrait, symbol);
    if (compact) {
      art.fetchPriority = loading === 'eager' ? 'high' : 'auto';
      art.sizes = GAINER_PORTRAIT_SIZES;
      art.srcset = gainerPortraitSrcset(file);
    }
    art.src = new URL('./art/' + file, import.meta.url);
    const card = node('div', null, 'asset-portrait-card');
    card.append(portrait);
    return card;
  };
}
