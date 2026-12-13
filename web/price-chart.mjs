const NS = 'http://www.w3.org/2000/svg';
export const DAY = 86400;

function svg(tag, attributes) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

export function pricePlot(host, series, options) {
  const bounds = {left: 9, right: 267, top: 14, bottom: options.compact ? 73 : 148};
  const rows = series.flatMap(item => item.rows);
  if (!rows.length) return;
  const end = options.end ?? Math.max(...rows.map(row => row.end));
  const start = options.start ?? Math.min(...rows.map(row => row.end));
  const time = value => bounds.left + (value - start) / Math.max(options.minimumSpan ?? DAY, end - start) * (bounds.right - bounds.left);
  const references = options.references ?? [];
  const values = [...rows.map(row => row.value), ...references.map(row => row.value)];
  const min = options.bars ? options.signed ? Math.min(0, ...values) : 0 : Math.min(...values);
  const max = options.bars && options.signed ? Math.max(0, ...values) : Math.max(...values);
  const pad = (max - min) * .09 || Math.max(Math.abs(max) * .005, .000001);
  const low = options.signed ? min - pad : options.bars ? 0 : Math.max(0, min - pad);
  const lower = options.domain?.[0] ?? low;
  const high = options.domain?.[1] ?? max + pad;
  const price = value => bounds.bottom - (value - lower) / (high - lower) * (bounds.bottom - bounds.top);
  const chart = svg('svg', {viewBox:options.compact ? '0 0 360 102' : '0 0 360 181', class:'price-plot', role:'group',
    'aria-label':options.title + ' · ' + options.unit, tabindex:0});
  const ticks = options.compact ? 2 : 4;
  for (let index = 0; index <= ticks; index++) {
    const value = lower + (high - lower) * index / ticks;
    const y = price(value);
    chart.append(svg('line', {x1:bounds.left, x2:bounds.right, y1:y, y2:y, class:'price-grid'}));
    const label = svg('text', {x:bounds.right + 7, y:y + 3, class:'price-tick'});
    label.textContent = options.axis(value);
    chart.append(label);
  }
  for (const index of (start === end ? [0] : [0, 1, 2, 3])) {
    const stamp = start + (end - start) * index / 3;
    const label = svg('text', {x:time(stamp), y:bounds.bottom + 19, class:'price-tick',
      'text-anchor':index === 0 ? 'start' : index === 3 ? 'end' : 'middle'});
    label.textContent = options.day(stamp);
    chart.append(label);
  }
  for (const item of references) {
    const y = price(item.value);
    chart.append(svg('line', {x1:bounds.left, x2:bounds.right, y1:y, y2:y, class:'plot-threshold'}));
  }
  for (const item of series) {
    if (item.bars ?? options.bars) {
      const width = Math.max(1, (bounds.right - bounds.left) / Math.max(1, (end - start) / (options.barInterval ?? DAY) + 1) * .65);
      for (const row of item.rows) chart.append(svg('rect', {x:time(row.end) - width / 2,
        y:Math.min(price(0), price(row.value)), width, height:Math.abs(price(0) - price(row.value)), fill:item.color}));
      continue;
    }
    let last = null;
    let path = '';
    for (const row of item.rows) {
      const fresh = last === null || (row.breakBefore ?? row.end - last > DAY);
      path += (fresh ? 'M' : 'L') + time(row.end) + ' ' + price(row.value) + ' ';
      if (fresh) chart.append(svg('circle', {cx:time(row.end), cy:price(row.value), r:1.75, fill:item.color}));
      last = row.end;
    }
    chart.append(svg('path', {d:path, fill:'none', stroke:item.color, 'stroke-width':2.15,
      'stroke-linecap':'round', 'stroke-linejoin':'round'}));
  }
  const cursor = svg('line', {class:'price-cursor', y1:bounds.top, y2:bounds.bottom});
  chart.append(cursor);
  for (const point of options.detections ?? []) {
    if (point.end < start || point.end > end) continue;
    const mark = svg('circle', {cx:time(point.end), cy:price(point.value), r:5.3, class:'plot-detection'});
    const title = svg('title', {});
    title.textContent = point.label;
    mark.append(title);
    chart.append(mark);
  }
  const markers = series.map(item => svg('circle', {r:3.6, fill:item.color, class:'price-marker'}));
  chart.append(...markers);
  const readout = document.createElement('output');
  readout.setAttribute('aria-live', 'polite');
  readout.className = 'price-readout';
  const times = [...new Set(rows.map(row => row.end))].sort((a, b) => a - b);
  let selected = times.length - 1;
  function select(index) {
    selected = Math.min(times.length - 1, Math.max(0, index));
    const stamp = times[selected];
    cursor.setAttribute('x1', time(stamp));
    cursor.setAttribute('x2', time(stamp));
    const readings = series.flatMap((item, index) => {
      const row = item.rows.find(candidate => candidate.end === stamp);
      const marker = markers[index];
      marker.style.display = row ? '' : 'none';
      if (!row) return [];
      marker.setAttribute('cx', time(stamp));
      marker.setAttribute('cy', price(row.value));
      if (item.readout === false) return [];
      const label = item.label ? item.label + ' ' : '';
      const actualPrice = row.display ? ' (' + row.display + ')' : '';
      return [label + options.value(row.value) + actualPrice];
    });
    const detection = options.detections?.find(point => point.end === stamp);
    readout.textContent = [options.date(stamp), ...readings, detection?.label].filter(Boolean).join(' · ');
  }
  chart.addEventListener('click', event => {
    const matrix = chart.getScreenCTM();
    if (!matrix) return;
    const position = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse()).x;
    const stamp = start + (position - bounds.left) / (bounds.right - bounds.left) * (end - start);
    const index = times.reduce((best, date, next) => Math.abs(date - stamp) < Math.abs(times[best] - stamp) ? next : best, 0);
    select(index);
  });
  chart.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    select(event.key === 'Home' ? 0 : event.key === 'End' ? times.length - 1 :
      selected + (event.key === 'ArrowLeft' ? -1 : 1));
  });
  select(selected);
  host.append(chart, readout);
}
