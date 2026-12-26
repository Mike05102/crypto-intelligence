export function matchesDrawdown(query, name) {
  const normalize = value => String(value ?? '').normalize('NFKC').toLocaleLowerCase().trim();
  return normalize(query).split(/\s+/).filter(Boolean).every(term=>normalize(name).includes(term));
}

if (typeof document !== 'undefined') for (const kind of ['drawdown','market-comovement','activity-price','return-windows','volatility']) {
  const filter = document.getElementById(kind+'-filter');
  const input = document.getElementById(kind+'-query');
  const count = document.getElementById(kind+'-count');
  const table = document.getElementById(kind+'-table');
  if (filter && input && count && table) {
    const rows = [...table.querySelectorAll('tbody tr')];
    const ja = document.documentElement.lang === 'ja';
    function update() {
      let shown = 0;
      for (const row of rows) {
        row.hidden = !matchesDrawdown(input.value,row.getAttribute('data-'+kind+'-name'));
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
