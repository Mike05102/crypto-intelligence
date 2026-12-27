const JST = 9 * 3600000;
const DAY = 24 * 3600000;

export function jstDay(stamp) {
  return new Date(stamp + JST).toISOString().slice(0, 10);
}

export function recentHeadlines(rows, now, hours = 24) {
  return rows.flatMap(row => {
    // A date or retrieval time alone cannot prove publication in the past 24 hours.
    if (['date', 'observed', 'reported'].includes(row.date_kind) || !/(?:Z|[+-]\d\d:\d\d)$/.test(row.published_at ?? '')) return [];
    const published = Date.parse(row.published_at);
    return Number.isFinite(published) && published <= now && published >= now - hours * DAY / 24 ? [{...row, published}] : [];
  }).sort((a,b) => b.published - a.published);
}

export function featuredHeadlines(rows, now) {
  const since = jstDay(now - 2 * DAY);
  const today = jstDay(now);
  return rows.filter(row => {
    if (row.technical_log || row.date_kind === 'observed') return false;
    const date = row.published_at;
    if (/^\d{4}-\d{2}-\d{2}$/.test(date)) return date >= since && date <= today;
    const published = Date.parse(date);
    return Number.isFinite(published) && published <= now && jstDay(published) >= since;
  }).sort((a,b) => Date.parse(b.published_at) - Date.parse(a.published_at));
}

export function newsAvailability(index, failed, now = Date.now()) {
  if (!index) return failed ? 'unavailable' : 'pending';
  const age = now - Date.parse(index.checked_at);
  if (!Number.isFinite(age) || age < 0 || age >= 65 * 60000) return 'delayed';
  if (failed) return 'retained';
  const health = index.news_health;
  if (health?.expected) {
    if (!health.retrieved) return 'unavailable';
    return health.retrieved < health.expected ? 'partial' : 'current';
  }
  return Object.values(index.sources).some(source => source.status === 'observed') ? 'current' : 'unavailable';
}
