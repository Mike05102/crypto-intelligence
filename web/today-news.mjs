const JST = 9 * 3600000;
const DAY = 24 * 3600000;

export function jstDay(stamp) {
  return new Date(stamp + JST).toISOString().slice(0, 10);
}

export function recentHeadlines(rows, now, hours = 24) {
  return rows.flatMap(row => {
    // A date or retrieval time alone cannot prove publication in the past 24 hours.
    if (['date', 'observed'].includes(row.date_kind) || !/(?:Z|[+-]\d\d:\d\d)$/.test(row.published_at ?? '')) return [];
    const published = Date.parse(row.published_at);
    return Number.isFinite(published) && published <= now && published >= now - hours * DAY / 24 ? [{...row, published}] : [];
  }).sort((a,b) => b.published - a.published);
}

export function newsAvailability(index, failed, now = Date.now()) {
  if (!index) return failed ? 'unavailable' : 'pending';
  const age = now - Date.parse(index.checked_at);
  if (!Number.isFinite(age) || age < 0 || age >= 2 * DAY / 24) return 'delayed';
  const health = index.news_health;
  if (health?.expected) {
    if (!health.retrieved) return 'unavailable';
    return health.retrieved < health.expected ? 'partial' : 'current';
  }
  return Object.values(index.sources).some(source => source.status === 'observed') ? 'current' : 'unavailable';
}
