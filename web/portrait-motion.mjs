// Every frame samples the same painting through a continuous inverse mesh. Joints
// drive nearby mesh vertices, tapering to fixed pins at the edges of each cage.
const winged = new Set('A ADA ALGO APT AXS BAT BOBA CHZ COT CRTS CYBER DOT ETH FCR FPL FSCC FTT IOST LPT LSK MASK MKR NIDT NIGHT OMG ONT OP OSHI QTUM RNDR SHX SKY SOL SVL THETA UPC XDC XLM XRP'.split(' '));
const tailed = new Set('APE ASTR ATOM AVAX BNB BRIL BSV BTC CC DAI ELF ENJ ETC FET FIL FLR GALA GIGGLE HBAR IOTX JASMY JOC KAIA L-BTC MATIC MEME NEAR OKB RENDER SEI SHIB SKEB SNPT TAO TON TRB TRX WBTC XCP ZAIF ZPGAG'.split(' '));
const FRAME_INTERVAL = 1000 / 24;
const MAX_RENDERERS = 3;
const ease = value => value * value * (3 - 2 * value);

// Joint pivot, influence centre, influence radii and signed pose angle in degrees.
const authored = {
  BTC: {
    eyes: [[.468,.227,.068,.024,-.05], [.619,.210,.066,.024,-.09]],
    mouth: [.550,.256,.053,.023], lean: 3, action:'tail',
    hair: [[.274,.174], [.190,.162], [.106,.088], 5],
    head: [[.530,.283], [.519,.190], [.235,.139], 4],
    arm: [[.334,.308], [.224,.224], [.170,.130], -16],
    tip: [[.159,.226], [.248,.171], [.111,.074], 14],
    animal: [[.773,.682], [.799,.624], [.199,.093], -12],
    detail: [[.703,.596], [.683,.580], [.066,.042], 18],
  },
  ADA: {
    eyes: [[.237,.422,.066,.023,-.03], [.425,.423,.062,.025,.02]],
    mouth: [.337,.466,.071,.021], lean: -1, action:'ear',
    hair: [[.190,.332], [.147,.368], [.144,.102], -5],
    head: [[.343,.501], [.329,.402], [.249,.125], -5],
    arm: [[.238,.514], [.288,.561], [.134,.077], -12],
    tip: [[.249,.557], [.353,.578], [.094,.048], 11],
    animal: [[.733,.590], [.728,.479], [.220,.104], 12],
    detail: [[.626,.463], [.611,.425], [.091,.067], -16],
    animalEyes: [[.657,.471,.061,.019,-.05], [.831,.477,.069,.020,.03]],
  },
  ETH: {
    eyes: [[.388,.236,.063,.021,.06], [.535,.246,.050,.016,.07]],
    mouth: [.461,.275,.053,.017], lean: 1, action:'wing',
    hair: [[.317,.161], [.230,.234], [.125,.103], -5],
    head: [[.460,.304], [.418,.203], [.238,.149], 4],
    arm: [[.593,.378], [.614,.316], [.116,.090], 12],
    tip: [[.633,.330], [.610,.284], [.080,.055], -11],
    animal: [[.701,.717], [.704,.636], [.147,.103], -11],
    detail: [[.810,.753], [.887,.702], [.108,.081], 15],
  },
  SOL: {
    eyes: [[.348,.243,.060,.021,-.10], [.509,.211,.055,.020,-.12]],
    mouth: [.459,.269,.053,.018], lean: -1, action:'wing',
    hair: [[.295,.139], [.195,.168], [.135,.106], -5],
    head: [[.445,.323], [.384,.194], [.238,.139], -4],
    arm: [[.324,.371], [.193,.361], [.144,.094], -13],
    tip: [[.180,.377], [.156,.302], [.108,.057], 14],
    animal: [[.830,.548], [.846,.485], [.120,.065], 15],
    detail: [[.790,.515], [.730,.572], [.126,.084], -13],
  },
  XRP: {
    eyes: [[.243,.414,.075,.025,-.01], [.428,.413,.073,.025,.025]],
    mouth: [.351,.447,.052,.022], lean: -2, action:'wing',
    hair: [[.122,.359], [.101,.456], [.110,.087], -5],
    head: [[.363,.480], [.351,.386], [.263,.137], -4],
    arm: [[.287,.515], [.317,.548], [.127,.051], -15],
    tip: [[.293,.535], [.341,.559], [.086,.039], 16],
    animal: [[.708,.613], [.712,.479], [.156,.153], 9],
    detail: [[.737,.598], [.862,.522], [.133,.132], -11],
  },
  LINK: {
    eyes: [[.406,.354,.083,.027,-.11], [.655,.320,.066,.024,-.10]],
    mouth: [.570,.381,.058,.023], lean: -3, action:'ear',
    hair: [[.252,.361], [.251,.363], [.151,.103], 5],
    head: [[.563,.438], [.502,.307], [.316,.177], -4],
    arm: [[.495,.491], [.499,.452], [.112,.077], 14],
    tip: [[.449,.487], [.518,.449], [.093,.048], -9],
    animal: [[.215,.737], [.205,.674], [.185,.100], 12],
    detail: [[.129,.642], [.105,.623], [.081,.059], -17],
  },
};

function reading(style, name) {
  return (style.getPropertyValue(name).match(/-?[\d.]+(?=%)/g) ?? []).map(value => +value / 100);
}

function region(style, name) {
  const values = reading(style, name);
  if (values.length < 4) return null;
  if (style.getPropertyValue(name).trim().startsWith('inset(')) {
    const [top, right, bottom, left] = values;
    return [left, top, 1 - right - left, 1 - bottom - top];
  }
  const xs = values.filter((_, index) => index % 2 === 0);
  const ys = values.filter((_, index) => index % 2 === 1);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
}

function rig(element) {
  const symbol = element.dataset.character;
  // Offset the character and companion beats in the gallery, so separate
  // portraits never appear to respond to a single global oscillator.
  const timing = [...symbol].reduce((seed, letter) => seed * 17 + letter.charCodeAt(0), 0) % 11 / 25;
  if (authored[symbol]) return {...authored[symbol], timing};

  // Existing per-artwork landmarks seed the shared rig. The shoulder,
  // secondary tip and companion neck use separate pivots.
  const style = getComputedStyle(element);
  const body = region(style, '--body-mask');
  const animal = region(style, '--companion-mask');
  const hair = region(style, '--hair-mask');
  const [left] = reading(style, '--eye-left');
  const [top] = reading(style, '--eye-top');
  const [eyesWidth] = reading(style, '--eye-width');
  if (!hair || !body || !animal || ![left, top, eyesWidth].every(Number.isFinite)) return null;
  const [x, y, w, h] = body;
  const [ax, ay, aw, ah] = animal;
  const [hx, hy, hw, hh] = hair;
  const center = left + eyesWidth / 2;
  const shoulder = x + w * .42;
  const direction = ax + aw / 2 > .5 ? 1 : -1;
  const outer = direction > 0 ? .78 : .22;
  const wing = winged.has(symbol);
  const tail = tailed.has(symbol);
  const eyeY = top + Math.min(.007, eyesWidth * .032);
  return {
    eyes: (symbol === 'SKY' ? [.47] : [.24, .76]).map(fraction =>
      [left + eyesWidth * fraction, eyeY, eyesWidth * .245, Math.min(.027, eyesWidth * .16)]),
    mouth: [center, eyeY + eyesWidth * .29, eyesWidth * .27, eyesWidth * .13],
    lean: direction * 2, action: wing ? 'wing' : tail ? 'tail' : 'ear', timing,
    head: [[center, eyeY + eyesWidth * .53], [center, eyeY - eyesWidth * .18],
      [Math.max(hw * .66, eyesWidth * .94), Math.max(hh * .60, eyesWidth * .69)], direction * 4],
    hair: [[hx + hw * .55, hy + hh * .20], [hx + hw * .50, hy + hh * .59],
      [hw * .64, hh * .74], -direction * 6],
    arm: [[shoulder, y + h * .24], [x + w * .36, y + h * .48], [w * .53, h * .68], direction * 9],
    tip: [[shoulder, y + h * .47], [x + w * .29, y + h * .61], [w * .38, h * .47], direction * -10],
    animal: [[ax + aw * .50, ay + ah * .58], [ax + aw * .49, ay + ah * .35], [aw * .60, ah * .51], direction * 12],
    detail: [[ax + aw * .5, ay + ah * (tail ? .67 : .42)], [ax + aw * outer, ay + ah * (tail ? .66 : .21)],
      [aw * .49, ah * .51], direction * (wing ? 15 : -13)],
  };
}

// Timings describe poses with a short hold and return instead of perpetual
// oscillation. The animal reacts on its own beat and idles between gestures.
function gesture(time, start, reach, hold, release) {
  const elapsed = time - start;
  if (elapsed <= 0 || elapsed >= reach + hold + release) return 0;
  if (elapsed < reach) return ease(elapsed / reach);
  if (elapsed < reach + hold) return 1;
  return 1 - ease((elapsed - reach - hold) / release);
}

function pose(time, {lean, action, timing}) {
  const t = time % 10.8;
  const actor = (t + timing) % 10.8;
  const companion = (t + timing * .55) % 10.8;
  const neck = gesture(companion,.39,.39,.47,.69) - gesture(companion,5.72,.67,.76,.63) * .62;
  const appendage = {
    ear: gesture(companion,.24,.24,.14,.40) + gesture(companion,6.18,.19,.08,.34)
      - gesture(companion,6.92,.26,.08,.53) * .38,
    wing: gesture(companion,.23,.55,.31,.57) + gesture(companion,6.19,.49,.17,.65),
    tail: gesture(companion,.18,.41,.17,.62) - gesture(companion,6.67,.56,.37,.58) * .62,
  }[action];
  return {
    blink: Math.max(gesture(actor,.81,.085,.042,.145), gesture(actor,4.31,.090,.050,.15),
      gesture(actor,8.73,.085,.048,.17)),
    expression: gesture(actor,1.73,.56,1.03,.8),
    head: gesture(actor,1.34,.53,1.35,.78) - gesture(actor,7.51,.55,.48,.59) * .56,
    arm: gesture(actor,3.92,.48,1.0,.92) + gesture(actor,8.47,.36,.17,.58) * .42,
    tip: gesture(actor,4.04,.52,.92,.88) + gesture(actor,8.54,.37,.14,.52) * .55,
    animal: gesture(t,.25,.38,.48,.72) - gesture(t,5.76,.67,.78,.63) * .62,
    detail: gesture(t,.15,.32,.13,.60) + gesture(t,6.42,.33,.12,.63) - gesture(actor,7.08,.26,.08,.58) * .42,
    hair: gesture(actor,1.70,.53,1.05,1.05) - gesture(actor,7.72,.45,.50,.70) * .42,
    brow: gesture(actor,1.60,.48,1.04,.83) * lean,
  };
}

function controls(regions, width, height) {
  const joints = ['tip', 'arm', 'detail', 'animal', 'head', 'hair'].map(name => {
    const [pivot, center, radius, degrees] = regions[name];
    return {name, x:pivot[0] * width, y:pivot[1] * height, angle:degrees * Math.PI / 180,
      cage:[center[0] * width, center[1] * height, radius[0] * width, radius[1] * height]};
  });
  const size = width * height;
  const weights = joints.map(({cage:[cx, cy, rx, ry]}) => {
    const field = new Float32Array(size);
    for (let y = Math.max(1, Math.floor(cy - ry)); y < Math.min(height - 1, cy + ry); y++) {
      for (let x = Math.max(1, Math.floor(cx - rx)); x < Math.min(width - 1, cx + rx); x++) {
        const radius = Math.hypot((x - cx) / rx, (y - cy) / ry);
        if (radius < 1) field[y * width + x] = ease(Math.min(1, (1 - radius) / .62));
      }
    }
    return field;
  });
  const features = [...regions.eyes, ...(regions.animalEyes ?? []), regions.mouth].map(([x,y,rx,ry,tilt = 0]) =>
    [x * width, y * height, rx * width, ry * height, tilt * height / width]);
  // Transform the facial features after the inverse head transform. Expand
  // their target bounds to account for the shift when the head is angled.
  const pixels = [];
  for (let i = width; i < size - width; i++) {
    const x = i % width;
    const y = Math.floor(i / width);
    if (weights.some(field => field[i]) ||
      features.some(([cx,cy,rx,ry,tilt]) => Math.abs(x - cx) < rx && Math.abs(y - cy - (x - cx) * tilt) < ry)) pixels.push(i);
  }
  return {joints, weights, features, pixels};
}

function eyelid(x, y, [cx, cy, rx, ry, tilt], amount, brow) {
  if (!amount && !brow) return y;
  const span = (x - cx) / rx;
  const axis = cy + (x - cx) * tilt;
  const vertical = (y - axis) / ry;
  if (Math.abs(span) >= 1 || Math.abs(vertical) >= 1) return y;
  const center = ease(Math.min(1, (1 - Math.abs(span)) / .45));
  // Compress the iris aperture. Piecewise interpolation preserves the two
  // anchored rims, the dark eyelash line and the surrounding skin.
  const opening = 1 - .91 * center * amount;
  const middle = (.30 - .34 * span * span) * center * amount + brow * .02 * center;
  const halfAperture = .68;
  const skin = 1 - halfAperture;
  const low = middle - halfAperture * opening;
  const high = middle + halfAperture * opening;
  if (vertical < low) return axis + ry * (-1 + (vertical + 1) * skin / (low + 1));
  if (vertical > high) return axis + ry * (1 - (1 - vertical) * skin / (1 - high));
  return axis + ry * ((vertical - middle) / opening);
}

function smile(x, y, [cx, cy, rx, ry], amount) {
  const span = Math.abs(x - cx) / rx;
  const vertical = Math.abs(y - cy) / ry;
  if (span >= 1 || vertical >= 1) return y;
  return y + ry * .75 * amount * ease(1 - vertical) * (span * 2 - .38) * ease(1 - span);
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
  const scale = Math.min(1, Math.sqrt(96000 / (image.naturalWidth * image.naturalHeight)));
  const width = canvas.width = Math.round(image.naturalWidth * scale);
  const height = canvas.height = Math.round(image.naturalHeight * scale);
  const context = canvas.getContext('2d', {alpha:false});
  if (!context) return null;
  context.drawImage(image, 0, 0, width, height);
  const frame = context.getImageData(0, 0, width, height);
  const original = new Uint8ClampedArray(frame.data);
  const {joints, weights, features, pixels} = controls(regions, width, height);
  element.append(canvas);
  return {
    canvas, time: 0,
    paint() {
      const state = pose(this.time, regions);
      const rotations = joints.map(joint => {
        const angle = state[joint.name] * joint.angle;
        return [Math.cos(angle) - 1, Math.sin(angle)];
      });
      for (const index of pixels) {
        let x = index % width;
        let y = Math.floor(index / width);
        for (let bone = 0; bone < joints.length; bone++) {
          const weight = weights[bone][index];
          if (!weight) continue;
          const [cosine, sine] = rotations[bone];
          const dx = x - joints[bone].x;
          const dy = y - joints[bone].y;
          x += (cosine * dx + sine * dy) * weight;
          y += (cosine * dy - sine * dx) * weight;
        }
        for (let i = 0; i < features.length - 1; i++) {
          const person = i < regions.eyes.length;
          y = eyelid(x, y, features[i], person ? state.blink : state.companionBlink, person ? state.brow : 0);
        }
        y = smile(x, y, features.at(-1), state.expression);
        sample(original, frame.data, width, index * 4, Math.max(0, Math.min(width - 1.01, x)),
          Math.max(0, Math.min(height - 1.01, y)));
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
