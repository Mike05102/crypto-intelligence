// Compare immediate hypothetical round trips of the same quantity, in JPY.
export function roundTripCost(buy, sell, buyFee, sellFee) {
  if (![buy, sell, buyFee, sellFee].every(Number.isFinite) ||
      buy <= 0 || sell <= 0 || buy > 1e12 || sell > 1e12 ||
      buyFee <= -100 || buyFee > 100 || sellFee <= -100 || sellFee > 100) {
    return null;
  }
  return buy - sell + buy * buyFee / 100 + sell * sellFee / 100;
}
export function quoteComparison(routeA, routeB) {
  const a = roundTripCost(...routeA);
  const b = roundTripCost(...routeB);
  return a === null || b === null ? null : { a, b, difference: Math.abs(a - b) };
}
function bind(root, language) {
  const controls = root.querySelector('[data-cost-controls]');
  const result = root.querySelector('[data-cost-result]');
  const keys = ['buy', 'sell', 'buy-fee', 'sell-fee'];
  const routes = Array.from(root.querySelectorAll('[data-cost-route]'));
  if (!controls || !result || routes.length !== 2) return;
  const ja = language === 'ja';
  const formatter = new Intl.NumberFormat(ja ? 'ja-JP' : 'en-US', {
    style: 'decimal', minimumFractionDigits: 2, maximumFractionDigits: 2
  });
  const money = n => ja ? formatter.format(n) + '円' : '¥' + formatter.format(n);
  const calculate = () => {
    const values = routes.map(route => keys.map(key => {
      const input = route.querySelector('[data-cost-field="' + key + '"]');
      return input && input.validity.valid ? input.valueAsNumber : NaN;
    }));
    const comparison = quoteComparison(...values);
    if (!comparison) {
      result.textContent = ja ? '入力を確認してください。購入額・売却額は正の数が必要です。' :
        'Check your entries. Gross buy and sell amounts must be positive.';
      return;
    }
    const { a, b, difference } = comparison;
    result.textContent = 'A: ' + money(a) + ' / B: ' + money(b) + ' / ' +
      (ja ? '差: ' : 'Difference: ') + money(difference);
  };
  controls.addEventListener('input', calculate);
  calculate();
  controls.hidden = false;
}
if (typeof document !== 'undefined') {
  for (const root of document.querySelectorAll('.quote-cost')) bind(root, document.documentElement.lang);
}
