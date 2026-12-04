// Each overlay is a separately drawn pose in the original 512 × 1024 coordinate space.
export const animatedPortraits = ['BTC', 'XRP', 'LINK'];

const drawings = {
  BTC: {
    skin: ['#bd7960', '#f8c6a6'], lash:'#563125', pet:['#ad713a', '#edc48e'],
    eyes: [
      ['M210 232 Q226 211 251 218 Q258 221 263 232 Q243 249 223 250 Q214 243 210 232Z',
        'M211 232 Q232 240 260 232', 'M213 232 Q235 214 258 228 Q240 235 222 242Z'],
      ['M292 213 Q302 193 323 196 Q335 197 341 207 L341 223 Q324 236 303 233 Z',
        'M294 213 Q315 220 338 208', 'M295 211 Q311 195 334 201 L337 209 Q314 211 301 224Z'],
    ],
    companion: [
      ['M385 624 Q389 611 406 608 Q418 610 424 623 Q418 636 401 636 Q392 634 385 624Z',
        'M387 625 Q401 622 420 623'],
      ['M448 612 Q454 603 461 610 Q468 618 468 628 Q460 628 451 622Z',
        'M450 613 Q460 614 466 622'],
    ],
  },
  XRP: {
    skin:['#d8a08a', '#f7d0b5'], lash:'#685045',
    eyes:[
      ['M91 421 Q99 412 117 408 Q140 407 154 418 L156 432 Q146 444 119 444 Q104 441 91 421Z',
        'M94 421 Q120 433 153 422', 'M94 421 Q120 403 152 419 Q124 415 106 431Z'],
      ['M194 424 Q205 408 222 408 Q242 408 254 420 Q246 435 232 440 Q209 442 194 431Z',
        'M196 421 Q224 430 251 419', 'M197 421 Q226 401 252 419 Q226 416 200 430Z'],
    ],
  },
  LINK: {
    skin:['#9a6454', '#b57a6a'], lash:'#4c2d28', pet:['#515773', '#b1b3c3'],
    eyes:[
      ['M176 372 Q196 349 227 345 Q247 345 253 355 L254 376 Q227 392 204 391 Q185 391 176 372Z',
        'M178 372 Q213 380 250 359', 'M178 371 Q212 344 248 351 Q211 357 185 382Z'],
      ['M298 332 Q310 302 339 296 Q349 294 360 301 L362 314 Q360 337 346 350 Q327 359 313 358 Q302 352 298 332Z',
        'M302 333 Q332 333 359 305', 'M302 328 Q326 299 358 300 L357 308 Q327 314 309 343Z'],
    ],
    companion:[
      ['M78 682 Q84 666 108 666 Q122 668 131 680 Q119 696 98 696 Q86 694 78 682Z',
        'M80 682 Q102 685 126 677'],
      ['M137 672 Q144 658 150 657 Q158 660 160 669 L151 675Z', 'M139 671 Q149 666 157 666'],
    ],
  },
};

const NS = 'http://www.w3.org/2000/svg';

function element(tag, attrs) {
  const item = document.createElementNS(NS, tag);
  for (const [name, value] of Object.entries(attrs)) item.setAttribute(name, value);
  return item;
}

function cranedNod() {
  const frame = element('g', {class:'portrait-companion-frame', 'data-part':'companion'});
  const foldedPaper = [
    ['M300 412 L359 384 L381 394 L395 465 L361 442 L348 431 L301 425Z', '#0b1432'],
    ['M301 410 L347 379 L369 383 L390 408 L350 423Z', '#f2e9e2'],
    ['M301 410 L350 423 L369 383 L345 394Z', '#a89da4'],
    ['M350 423 L369 383 L390 408 L384 445 L394 466 L360 438Z', '#d5c2b6'],
    ['M350 423 L360 438 L394 466 L385 462 L352 444Z', '#756e79'],
    ['M301 410 L350 423 L355 426 L308 416Z', '#ddd8d7'],
  ];
  frame.append(...foldedPaper.map(([d, fill]) => element('path', {d, fill})));
  return frame;
}

function overlay(symbol) {
  const art = drawings[symbol];
  const layer = element('svg', {viewBox:'0 0 512 1024', class:'portrait-motion', 'aria-hidden':'true'});
  const defs = element('defs', {});
  for (const [name, palette] of [['skin', art.skin], ['pet', art.pet]]) {
    if (!palette) continue;
    const color = element('linearGradient', {id:'portrait-' + symbol + '-' + name, x1:'0', y1:'0', x2:'0', y2:'1'});
    color.append(...palette.map((fill, index) => element('stop', {offset:index, 'stop-color':fill})));
    defs.append(color);
  }
  layer.append(defs);
  const skin = 'url(#portrait-' + symbol + '-skin)';
  const closed = element('g', {class:'portrait-blink-frame', 'data-part':'character'});
  const half = element('g', {class:'portrait-half-frame'});
  for (const [outline, seam, drawnHalf] of art.eyes) {
    closed.append(element('path', {d:outline, fill:skin}),
      element('path', {d:seam, fill:'none', stroke:art.lash, 'stroke-width':2.8, 'stroke-linecap':'round'}));
    half.append(element('path', {d:drawnHalf, fill:skin, stroke:art.lash, 'stroke-width':1.1}));
  }
  layer.append(closed, half);
  if (art.companion) {
    const pet = element('g', {class:'portrait-companion-frame', 'data-part':'companion'});
    for (const [outline, seam] of art.companion) pet.append(
      element('path', {d:outline, fill:'url(#portrait-' + symbol + '-pet)'}),
      element('path', {d:seam, fill:'none', stroke:art.lash, 'stroke-width':2.3, 'stroke-linecap':'round'}));
    layer.append(pet);
  } else layer.append(cranedNod());
  return layer;
}

export function mountPortraitMotion(root, toggle, t) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  for (const figure of root.querySelectorAll('.asset-portrait')) {
    const symbol = figure.dataset.character;
    if (!drawings[symbol]) continue;
    const image = figure.querySelector('img');
    const mount = () => {
      if (image.dataset.fallback || image.naturalWidth !== 512 || image.naturalHeight !== 1024) return;
      figure.append(overlay(symbol));
    };
    if (image.complete) mount();
    else image.addEventListener('load', mount, {once:true});
  }
  const update = () => {
    const paused = root.classList.contains('portrait-paused');
    toggle.disabled = reduced.matches;
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = reduced.matches ? t('端末設定で動きを軽減中', 'Reduced motion is on')
      : paused ? t('アニメーションを再開', 'Resume animation') : t('アニメーションを一時停止', 'Pause animation');
  };
  reduced.addEventListener('change', update);
  toggle.addEventListener('click', () => {
    root.classList.toggle('portrait-paused');
    update();
  });
  update();
}
