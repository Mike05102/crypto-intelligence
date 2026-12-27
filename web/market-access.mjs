// Evidence about documented domestic access, not an executable quote.
const spotModes = new Set(['dealer','order_book','brokered_dealer']);
export function availableModes(notice,now=Date.now()) {
  const passed=notice.scheduled_end && Date.parse(notice.scheduled_end)<=now;
  return (notice.modes??[]).filter(mode =>
    (!passed || (Array.isArray(notice.ending_modes)&&!notice.ending_modes.includes(mode))) &&
    (!notice.planned_mode_ends?.[mode] || Date.parse(notice.planned_mode_ends[mode])>now));
}
export function retailSpotSymbols(notices,now) {
  return new Set(notices.filter(n=>n.retail_account_source_url&&n.state==='spot_modes_listed'&&
    availableModes(n,now).some(mode=>spotModes.has(mode))).map(n=>n.symbol));
}
export function marketAccessEvidence(registry,symbol,now) {
  const reported = new Set((registry.operators??[]).filter(o=>Object.hasOwn(o.assets??{},symbol)).map(o=>o.id));
  const notices=(registry.venue_notices??[]).filter(n=>n.symbol===symbol);
  const count=new Set(notices.filter(n=>reported.has(n.operator_id)&&n.retail_account_source_url&&
    n.state==='spot_modes_listed'&&availableModes(n,now).some(mode=>spotModes.has(mode))).map(n=>n.operator_id)).size;
  const warning=notices.some(n=>n.paused_modes?.length || Object.keys(n.planned_mode_ends??{}).length ||
    ['dealer_paused','order_book_paused','spot_paused','cutoff_passed','delisted'].includes(n.state));
  return {count,warning,reported:reported.size>0};
}
