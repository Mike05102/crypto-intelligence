// Artist-positioned, smoothly tapered local displacement fields. No whole-image movement.
const NS = 'http://www.w3.org/2000/svg';
export const regionalPortraits = ['BTC','ETH','XRP','SOL','DOGE','LINK','ADA','AVAX','LTC','SUI','BCH','ATOM'];
const parts = ['human','pet'];
function el(tag, attrs) {
  const node = document.createElementNS(NS, tag);
  for (const [key,value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}
export function mountRegionalMotion(root, reduced) {
  const items = [];
  let frame = 0;
  let active = null;
  function stop() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    if (active) {
      active.image.style.removeProperty('filter');
      active = null;
    }
  }
  function eligible() {
    if (reduced.matches || root.classList.contains('portrait-paused') || document.hidden ||
        !root.hasAttribute('data-single') || root.closest('[hidden]')) return null;
    return items.find(item => !item.figure.closest('[hidden]') && item.image.complete &&
      item.image.naturalWidth && !item.image.dataset.fallback) ?? null;
  }
  function tick(time) {
    frame = 0;
    const item = eligible();
    if (item !== active) {
      if (active) active.image.style.removeProperty('filter');
      active = item;
      if (item) item.image.style.filter = 'url(#' + item.id + ')';
    }
    if (!item) return;
    const rect = item.figure.getBoundingClientRect();
    if (rect.bottom > 0 && rect.top < innerHeight) {
      // Independent periods: slow fabric/hair and shorter companion movement.
      item.warps[0].setAttribute('scale', (.052 * Math.sin(time / 530)).toFixed(5));
      item.warps[1].setAttribute('scale', (.065 * Math.sin(time / 390 + .8)).toFixed(5));
    }
    frame = requestAnimationFrame(tick);
  }
  function refresh() {
    if (!eligible()) { stop(); return; }
    if (!frame) frame = requestAnimationFrame(tick);
  }
  for (const figure of root.querySelectorAll('.asset-portrait')) {
    const symbol = figure.dataset.character;
    if (!regionalPortraits.includes(symbol)) continue;
    const image = figure.querySelector('img');
    const id = 'ci-regional-' + symbol;
    const svg = el('svg', {class:'portrait-regional-defs', 'aria-hidden':'true', width:0,height:0});
    const defs = el('defs', {});
    const filter = el('filter', {id, x:0,y:0,width:1,height:1,filterUnits:'objectBoundingBox',
      primitiveUnits:'objectBoundingBox','color-interpolation-filters':'sRGB'});
    const warps = [];
    let input = 'SourceGraphic';
    for (const part of parts) {
      const map = 'map-' + part;
      const result = 'moved-' + part;
      const field = el('feImage', {href:new URL('./art/motion-' + symbol.toLowerCase() + '-' + part + '.svg', import.meta.url).href,
        x:0,y:0,width:1,height:1,preserveAspectRatio:'none',result:map});
      const warp = el('feDisplacementMap', {in:input,in2:map,scale:0,xChannelSelector:'R',yChannelSelector:'G',result,
        'data-motion-part':part});
      filter.append(field,warp);
      warps.push(warp);
      input = result;
    }
    defs.append(filter); svg.append(defs); figure.append(svg);
    items.push({figure,image,id,warps});
    image.addEventListener('load',refresh);
  }
  // The profile route and pause control remain the single source of playback state.
  const observer = new MutationObserver(refresh);
  observer.observe(root,{attributes:true,attributeFilter:['class','data-single']});
  root.querySelectorAll('.asset-guide').forEach(guide => observer.observe(guide,{attributes:true,attributeFilter:['hidden']}));
  const section = root.closest('#profiles');
  if (section) observer.observe(section,{attributes:true,attributeFilter:['hidden']});
  reduced.addEventListener('change',refresh);
  document.addEventListener('visibilitychange',refresh);
  refresh();
}
