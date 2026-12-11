// Reuse the existing cleared backgrounds and animal sprites. Percentages are
// relative to the square original art so the character remains pixel-aligned.
const replacements = {
  SHIB: {sprite:'doge', ground:[214/510,150/510,296/510,360/510], animal:[.54,.36,.40,.606]},
  PEPE: {sprite:'plt', ground:[277/508,339/508,224/508,150/508], animal:[.62,.67,.33,.309]},
};

function layer(style, box, sprite) {
  const part = document.createElement('span');
  part.className = style;
  for (const [i,key] of ['left','top','width','height'].entries()) part.style[key] = (box[i] * 100) + '%';
  part.style.backgroundImage = 'url("' + new URL('./art/portrait-jumps/' + sprite + '.webp', import.meta.url).href + '")';
  return part;
}

export function addCompanion(figure, symbol) {
  const replacement = replacements[symbol];
  if (!replacement) return;
  const frame = document.createElement('div');
  frame.className = 'portrait-swap-frame';
  frame.dataset.companion = symbol === 'SHIB' ? 'shiba-inu' : 'frog';
  frame.setAttribute('aria-hidden','true');
  frame.append(layer('portrait-swap-ground', replacement.ground, symbol.toLowerCase()),
    layer('portrait-swap-animal', replacement.animal, replacement.sprite));
  figure.append(frame);
}
