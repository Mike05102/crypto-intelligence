export function matchesDrawdown(query, name) {
  const normalize = value => String(value ?? '').normalize('NFKC').toLocaleLowerCase().trim();
  return normalize(query).split(/\s+/).filter(Boolean).every(term=>normalize(name).includes(term));
}

if (typeof document !== 'undefined') {
  const filter = document.getElementById('drawdown-filter');
  const input = document.getElementById('drawdown-query');
  const count = document.getElementById('drawdown-count');
  const table = document.getElementById('drawdown-table');
  if (filter && input && count && table) {
    const rows = [...table.querySelectorAll('tbody tr')];
    const ja = document.documentElement.lang === 'ja';
    function update() {
      let shown = 0;
      for (const row of rows) {
        row.hidden = !matchesDrawdown(input.value,row.dataset.drawdownName);
        if (!row.hidden) shown++;
      }
      count.textContent = ja ? shown+' / '+rows.length+' 銘柄' : shown+' of '+rows.length+' assets';
    }
    input.addEventListener('input',update);
    input.addEventListener('search',update);
    filter.hidden = false;
    update();
  }
}
