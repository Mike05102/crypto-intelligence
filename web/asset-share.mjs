const canonical = document.querySelector('link[rel="canonical"]').href;
const japanese = document.documentElement.lang === 'ja';
const share = document.getElementById('asset-share');
const copy = document.getElementById('asset-copy');
const status = document.getElementById('asset-shared');

function manualLink() {
  const field = document.createElement('input');
  field.type = 'url';
  field.readOnly = true;
  field.value = canonical;
  field.setAttribute('aria-label', japanese ? '共有用リンク' : 'Link to share');
  status.replaceChildren(field);
  field.focus();
  field.select();
}

share.hidden = !navigator.share;
share.addEventListener('click', async () => {
  try {
    await navigator.share({title:document.title, url:canonical});
  } catch (error) {
    if (error.name !== 'AbortError') manualLink();
  }
});

copy.hidden = false;
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(canonical);
    status.textContent = japanese ? 'リンクをコピーしました' : 'Link copied';
  } catch {
    manualLink();
  }
});
