const JST = 9 * 3600000;
const DAY = 24 * 3600000;

export function jstDay(stamp) {
  return new Date(stamp + JST).toISOString().slice(0, 10);
}

export function recentHeadlines(rows, now) {
  return rows.flatMap(row => {
    // A date or retrieval time alone cannot prove publication in the past 24 hours.
    if (['date', 'observed'].includes(row.date_kind) || !/(?:Z|[+-]\d\d:\d\d)$/.test(row.published_at ?? '')) return [];
    const published = Date.parse(row.published_at);
    return Number.isFinite(published) && published <= now && published >= now - DAY ? [{...row, published}] : [];
  }).sort((a,b) => b.published - a.published);
}
