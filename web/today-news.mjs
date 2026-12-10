const JST = 9 * 3600000;
const DAY = 24 * 3600000;

export function jstDay(stamp) {
  return new Date(stamp + JST).toISOString().slice(0, 10);
}

export function nextJstMidnight(stamp) {
  return (Math.floor((stamp + JST) / DAY) + 1) * DAY - JST;
}

export function todayHeadlines(rows, now) {
  const day = jstDay(now);
  return rows.flatMap(row => {
    // A date or retrieval time alone cannot prove a Japan-time publication day.
    if (row.date_kind === 'observed' || !/(?:Z|[+-]\d\d:\d\d)$/.test(row.published_at ?? '')) return [];
    const published = Date.parse(row.published_at);
    return Number.isFinite(published) && published <= now && jstDay(published) === day ? [{...row, published}] : [];
  }).sort((a,b) => b.published - a.published);
}
