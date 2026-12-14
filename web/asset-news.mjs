export function mergeAssetNews(symbol, edited, indexed, keyFor) {
  const records = new Map();
  const contains = row => !symbol || row.symbol === symbol || row.symbols?.includes(symbol);
  function present(row) {
    return row.url && row.date_kind !== 'observed' && Number.isFinite(Date.parse(row.published_at));
  }
  for (const row of indexed) {
    if (!contains(row) || !present(row)) continue;
    const key = keyFor(row.url);
    const older = records.get(key);
    if (!older || Date.parse(row.published_at) > Date.parse(older.published_at)) records.set(key, row);
  }
  for (const row of edited) {
    if (!contains(row) || !present(row)) continue;
    const key = keyFor(row.url);
    const source = records.get(key);
    records.set(key, {...source, ...row, edited:true, technical_log:row.technical_log === true,
      published_at: row.published_at.length === 10 && source ? source.published_at : row.published_at,
      retrieved_at:row.retrieved_at ?? source?.retrieved_at});
  }
  return [...records.values()].sort((a,b) => Date.parse(b.published_at) - Date.parse(a.published_at) || a.url.localeCompare(b.url));
}
