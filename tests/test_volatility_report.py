import copy,unittest
from math import log,sqrt
from statistics import stdev
from ci.volatility_report import compute,report,metrics
import test_return_windows

class VolatilityTests(unittest.TestCase):
    def test_formula_counts_flat_and_invalid(self):
        values=[100.]*29+[105.,99.75]
        m=metrics(values)
        logs=[0.]*28+[log(1.05),log(.95)]
        self.assertAlmostEqual(m['daily'],stdev(logs))
        self.assertAlmostEqual(m['annual'],stdev(logs)*sqrt(365))
        self.assertEqual(m['up'],1)
        self.assertEqual(m['down'],1)
        self.assertAlmostEqual(m['worst'],-.05)
        self.assertAlmostEqual(m['change'],-.0025)
        self.assertEqual(metrics([100.]*31)['daily'],0)
        for bad in ([100.]*30,[100.]*30+[0.],[100.]*30+[float('nan')],[True]*31):
            self.assertIsNone(metrics(bad))
    def test_aligned_and_bilingual_report(self):
        market,syms=test_return_windows.ReturnWindowsTests().fixture()
        r=compute(market)
        self.assertEqual(len(r['rows']),12)
        self.assertEqual(r['any_down'],11)
        for lang in ('ja','en'):
            page=report(market,lang)
            self.assertIn('data-volatility-count="12"',page)
            self.assertEqual(page.count('data-volatility-symbol='),12)
            self.assertIn('CryptoKeyhole · CC BY 4.0',page)
            self.assertIn('σ×√365',page)
        missing=copy.deepcopy(market)
        missing['history'][syms[0]]['rows'].pop(-2)
        missing['history'][syms[1]]['rows'].append(missing['history'][syms[1]]['rows'][-1])
        missing['history'][syms[2]]['display_only']=True
        self.assertIsNone(compute(missing))
        self.assertEqual(report(missing,'ja'),'')
