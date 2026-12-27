import {normalizeLegacyHome} from './canonical-home.mjs';
const canonical=normalizeLegacyHome(location.href,document.documentElement.lang);
export const url=canonical.url;
export const canonicalRedirectPending=canonical.crossRoute;
if(canonicalRedirectPending)location.replace(url.href);
else if(canonical.changed)window.history.replaceState(window.history.state,'',url);
export const english=canonical.language==='en';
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
