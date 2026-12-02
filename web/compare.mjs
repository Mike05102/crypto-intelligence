const NS = 'http://www.w3.org/2000/svg';
const DAY = 86400;
const colors = ['#70e9ee', '#fdc879', '#ceabff', '#64f0ae', '#ff84a6', '#83abff'];

function svg(tag, attributes = {}) {
  const result = document.createElementNS(NS, tag);
  for (const [name, value] of Object.entries(attributes)) result.setAttribute(name, value);
  return result;
}

export function compareIndices(host, symbols, history, latest, labels) {
  host.replaceChildren();
  if (!symbols.length || !latest) return;
  const first = latest - 29 * DAY;
  const series = [];
  for (const symbol of symbols) {
    if (history[symbol]?.currency !== 'USD') continue;
    const byDay = new Map(history[symbol].rows.map(row => [row.end, row.close]));
    const base = byDay.get(first);
    if (base == null) continue;
    const values = Array.from({length:30}, (_, offset) => {
      const close = byDay.get(first + offset * DAY);
      return close == null ? null : 100 * close / base;
    });
    series.push({symbol, values, color: colors[series.length % colors.length]});
  }
  const heading = document.createElement('h3');
  heading.textContent = labels.heading;
  const description = document.createElement('p');
  description.className = 'caption';
  description.textContent = series.length ? labels.note : labels.missing;
  host.append(heading, description);
  if (!series.length) return;
  const all = series.flatMap(row => row.values.filter(value => value != null));
  const low = Math.min(99, ...all);
  const high = Math.max(101, ...all);
  const x = index => 45 + index / 29 * 525;
  const y = value => 15 + (high - value) / (high - low) * 145;
  const chart = svg('svg', {viewBox:'0 0 585 183', role:'img', 'aria-label':labels.heading, class:'comparison-plot'});
  for (const value of [low, 100, high]) {
    chart.append(svg('line', {x1:45, x2:570, y1:y(value), y2:y(value), stroke:'#34465d'}));
    const label = svg('text', {x:4, y:y(value) + 4, fill:'#adc0d5', 'font-size':11});
    label.textContent = value.toFixed(1);
    chart.append(label);
  }
  const legend = document.createElement('ul');
  legend.className = 'comparison-legend';
  for (const row of series) {
    let path = '';
    let drawing = false;
    for (const [index, value] of row.values.entries()) {
      if (value == null) {
        drawing = false;
        continue;
      }
      path += (drawing ? 'L' : 'M') + x(index) + ' ' + y(value);
      drawing = true;
    }
    chart.append(svg('path', {d:path, fill:'none', stroke:row.color, 'stroke-width':2}));
    const entry = document.createElement('li');
    entry.style.color = row.color;
    const last = row.values.at(-1);
    entry.textContent = row.symbol + ' · ' + (last == null ? labels.missing : last.toFixed(2));
    legend.append(entry);
  }
  host.append(chart, legend);
}
