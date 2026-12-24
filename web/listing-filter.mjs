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
