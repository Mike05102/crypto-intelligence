// Portraits are painted from one original so moving parts cannot uncover a cutout.
// The regions in crypto.css were placed against each corresponding illustration.
const wings = new Set('A ADA ALGO APT AXS BAT BOBA CHZ COT CRTS CYBER DOT ETH FCR FPL FSCC FTT IOST LPT LSK MASK MKR NIDT NIGHT OMG ONT OP OSHI QTUM RNDR SHX SKY SOL SVL THETA UPC XDC XLM XRP'.split(' '));
const tails = new Set('APE ASTR ATOM AVAX BNB BRIL BSV BTC CC DAI ELF ENJ ETC FET FIL FLR GALA GIGGLE HBAR IOTX JASMY JOC KAIA L-BTC MATIC MEME NEAR OKB RENDER SEI SHIB SKEB SNPT TAO TON TRB TRX WBTC XCP ZAIF ZPGAG'.split(' '));
const gills = new Set(['PEPE', 'SUI', 'XYM']);
const smallLife = new Set(['EFI', 'GRAM', 'GRT', 'IMX', 'MANA', 'ZIL']);
const heads = new Set(['BCH', 'JMY', 'PLT', 'POL']);
const FRAME_INTERVAL = 1000 / 24;
const MAX_RENDERERS = 3;
const sin = Math.sin;
const TAU = Math.PI * 2;
const smooth = value => value * value * (3 - 2 * value);
const wave = (time, period, phase = 0) => sin(TAU * (time / period + phase));

function reading(style, name) {
  return (style.getPropertyValue(name).match(/-?[\d.]+(?=%)/g) ?? []).map(value => +value / 100);
}

function region(style, name) {
  const values = reading(style, name);
  if (values.length < 4) return null;
  if (style.getPropertyValue(name).trim().startsWith('inset(')) {
    const [top, right, bottom, left] = values;
    return [left, top, 1 - right, 1 - bottom];
  }
  const xs = values.filter((_, index) => index % 2 === 0);
  const ys = values.filter((_, index) => index % 2 === 1);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

function ellipse(x, y, rx, ry) {
  return [x, y, rx, ry];
}

function field(bounds, position, spread) {
  const [left, top, right, bottom] = bounds;
  const width = right - left;
  const height = bottom - top;
  return ellipse(left + width * position[0], top + height * position[1], width * spread[0], height * spread[1]);
}

function rig(element) {
  const style = getComputedStyle(element);
  const hair = region(style, '--hair-mask');
  const body = region(style, '--body-mask');
  const companion = region(style, '--companion-mask');
  const [left] = reading(style, '--eye-left');
  const [top] = reading(style, '--eye-top');
  const [eyeWidth] = reading(style, '--eye-width');
  if (!hair || !body || !companion || ![left, top, eyeWidth].every(Number.isFinite)) return null;
  const symbol = element.dataset.character;
  const type = wings.has(symbol) ? 'wing' : tails.has(symbol) ? 'tail'
    : gills.has(symbol) ? 'gill' : smallLife.has(symbol) ? 'feelers' : heads.has(symbol) ? 'head' : 'ear';
  const faceY = top + Math.min(.009, eyeWidth * .042);
  const eyes = (symbol === 'SKY' ? [.47] : [.235, .765]).map(x =>
    ellipse(left + eyeWidth * x, faceY, eyeWidth * .267, Math.min(.031, eyeWidth * .20)));
  const direction = companion[0] + companion[2] > 1 ? 1 : -1;
  const outer = direction > 0 ? .79 : .21;
  const animal = {
    wing:  field(companion, [outer, .51], [.61, .60]),
    tail:  field(companion, [outer, .68], [.55, .54]),
    gill:  field(companion, [outer, .36], [.58, .44]),
    feelers: field(companion, [.53, .26], [.66, .51]),
    ear:   field(companion, [.47, .24], [.65, .51]),
    head:  field(companion, [.49, .35], [.67, .54]),
  }[type];
  return {
    hair: field(hair, [.48, .52], [.69, .72]),
    body: field(body, [.50, .54], [.73, .78]),
    animal, eyes, type, direction,
    phase: [...symbol].reduce((sum, letter) => sum + letter.charCodeAt(0), 0) % 8 / 8,
  };
}

function strength(x, y, [cx, cy, rx, ry]) {
  const radius = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2;
  return radius < 1 ? smooth(1 - radius) : 0;
}

function eyeDisplacement(x, y, [cx, cy, rx, ry], closure) {
  const horizontal = 1 - Math.abs(x - cx) / rx;
  const dy = (y - cy) / ry;
  if (horizontal <= 0 || Math.abs(dy) >= 1) return 0;
  const opening = 1 - closure * smooth(horizontal) * .94;
  return (dy / (opening + (1 - opening) * Math.abs(dy)) - dy) * ry;
}

function pixelsFor(width, height, regions) {
  const result = [];
  const {hair, body, animal, eyes} = regions;
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const u = x / width;
      const v = y / height;
      const strand = strength(u, v, hair);
      const chest = strength(u, v, body);
      const limb = strength(u, v, animal);
      const eye = eyes.findIndex(([cx, cy, rx, ry]) => Math.abs(u - cx) < rx && Math.abs(v - cy) < ry);
      if (!strand && !chest && !limb && eye === -1) continue;
      result.push({x, y, strand, chest, limb, eye});
    }
  }
  return result;
}

function blinkAt(time, phase) {
  const distance = Math.abs((time + 1.05 - phase * .30) % 4.35 - 1.68);
  return distance < .19 ? (Math.cos(Math.PI * distance / .19) + 1) / 2 : 0;
}

function sample(source, target, width, offset, x, y) {
  const left = Math.floor(x);
  const top = Math.floor(y);
  const column = x - left;
  const row = y - top;
  const a = (width * top + left) * 4;
  const b = a + width * 4;
  for (let channel = 0; channel < 3; channel++) {
    const first = source[a + channel] * (1 - column) + source[a + 4 + channel] * column;
    const second = source[b + channel] * (1 - column) + source[b + 4 + channel] * column;
    target[offset + channel] = first * (1 - row) + second * row;
  }
}

function renderer(element) {
  const image = element.querySelector('img');
  if (!image?.complete || !image.naturalWidth || image.hasAttribute('data-fallback')) return null;
  const regions = rig(element);
  if (!regions) return null;
  const canvas = document.createElement('canvas');
  canvas.className = 'portrait-motion';
  canvas.setAttribute('aria-hidden', 'true');
  const scale = Math.min(1, Math.sqrt(65536 / (image.naturalWidth * image.naturalHeight)));
  const width = canvas.width = Math.round(image.naturalWidth * scale);
  const height = canvas.height = Math.round(image.naturalHeight * scale);
  const context = canvas.getContext('2d', {alpha:false});
  if (!context) return null;
  context.drawImage(image, 0, 0, width, height);
  const frame = context.getImageData(0, 0, width, height);
  const original = new Uint8ClampedArray(frame.data);
  const pixels = pixelsFor(width, height, regions);
  element.append(canvas);
  return {
    canvas, time: 0,
    paint() {
      const {phase, eyes, direction, type} = regions;
      const time = this.time;
      const hair = wave(time, 3.35, phase);
      const breath = (1 + wave(time, 3.05, -.25)) / 2;
      const swing = wave(time, type === 'wing' ? 1.38 : 2.19, phase);
      const flick = wave(time, type === 'wing' ? 1.38 : 1.81, phase + .24);
      const horizontal = (type === 'wing' ? .024 : type === 'tail' ? .033 : .030) * direction;
      const vertical = type === 'wing' ? .047 : type === 'tail' ? .019 : .027;
      const closure = blinkAt(time, phase);
      for (const {x, y, strand, chest, limb, eye} of pixels) {
        const u = x / width;
        const v = y / height;
        const sx = (u + hair * strand * .028 + breath * chest * (u - regions.body[0]) * -.056
          + swing * limb * horizontal) * width;
        const eyelid = eye >= 0 && closure ? eyeDisplacement(u, v, eyes[eye], closure) : 0;
        const sy = (v + hair * strand * .008 + breath * chest * .023 + flick * limb * vertical + eyelid) * height;
        sample(original, frame.data, width, (y * width + x) * 4, Math.max(0, Math.min(width - 1.01, sx)),
          Math.max(0, Math.min(height - 1.01, sy)));
      }
      context.putImageData(frame, 0, 0);
    },
  };
}

export function mountPortraitMotion(gallery, toggle, translate) {
  const figures = [...gallery.querySelectorAll('.asset-portrait')];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const instances = new Map();
  let visible = [];
  let frameId = 0;
  let refreshId = 0;
  let previousTime = 0;
  let paused = false;
  let pageActive = true;
  const framesAvailable = () => pageActive && !document.hidden && !gallery.closest('[hidden]') && !reduced.matches;

  function paint(time) {
    frameId = 0;
    if (!framesAvailable() || paused || !instances.size) return;
    const elapsed = previousTime ? time - previousTime : FRAME_INTERVAL;
    if (elapsed >= FRAME_INTERVAL - 2) {
      for (const instance of instances.values()) {
        instance.time += Math.min(elapsed, 240) / 1000;
        instance.paint();
      }
      previousTime = time;
    }
    frameId = requestAnimationFrame(paint);
  }

  function refresh() {
    refreshId = 0;
    const available = framesAvailable();
    toggle.disabled = reduced.matches;
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = reduced.matches ? translate('端末設定で動きを軽減中', 'Reduced motion is on')
      : paused ? translate('アニメーションを再開', 'Resume animation')
        : translate('アニメーションを一時停止', 'Pause animation');
    gallery.dataset.animation = !available ? 'static' : paused ? 'paused' : 'playing';
    const toRender = available ? visible.slice(0, MAX_RENDERERS) : [];
    for (const [figure, instance] of instances) {
      if (toRender.includes(figure)) continue;
      instance.canvas.remove();
      instance.canvas.width = 0;
      instances.delete(figure);
    }
    if (paused || !instances.size || !available) {
      cancelAnimationFrame(frameId);
      frameId = 0;
      previousTime = 0;
    }
    if (!paused) {
      for (const figure of toRender) {
        if (instances.has(figure)) continue;
        const instance = renderer(figure);
        if (instance) instances.set(figure, instance);
      }
    }
    if (!frameId && !paused && instances.size) frameId = requestAnimationFrame(paint);
  }

  function viewport() {
    return figures.map(figure => ({figure, box: figure.getBoundingClientRect()}))
      .filter(({box}) => box.width && box.height && box.bottom > 0 && box.top < innerHeight)
      .sort((a, b) => Math.abs(a.box.top + a.box.height / 2 - innerHeight / 2)
        - Math.abs(b.box.top + b.box.height / 2 - innerHeight / 2)).map(({figure}) => figure);
  }

  function schedule() {
    if (refreshId) return;
    refreshId = requestAnimationFrame(() => {
      visible = framesAvailable() ? viewport() : [];
      refresh();
    });
  }

  toggle.addEventListener('click', () => { paused = !paused; refresh(); });
  gallery.addEventListener('load', schedule, true);
  gallery.addEventListener('error', schedule, true);
  addEventListener('scroll', schedule, {passive:true});
  addEventListener('resize', schedule, {passive:true});
  addEventListener('hashchange', schedule);
  addEventListener('pagehide', () => { pageActive = false; refresh(); });
  addEventListener('pageshow', () => { pageActive = true; schedule(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) refresh(); else schedule(); });
  if (reduced.addEventListener) reduced.addEventListener('change', schedule);
  else reduced.addListener(schedule);
  // An observer is a notification source; actual visibility is measured after layout,
  // including when Safari restores a tab or an asset is revealed by its hash route.
  if (window.IntersectionObserver) {
    const observer = new IntersectionObserver(schedule);
    for (const figure of figures) observer.observe(figure);
  }
  schedule();
}
