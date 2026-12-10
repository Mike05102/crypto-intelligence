import {regions} from './portrait-motion-regions.mjs';

// Radius in percent of the original dimensions, bend in source pixels, cycle in ms.
const styles = {
  h: [9, 11, 4.2, .8, 2600],  // hair
  c: [10, 12, 3.5, 1.3, 3100], // fabric
  p: [8, 9, 1.5, 3.1, 2700],   // hand or accessory
  w: [10, 10, 2.5, 4.9, 1600], // wing
  e: [7, 9, 3.2, 2.1, 2100],   // ear
  t: [9, 10, 4.4, 2.1, 1850],  // tail
  f: [8, 9, 2.9, 2.5, 2000],   // feathers, crest, or frill
};
const interval = 55;
const cycle = 2 * Math.PI;

function makeRegion(context, width, height, kind, x, y, index) {
  const [rx, ry, dx, dy, period] = styles[kind];
  const cx = width * x / 100;
  const cy = height * y / 100;
  const radiusX = width * rx / 100;
  const radiusY = height * ry / 100;
  const left = Math.max(0, Math.floor(cx - radiusX) - 1);
  const top = Math.max(0, Math.floor(cy - radiusY) - 1);
  const w = Math.min(width, Math.ceil(cx + radiusX) + 1) - left;
  const h = Math.min(height, Math.ceil(cy + radiusY) + 1) - top;
  const pixels = context.getImageData(left, top, w, h);
  const output = context.createImageData(w, h);
  const offsets = [];
  for (let j = 1; j < h - 1; j++) {
    for (let i = 1; i < w - 1; i++) {
      const u = (i + left - cx) / radiusX;
      const v = (j + top - cy) / radiusY;
      const edge = 1 - u * u - v * v;
      if (edge <= 0) continue;
      // Taper to a zero-gradient outer edge. Shear pivots around the interior
      // rather than sliding a rigid cutout against a stationary copy.
      const strength = edge * edge;
      offsets.push(i, j, strength * (dx + dy * v * .5), strength * (dy - dx * u * .5));
    }
  }
  return {left, top, w, h, pixels:pixels.data, output, offsets, period, phase:index * 1.75};
}

function warp(context, region, elapsed) {
  const {w, h, pixels, output, offsets, period, phase, left, top} = region;
  const shade = Math.sin(elapsed * cycle / period + phase);
  const layer = output.data;
  for (let point = 0; point < offsets.length; point += 4) {
    const i = offsets[point];
    const j = offsets[point + 1];
    const x = Math.max(0, Math.min(w - 1.001, i + shade * offsets[point + 2]));
    const y = Math.max(0, Math.min(h - 1.001, j + shade * offsets[point + 3]));
    const a = Math.floor(x);
    const b = Math.floor(y);
    const tx = x - a;
    const ty = y - b;
    const p = (b * w + a) * 4;
    const q = p + w * 4;
    const target = (j * w + i) * 4;
    for (let channel = 0; channel < 3; channel++) {
      const upper = pixels[p + channel] * (1 - tx) + pixels[p + channel + 4] * tx;
      const lower = pixels[q + channel] * (1 - tx) + pixels[q + channel + 4] * tx;
      layer[target + channel] = upper * (1 - ty) + lower * ty;
    }
    layer[target + 3] = 255;
  }
  context.putImageData(output, left, top);
}

export function mountRegionalMotion(root, reduced) {
  let active;
  let pending;
  let frame = 0;
  let last = 0;

  function stop() {
    pending = null;
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    if (!active) return;
    active.canvas.remove();
    active.figure.removeAttribute('data-moving');
    active = null;
  }

  function tick(now) {
    if (now - last >= interval) {
      for (const patch of active.patches) warp(active.context, patch, now - active.start);
      last = now;
    }
    frame = requestAnimationFrame(tick);
  }

  async function start(figure, image, settings, request) {
    // WebKit can fire load for a lazy image before its decoded pixels are
    // available to drawImage. Keep the original visible while decoding.
    try {
      await image.decode();
    } catch {
      return;
    }
    if (pending !== request) return;
    const canvas = document.createElement('canvas');
    canvas.className = 'portrait-regional-layer';
    canvas.setAttribute('aria-hidden', 'true');
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    const context = canvas.getContext('2d', {willReadFrequently:true});
    if (!context) return;
    const centers = [0, 3].map(offset => [Math.floor(canvas.width * settings[offset + 1] / 100),
      Math.floor(canvas.height * settings[offset + 2] / 100)]);
    let ready = false;
    for (let attempt = 0; attempt < 12 && pending === request; attempt++) {
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0);
      ready = centers.every(([x, y]) => context.getImageData(x, y, 1, 1).data[3] === 255);
      if (ready) break;
      await new Promise(requestAnimationFrame);
    }
    if (!ready || pending !== request) return;
    const patches = [0, 3].map((offset, index) => makeRegion(context, canvas.width, canvas.height,
      settings[offset], settings[offset + 1], settings[offset + 2], index));
    context.clearRect(0, 0, canvas.width, canvas.height);
    active = {figure, canvas, context, patches, start:performance.now()};
    last = -Infinity;
    figure.prepend(canvas);
    figure.setAttribute('data-moving', '');
    frame = requestAnimationFrame(tick);
  }

  function refresh() {
    const figure = !reduced.matches && !document.hidden && !root.closest('[hidden]') &&
      !root.classList.contains('portrait-paused') && root.hasAttribute('data-single')
      ? root.querySelector('.asset-guide:not([hidden]) .asset-portrait') : null;
    const image = figure?.querySelector('img');
    const settings = regions[figure?.dataset.character];
    const bounds = figure?.getBoundingClientRect();
    if (!image?.complete || !image.naturalWidth || image.dataset.fallback || !settings ||
        !bounds.width || bounds.bottom <= 0 || bounds.top >= innerHeight) {
      stop();
      return;
    }
    if (active?.figure === figure || pending?.figure === figure) return;
    stop();
    const request = {figure};
    pending = request;
    start(figure, image, settings, request).finally(() => {
      if (pending === request) pending = null;
    });
  }

  const observer = new MutationObserver(refresh);
  observer.observe(root, {attributes:true, attributeFilter:['class', 'data-single']});
  for (const guide of root.querySelectorAll('.asset-guide')) {
    observer.observe(guide, {attributes:true, attributeFilter:['hidden']});
  }
  const section = root.closest('#profiles');
  if (section) observer.observe(section, {attributes:true, attributeFilter:['hidden']});
  root.addEventListener('load', refresh, true);
  reduced.addEventListener('change', refresh);
  document.addEventListener('visibilitychange', refresh);
  addEventListener('resize', refresh);
  addEventListener('scroll', refresh, {passive:true});
  refresh();
}
