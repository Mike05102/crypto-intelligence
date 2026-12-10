import {spriteFrames, sprites} from './portrait-motion-sprites.mjs';

export function mountRegionalMotion(root, reduced, t) {
  const paused = new Set();
  const items = new Map();
  let active;

  function updateButton(item) {
    const playing = active?.item === item;
    item.button.disabled = reduced.matches;
    item.button.textContent = reduced.matches ? t('端末設定で動きを軽減中', 'Reduced motion is on')
      : playing ? t('アニメーションを一時停止', 'Pause animation')
      : t('アニメーションを再生', 'Play animation');
  }

  function stop() {
    if (!active) return;
    const {item, layer} = active;
    active = null;
    layer.remove();
    item.figure.removeAttribute('data-moving');
    updateButton(item);
  }

  function start(item, [width, height, ...patches]) {
    const layer = document.createElement('div');
    layer.className = 'portrait-sprite-layer';
    layer.setAttribute('aria-hidden', 'true');
    for (const [index, [left, top, w, h, period, phase]] of patches.entries()) {
      const part = document.createElement('span');
      part.className = 'portrait-sprite';
      part.dataset.part = index === 0 ? 'person' : 'companion';
      part.style.left = left / width * 100 + '%';
      part.style.top = top / height * 100 + '%';
      part.style.width = w / width * 100 + '%';
      part.style.height = h / height * 100 + '%';
      part.style.setProperty('--sprite-frames', spriteFrames);
      part.style.backgroundSize = (spriteFrames + 1) * 100 + '% 100%';
      const url = new URL('./art/portrait-sprites/' + item.symbol.toLowerCase() + '-' + index + '.webp', import.meta.url);
      part.style.backgroundImage = 'url("' + url.href + '")';
      part.style.animationDuration = period + 'ms';
      part.style.animationDelay = -phase + 'ms';
      layer.append(part);
    }
    active = {item, layer};
    item.figure.append(layer);
    item.figure.setAttribute('data-moving', '');
    updateButton(item);
  }

  function refresh() {
    const figure = !reduced.matches && !document.hidden && !root.closest('[hidden]') &&
      root.hasAttribute('data-single') ? root.querySelector('.asset-guide:not([hidden]) .asset-portrait') : null;
    const item = items.get(figure);
    const sprite = sprites[item?.symbol];
    const bounds = figure?.getBoundingClientRect();
    if (!sprite || paused.has(item.symbol) || !item.image.complete || item.image.dataset.fallback ||
        item.image.naturalWidth !== sprite[0] || item.image.naturalHeight !== sprite[1] ||
        !bounds?.width || bounds.bottom <= 0 || bounds.top >= innerHeight) {
      stop();
      return;
    }
    if (active?.item !== item) {
      stop();
      start(item, sprite);
    }
    // Match the original's object-fit rectangle, including letterboxing.
    const scale = Math.min(item.image.clientWidth / sprite[0], item.image.clientHeight / sprite[1]);
    active.layer.style.width = sprite[0] * scale + 'px';
    active.layer.style.height = sprite[1] * scale + 'px';
  }

  for (const figure of root.querySelectorAll('.asset-portrait')) {
    const symbol = figure.dataset.character;
    const button = figure.nextElementSibling;
    if (!sprites[symbol] || !button?.matches('button[data-portrait-play]')) continue;
    const item = {figure, image:figure.querySelector('img'), button, symbol};
    items.set(figure, item);
    button.addEventListener('click', () => {
      if (active?.item === item) paused.add(symbol);
      else {
        paused.delete(symbol);
        if (!root.hasAttribute('data-single')) {
          location.hash = 'profiles/' + encodeURIComponent(symbol);
          addEventListener('hashchange', () => {
            figure.scrollIntoView({block:'center'});
            refresh();
          }, {once:true});
          return;
        }
        const bounds = figure.getBoundingClientRect();
        if (bounds.bottom <= 0 || bounds.top >= innerHeight) figure.scrollIntoView({block:'center'});
      }
      refresh();
    });
    updateButton(item);
  }

  const observer = new MutationObserver(refresh);
  const section = root.closest('#profiles');
  if (section) observer.observe(section, {attributes:true, attributeFilter:['hidden']});
  root.addEventListener('load', refresh, true);
  reduced.addEventListener('change', () => {
    refresh();
    for (const item of items.values()) updateButton(item);
  });
  document.addEventListener('visibilitychange', refresh);
  addEventListener('hashchange', refresh);
  addEventListener('resize', refresh);
  addEventListener('scroll', refresh, {passive:true});
  refresh();
}
