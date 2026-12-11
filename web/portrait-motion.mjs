import {blinkPoses} from './portrait-blink-poses.mjs';
import {mountCompanionMotion} from './portrait-regional-motion.mjs';

function svg(tag, attributes) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

function eyePaths(eyes) {
  return eyes.map(([x,y,width,height,skin,lash]) => {
    const a = x - width / 2;
    const b = x + width / 2;
    return {
      outline:'M' + a + ' ' + y + ' Q' + x + ' ' + (y - height) + ' ' + b + ' ' + y +
        ' Q' + x + ' ' + (y + height * .8) + ' ' + a + ' ' + y + 'Z',
      seam:'M' + a + ' ' + y + ' Q' + x + ' ' + (y + height / 3) + ' ' + b + ' ' + y,
      skin, lash, stroke:Math.max(1, width * .05),
    };
  });
}

function blink(symbol, width, height, eyes) {
  const drawn = blinkPoses[symbol];
  const layer = svg('svg', {viewBox:'0 0 ' + (drawn?.width ?? width) + ' ' + (drawn?.height ?? height),
    class:'portrait-blink', 'aria-hidden':'true'});
  const closed = svg('g', {class:'portrait-blink-closed'});
  const half = svg('g', {class:'portrait-blink-half'});
  if (drawn) {
    const name = 'portrait-lid-' + symbol;
    const gradient = svg('linearGradient', {id:name, x1:'0', y1:'0', x2:'0', y2:'1'});
    gradient.append(...drawn.skin.map((fill, index) => svg('stop', {offset:index, 'stop-color':fill})));
    const defs = svg('defs', {});
    defs.append(gradient);
    layer.append(defs);
    const fill = 'url(#' + name + ')';
    const stroke = drawn.height > 600 ? 2.8 : 1.1;
    for (const [outline, seam, mid] of drawn.eyes) {
      closed.append(svg('path',{d:outline,fill}),svg('path',{d:seam, fill:'none', stroke:drawn.lash,
        'stroke-width':stroke, 'stroke-linecap':'round'}));
      if (mid) half.append(svg('path',{d:mid,fill,stroke:drawn.lash,'stroke-width':stroke}));
    }
  } else {
    for (const {outline,seam,skin,lash,stroke} of eyePaths(eyes)) {
      closed.append(svg('path',{d:outline,fill:skin}),svg('path',{d:seam,fill:'none',
        'stroke':lash,'stroke-width':stroke,'stroke-linecap':'round'}));
    }
  }
  if (half.childElementCount) layer.append(half);
  layer.append(closed);
  return layer;
}

export function mountPortraitMotion(root) {
  return mountCompanionMotion(root, blink);
}
