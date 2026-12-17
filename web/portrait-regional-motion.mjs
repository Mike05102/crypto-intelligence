import {portraitLayers} from './portrait-motion-layers.mjs';

export function mountCompanionMotion(root, blink) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const figures = Array.from(root.querySelectorAll('.asset-portrait'));
  const visible = new Set();
  const active = new Map();

  function stop(figure) {
    const motion = active.get(figure);
    if (!motion) return;
    motion.frame?.remove();
    motion.blink.remove();
    figure.removeAttribute('data-swap-motion');
    active.delete(figure);
  }

  function refresh() {
    const idle = reduced.matches || document.hidden || root.closest('[hidden]');
    for (const figure of active.keys()) {
      if (idle || !visible.has(figure) || figure.closest('[hidden]')) stop(figure);
    }
    if (idle) return;
    for (const figure of visible) {
      if (figure.closest('[hidden]')) continue;
      const symbol = figure.dataset.character;
      const image = figure.querySelector('img');
      if (!image.complete || !image.naturalWidth || image.dataset.fallback || !portraitLayers[symbol]) continue;
      const [width,height,[left,top,w,h,travel],eyes] = portraitLayers[symbol];
      const original = image.naturalWidth === width && image.naturalHeight === height;
      // Width descriptors can make naturalWidth and naturalHeight density-corrected.
      const responsive = image.srcset &&
        Math.abs(image.naturalHeight - height * image.naturalWidth / width) <= 1.5;
      if (!original && !responsive) continue;
      let motion = active.get(figure);
      if (figure.querySelector('.portrait-swap-frame')) {
        if (!motion) {
          const lid = blink(symbol,width,height,eyes);
          figure.append(lid);
          figure.dataset.swapMotion = '';
          active.set(figure,{blink:lid});
        }
        continue;
      }
      if (!motion) {
        const frame = document.createElement('div');
        frame.className = 'portrait-jump-frame';
        frame.setAttribute('aria-hidden','true');
        const area = document.createElement('div');
        area.className = 'portrait-jump-area';
        area.style.left = left / width * 100 + '%';
        area.style.top = top / height * 100 + '%';
        area.style.width = w / width * 100 + '%';
        area.style.height = h / height * 100 + '%';
        area.style.setProperty('--hop', travel / h * 100 + '%');
        area.style.setProperty('--hop-period', 3600 + symbol.charCodeAt(0) * 13 + 'ms');
        const url = new URL('./art/portrait-jumps/' + symbol.toLowerCase() + '.webp', import.meta.url);
        area.style.setProperty('--jump-image', 'url("' + url.href + '")');
        for (const part of ['ground','companion']) {
          const layer = document.createElement('span');
          layer.className = 'portrait-jump-' + part;
          area.append(layer);
        }
        frame.append(area);
        motion = {frame, blink:blink(symbol,width,height,eyes)};
        figure.append(motion.frame, motion.blink);
        active.set(figure,motion);
      }
      const scale = Math.min(image.clientWidth / width, image.clientHeight / height);
      motion.frame.style.width = width * scale + 'px';
      motion.frame.style.height = height * scale + 'px';
    }
  }

  function checkViewport() {
    visible.clear();
    if (!root.closest('[hidden]')) {
      for (const figure of figures) {
        const bounds = figure.getBoundingClientRect();
        if (bounds.width && bounds.bottom > 0 && bounds.top < innerHeight) visible.add(figure);
      }
    }
    refresh();
  }

  const supportsIntersection = typeof IntersectionObserver === 'function';
  const change = supportsIntersection ? refresh : checkViewport;
  let observer;
  if (supportsIntersection) {
    observer = new IntersectionObserver(entries => {
      for (const {target,isIntersecting} of entries) {
        if (isIntersecting) visible.add(target);
        else visible.delete(target);
      }
      refresh();
    });
    figures.forEach(figure => observer.observe(figure));
  } else addEventListener('scroll', checkViewport, {passive:true});

  root.addEventListener('load', change, true);
  reduced.addEventListener('change', change);
  document.addEventListener('visibilitychange', change);
  addEventListener('hashchange', change);
  addEventListener('resize', change);
  addEventListener('pageshow', change);
  change();
  return () => {
    observer?.disconnect();
    removeEventListener('scroll', checkViewport);
    root.removeEventListener('load', change, true);
    reduced.removeEventListener('change', change);
    document.removeEventListener('visibilitychange', change);
    removeEventListener('hashchange', change);
    removeEventListener('resize', change);
    removeEventListener('pageshow', change);
    visible.clear();
    for (const figure of active.keys()) stop(figure);
  };
}
