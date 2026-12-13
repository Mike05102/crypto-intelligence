import {DAY, pricePlot} from './price-chart.mjs';

const colors = ['#70e9ee', '#fdc879', '#ceabff', '#64f0ae', '#ff84a6', '#83abff'];

export function compareIndices(host, symbols, histories, latest, days, indexed, labels) {
  host.replaceChildren();
  if (!symbols.length || !latest) return;
  const known = symbols.flatMap(symbol => histories[symbol]?.rows ?? []);
  if (!known.length) return;
  const start = Math.max(Math.min(...known.map(row => row.end)), latest - (days - 1) * DAY);
  const series = [];
  for (const symbol of symbols) {
    if (histories[symbol]?.currency !== 'USD') continue;
    const source = histories[symbol].rows.filter(row => row.end >= start && row.end <= latest);
    if (!source.length || (indexed && source[0].end !== start)) continue;
    const base = source[0].close;
    series.push({label:symbol, color:colors[series.length % colors.length],
      rows:source.map(row => ({end:row.end, value:indexed ? 100 * row.close / base : row.close,
        ...(indexed ? {display:labels.usd(row.close)} : {})}))});
  }
  const heading = document.createElement('h3');
  heading.textContent = labels.title;
  host.append(heading);
  if (series.length !== symbols.length || !series.length) {
    const note = document.createElement('p');
    note.className = 'caption';
    note.textContent = series.length ? labels.excluded : labels.missing;
    host.append(note);
  }
  if (!series.length) return;
  const legend = document.createElement('ul');
  legend.className = 'comparison-legend';
  for (const item of series) {
    const entry = document.createElement('li');
    entry.style.color = item.color;
    entry.textContent = item.label;
    legend.append(entry);
  }
  host.append(legend);
  pricePlot(host, series, {...labels, start, end:latest});
}
