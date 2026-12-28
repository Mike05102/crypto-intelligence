export function matchesListing(query, record) {
  const normalize = value => String(value ?? '').normalize('NFKC').toLocaleLowerCase().trim();
  const terms = normalize(query).split(/\s+/).filter(Boolean);
  const haystack = normalize(record);
  return terms.every(term => haystack.includes(term));
}

export function matchesListingMode(filter, group) {
  if (filter === 'all') return true;
  if (filter === 'book') return group === 'book_only' || group === 'both';
  return ['both', 'book_only', 'dealer_only', 'unconfirmed'].includes(filter) && filter === group;
}

// A selected operator must document the chosen mode for this exact asset.
export function matchesOperatorListingMode(filter, group) {
  return filter==='all' ? ['both','book_only','dealer_only'].includes(group) : matchesListingMode(filter,group||'unconfirmed');
}

if (typeof document !== 'undefined') {
  const controls = document.getElementById('listing-filter');
  const input = document.getElementById('listing-query');
  const count = document.getElementById('listing-count');
  const mode = document.getElementById('listing-mode');
  const operator=document.getElementById('listing-operator');
  const table = document.getElementById('listing-assets');
  if (controls && input && count && table) {
    const rows = [...table.querySelectorAll('tbody tr')];
    const ja = document.documentElement.lang === 'ja';
    function filter() {
      let visible = 0;
      for (const row of rows) {
        const selected=operator?.value||'';
        const evidence=[...row.querySelectorAll('details[data-listing-operators] li[data-listing-operator-id]')].find(item=>item.dataset.listingOperatorId===selected);
        const category=evidence?.dataset.listingOperatorMode||'unconfirmed';
        const previous=row.querySelector('[data-selected-listing-evidence]');if(!selected)previous?.remove();
        const record=(row.dataset.listingSearchText||'')+(selected?'':' '+row.textContent);
        const matches=matchesListing(input.value,record)&&(selected?matchesOperatorListingMode(mode?.value||'all',category):matchesListingMode(mode?.value||'all',row.dataset.listingMode));
        row.hidden = !matches;
        let selectedEvidence=row.querySelector('[data-selected-listing-evidence]');
        if(selected&&matches){
          if(!selectedEvidence){selectedEvidence=document.createElement('div');selectedEvidence.dataset.selectedListingEvidence='';row.cells[2].prepend(selectedEvidence);}
          const lead=document.createElement('strong');lead.textContent=ja?'選択業者の資料：':'Selected operator evidence: ';
          selectedEvidence.replaceChildren(lead);
          if(evidence){const list=document.createElement('ul');list.append(evidence.cloneNode(true));selectedEvidence.append(list);}
          else selectedEvidence.append(document.createTextNode(ja?'現物方式の資料未確認':'Spot-mode evidence not collected'));
          selectedEvidence.dataset.mode=category;selectedEvidence.hidden=false;
        }else if(selectedEvidence){selectedEvidence.remove();}
        if (matches) visible++;
      }
      const venue=operator?.value?operator.options[operator.selectedIndex].text:'',prefix=venue?venue+' · ':'';
      count.textContent = prefix+(ja ? `表示：${visible} / ${rows.length} 銘柄` : `Showing ${visible} of ${rows.length} assets`);
      const label=controls.querySelector('label[for="listing-query"]');
      if(label)label.textContent=venue?(ja?'銘柄名・ティッカーで絞り込む':'Filter by asset name or ticker'):(ja?'銘柄名・ティッカー・業者名で絞り込む':'Filter by asset name, ticker or operator');
      input.placeholder=venue?(ja?'例：ビットコイン、BTC':'e.g. Bitcoin, BTC'):(ja?'例：ビットコイン、BTC、Coincheck':'e.g. Bitcoin, BTC, Coincheck');
    }
    input.addEventListener('input', filter);
    input.addEventListener('search', filter);
    mode?.addEventListener('change', filter);
    operator?.addEventListener('change', filter);
    controls.hidden = false;
    filter();
  }
}

export function matchingOperators(evidence, selected, mode) {
  const symbols = [...new Set(selected.filter(Boolean))];
  if (symbols.length < 2) return [];
  return evidence.filter(operator => symbols.every(symbol => {
    const asset = operator.assets[symbol] || {};
    return mode === 'book' ? !!asset.order_book?.length : Object.values(asset).some(urls => urls.length);
  }));
}

// Exact selected-symbol coverage using the same source-linked evidence.
export function selectedCoveragePlan(evidence,selected,mode) {
  const symbols=[...new Set(selected.filter(Boolean))];
  if(symbols.length<2||!['book','all'].includes(mode))return null;
  const rows=evidence.flatMap(operator=>{
    const assets={};
    for(const symbol of symbols){
      const modes=operator.assets[symbol]||{};
      const urls=mode==='book'?(modes.order_book||[]):[...new Set(Object.values(modes).flat())].sort();
      if(urls.length)assets[symbol]=urls;
    }
    return Object.keys(assets).length?[{id:operator.id,name:operator.name,assets}]:[];
  });
  const counts=Object.fromEntries(symbols.map(s=>[s,rows.filter(row=>Object.hasOwn(row.assets,s)).length]));
  const complete=rows.filter(row=>Object.keys(row.assets).length===symbols.length).length;
  const pairs=[];
  if(!complete)for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
    if(symbols.every(s=>Object.hasOwn(rows[i].assets,s)||Object.hasOwn(rows[j].assets,s)))pairs.push([rows[i],rows[j]]);
  }
  return {symbols,counts,complete,pair_count:pairs.length,examples:pairs.slice(0,3),missing:symbols.filter(s=>!counts[s])};
}

function renderSelectionPlan(host,plan,ja){
  if(!host)return;
  const node=(tag,text='')=>{const el=document.createElement(tag);el.textContent=text;return el;};
  host.replaceChildren();
  if(!plan){host.append(node('p',ja?'異なる2銘柄以上を選択してください。':'Choose at least two distinct assets.'));return;}
  const stats=node('p',(ja?'各銘柄の資料数：':'Documented operators per asset: ')+Object.entries(plan.counts).map(([s,n])=>s+' '+n+(ja?'社':' operators')).join(' · '));
  stats.dataset.selectionCoverage=String(plan.symbols.length);stats.dataset.complete=String(plan.complete);stats.dataset.pairs=String(plan.pair_count);host.append(stats);
  if(plan.complete)host.append(node('p',ja?'1社で全銘柄を確認できるため、2社の組合せ探索は不要です。':'A single operator covers the selection in the evidence; pair search is unnecessary.'));
  else{
    host.append(node('p',(ja?'1社で揃う資料なし。2社の組合せで全銘柄を確認：':'No complete single operator in evidence. Complete two-operator combinations: ')+plan.pair_count+(ja?'組。':'.')));
    if(plan.missing.length)host.append(node('p',(ja?'この方式で資料を確認できない銘柄：':'Assets with no evidence in this mode: ')+plan.missing.join(' / ')));
    if(plan.examples.length){
      const list=node('ul');
      for(const pair of plan.examples){
        const item=node('li'),details=node('details'),content=node('ul');
        details.append(node('summary',pair.map(row=>row.name).join(' ＋ ')));
        for(const row of pair)for(const [symbol,urls] of Object.entries(row.assets)){
          const li=node('li',row.name+' · '+symbol+' · ');
          urls.forEach((url,i)=>{if(i)li.append(' · ');const a=node('a',(ja?'公式資料':'Official evidence')+' '+(i+1));a.href=url;li.append(a);});
          content.append(li);
        }
        details.append(content);item.append(details);list.append(item);
      }
      host.append(list);
    }
  }
  const note=node('p',ja?'例は業者名順で最大3組。銘柄記号・個人口座・選択した現物方式の資料のみ。未確認は取引不可を意味せず、口座開設・取引を推奨しません。':'Up to three examples in operator-name order. Evidence is limited to the selected ticker symbols, individual accounts and spot mode. Missing evidence does not mean unavailable trading. No account or trading recommendations.');
  note.className='market-meta';host.append(note);
}

if (typeof document !== 'undefined') {
  const section = document.getElementById('listing-compare');
  const controls = document.getElementById('listing-compare-controls');
  if (section && controls) {
    const evidence = JSON.parse(section.dataset.evidence);
    const selects = [0,1,2].map(index => document.getElementById('listing-compare-'+index));
    const mode = document.getElementById('listing-compare-mode');
    const count = document.getElementById('listing-compare-count');
    const results = document.getElementById('listing-compare-results');
    const ja = document.documentElement.lang === 'ja';
    function compare() {
      const symbols = [...new Set(selects.map(select => select.value).filter(Boolean))];
      const matches = matchingOperators(evidence, symbols, mode.value);
      renderSelectionPlan(document.getElementById('listing-selection-plan-result'),selectedCoveragePlan(evidence,symbols,mode.value),ja);
      count.textContent = symbols.length < 2
        ? (ja ? '異なる銘柄を2つ以上選択してください。' : 'Choose at least two different assets.')
        : (ja ? symbols.join(' / ') + 'すべての資料を確認：' + matches.length + '業者'
          : 'Documented for all of ' + symbols.join(' / ') + ': ' + matches.length + ' operators');
      results.replaceChildren();
      if (symbols.length < 2) return;
      if (!matches.length) {
        const empty = document.createElement('li');
        empty.textContent = ja ? '該当資料なし' : 'No matching evidence';
        results.append(empty);
      }
      for (const operator of matches) {
        const item = document.createElement('li');
        const name = document.createElement('strong');
        name.textContent = operator.name;
        const proof = document.createElement('details');
        const summary = document.createElement('summary');
        summary.append(name);
        proof.append(summary);
        const details = document.createElement('ul');
        for (const symbol of symbols) {
          const row = document.createElement('li');
          const modes = operator.assets[symbol];
          const labels = ja ? {order_book:'板取引',dealer:'販売所',brokered_dealer:'仲介'}
            : {order_book:'Order book',dealer:'Dealer',brokered_dealer:'Brokered dealer'};
          row.append(symbol + ' · ' + (mode.value === 'book' ? labels.order_book
            : Object.keys(labels).filter(key => modes[key]?.length).map(key => labels[key]).join(' / ')) + ' · ');
          const urls = [...new Set(mode.value === 'book' ? modes.order_book : Object.values(modes).flat())].sort();
          urls.forEach((url,index) => {
            if (index) row.append(' · ');
            const link = document.createElement('a');
            link.href = url;
            link.textContent = (ja ? '公式資料' : 'Official evidence') + ' ' + (index+1);
            row.append(link);
          });
          details.append(row);
        }
        proof.append(details);
        item.append(proof);
        results.append(item);
      }
    }
    [...selects, mode].forEach(select => select.addEventListener('change', compare));
    controls.hidden = false;
    compare();
  }
}

// The same documented spot sets used to generate the static comparison.
export function operatorCoveragePair(evidence,first,second,mode) {
  if(first===second||!['book','all'].includes(mode))return null;
  const rows=new Map(evidence.map(row=>[row.id,{name:row.name,symbols:new Set(Object.entries(row.assets).filter(([,modes])=>mode==='book'?!!modes.order_book?.length:Object.values(modes).some(urls=>urls.length)).map(([symbol])=>symbol))}]));
  if(!rows.has(first)||!rows.has(second))return null;
  const a=rows.get(first),b=rows.get(second),x=a.symbols,y=b.symbols;
  const combined=new Set([...x,...y]),universe=new Set([...rows.values()].flatMap(row=>[...row.symbols]));
  const additional=[...y].filter(symbol=>!x.has(symbol)).sort(),common=[...y].filter(symbol=>x.has(symbol)).sort();
  return {mode,first,second,first_name:a.name,second_name:b.name,first_count:x.size,second_count:y.size,eligible:universe.size,combined:combined.size,shared:common.length,extra:additional.length,additional,common};
}

if(typeof document!=='undefined'){
  const section=document.getElementById('listing-breadth'),controls=document.getElementById('listing-breadth-controls'),compare=document.getElementById('listing-compare');
  if(section&&controls&&compare){
    const evidence=JSON.parse(compare.dataset.evidence),first=document.getElementById('listing-breadth-first'),second=document.getElementById('listing-breadth-second'),mode=document.getElementById('listing-breadth-mode'),host=document.getElementById('listing-breadth-result');
    const ja=document.documentElement.lang==='ja',base=ja?'/':'/en/';
    const node=(tag,text='')=>{const el=document.createElement(tag);el.textContent=String(text);return el;};
    function render(){
      for(const attribute of [...host.attributes])if(attribute.name.startsWith('data-breadth-'))host.removeAttribute(attribute.name);
      const sample=operatorCoveragePair(evidence,first.value,second.value,mode.value);
      if(!sample){const p=node('p',ja?'異なる2社を選択してください。':'Choose two different operators.');p.setAttribute('role','status');host.replaceChildren(p);return;}
      for(const key of ['mode','first','second','first_count','second_count','eligible','combined','shared','extra'])host.setAttribute('data-breadth-'+key.replaceAll('_','-'),sample[key]);
      const caption=node('p',sample.first_name+' ＋ '+sample.second_name+' · '+(ja?sample.eligible+'銘柄の比較対象中':'Out of '+sample.eligible+' documented tickers'));caption.setAttribute('role','status');caption.setAttribute('aria-live','polite');
      const stats=node('dl');stats.className='listing-breadth-stats';
      for(const [label,value] of [[ja?'1社目の確認数':'First operator',sample.first_count],[ja?'2社目の確認数':'Second operator',sample.second_count],[ja?'重複を除く合計':'Distinct combined',sample.combined],[ja?'両社共通':'Shared',sample.shared],[ja?'2社目のみ':'Only at second in evidence',sample.extra]]){const group=node('div');group.append(node('dt',label),node('dd',value));stats.append(group);}
      function assets(key,label,rows){
        const details=node('details');details.setAttribute('data-breadth-assets',key);details.append(node('summary',label+' ('+rows.length+')'));
        const list=node('p');if(!rows.length)list.textContent=ja?'該当資料なし':'No matching evidence';
        rows.forEach((symbol,i)=>{if(i)list.append(' ');const a=node('a',symbol);a.href=base+'assets/'+encodeURIComponent(symbol.toLowerCase())+'/#spot-access';a.setAttribute('data-breadth-symbol',symbol);list.append(a);});
        details.append(list);return details;
      }
      host.replaceChildren(caption,stats,assets('additional',ja?'2社目のみの確認銘柄':'Assets documented at the second only',sample.additional),assets('common',ja?'両社に資料がある銘柄':'Assets documented at both',sample.common));
    }
    [first,second,mode].forEach(select=>select.addEventListener('change',render));controls.hidden=false;render();
  }
}
