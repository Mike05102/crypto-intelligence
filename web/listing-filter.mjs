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

if (typeof document !== 'undefined') {
  const controls = document.getElementById('listing-filter');
  const input = document.getElementById('listing-query');
  const count = document.getElementById('listing-count');
  const mode = document.getElementById('listing-mode');
  const table = document.getElementById('listing-assets');
  if (controls && input && count && table) {
    const rows = [...table.querySelectorAll('tbody tr')];
    const ja = document.documentElement.lang === 'ja';
    function filter() {
      let visible = 0;
      for (const row of rows) {
        const matches = matchesListing(input.value, (row.dataset.listingSearchText || '') + ' ' + row.textContent)
          && matchesListingMode(mode?.value || 'all', row.dataset.listingMode);
        row.hidden = !matches;
        if (matches) visible++;
      }
      count.textContent = ja ? `表示：${visible} / ${rows.length} 銘柄` : `Showing ${visible} of ${rows.length} assets`;
    }
    input.addEventListener('input', filter);
    input.addEventListener('search', filter);
    mode?.addEventListener('change', filter);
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
