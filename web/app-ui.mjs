export const url = new URL(location.href);
if (url.searchParams.get('view') === 'rankings' && (!url.hash || /^#signals(?:\/[^/]+\/chart)?$/.test(url.hash))) {
  url.searchParams.delete('view');
  if (url.hash) url.hash = 'signals/market';
  window.history.replaceState(window.history.state, '', url);
}
let savedLanguage;
try { savedLanguage = localStorage.getItem('ci-language'); } catch {}
const requestedLanguage = url.searchParams.get('lang');
export const english = (requestedLanguage === 'en' || requestedLanguage === 'ja' ? requestedLanguage
  : document.documentElement.lang === 'en' ? 'en' : savedLanguage) === 'en';
export const t = (ja, en) => english ? en : ja;
export const locale = t('ja-JP', 'en-US');
export const $ = id => document.getElementById(id);
export const missing = t('未収録', 'Unavailable');
export const format = new Intl.NumberFormat(locale, {maximumSignificantDigits: 7});
export const percent = new Intl.NumberFormat(locale, {style: 'percent', maximumFractionDigits: 2});
export const jpy = value => value == null ? missing : '¥' + format.format(value);
export const pct = value => value == null ? missing : percent.format(value);
export const date = value => value ? new Date(value).toLocaleString(locale, {timeZone: 'Asia/Tokyo'}) + ' JST' : missing;

export function node(tag, text, style) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (style) element.className = style;
  return element;
}

export function link(text, href) {
  const anchor = node('a', text);
  anchor.href = href;
  return anchor;
}
