import json
import unittest
from copy import deepcopy
from ci.search_pages import recovery_regime_evidence
from ci.signals import HOLDOUT_START, DAY, RULES


def period(matched, control, up_interval, down_interval):
    def group(values):
        count, up, down = values
        return {'count': count, 'tails': {
            10: {'up': {'hits': up, 'rate': up/count}},
            20: {'down': {'hits': down, 'rate': down/count}},
        }}
    return {'matched': group(matched), 'comparison': group(control),
            'contrasts': {
                10: {'up': {'rate_difference': matched[1]/matched[0]-control[1]/control[0],
                            'difference_adjusted_interval': up_interval}},
                20: {'down': {'rate_difference': matched[2]/matched[0]-control[2]/control[0],
                              'difference_adjusted_interval': down_interval}}
            }}


def fixture():
    return {'split': HOLDOUT_START, 'cutoff': HOLDOUT_START + 30*DAY,
            'multiple_comparisons': {'method': 'bonferroni_wilson', 'alpha': .05},
            'minimum_per_group_per_period': 10,
            'patterns': [{'rules':['CI-S06'], 'horizons': [{'hours':168,
                'early': period((100, 6, 2), (200, 24, 8), [-.2,.1], [-.1,.1]),
                'late': period((20, 12, 1), (100, 10, 3), [-.01,.8], [-.2,.3])}]}]}


class RecoveryEvidenceTests(unittest.TestCase):
    def test_fixed_two_period_comparison_and_negative_result(self):
        study = fixture()
        before = deepcopy(study)
        for lang in ('ja', 'en'):
            html = recovery_regime_evidence(study, RULES, lang)
            self.assertIn('recovery-holdout-evidence', html)
            self.assertIn('6/100 (6.00%)', html)
            self.assertIn('24/200 (12.00%)', html)
            self.assertIn('12/20 (60.00%)', html)
            self.assertIn('10/100 (10.00%)', html)
            self.assertIn('-6.00', html)
            self.assertIn('+50.00', html)
            self.assertIn('1/20 (5.00%)', html)
            self.assertIn('3/100 (3.00%)', html)
            self.assertIn('/spike-research.json', html)
            self.assertIn('Bonferroni', html)
            self.assertIn('0を含みます' if lang == 'ja' else 'contains zero', html)
            self.assertIn('符号が逆転' if lang == 'ja' else 'changed sign', html)
            self.assertEqual(html, recovery_regime_evidence(json.loads(json.dumps(study)), RULES, lang))
        self.assertEqual(study, before)

    def test_missing_inconsistent_or_unadjusted_data_not_rendered(self):
        bad = fixture(); bad['patterns'][0]['horizons'][0]['late']['matched']['count'] = 0
        self.assertEqual(recovery_regime_evidence(bad, RULES, 'ja'), '')
        bad = fixture(); bad['patterns'][0]['horizons'][0]['early']['contrasts'][10]['up']['rate_difference'] = .9
        self.assertEqual(recovery_regime_evidence(bad, RULES, 'ja'), '')
        bad = fixture(); bad['patterns'][0]['horizons'][0]['late']['matched']['tails'][10]['up']['rate'] = .9
        self.assertEqual(recovery_regime_evidence(bad, RULES, 'ja'), '')
        bad = fixture(); bad['patterns'][0]['horizons'][0]['early']['contrasts'][10]['up']['difference_adjusted_interval'] = [.1,.2]
        self.assertEqual(recovery_regime_evidence(bad, RULES, 'ja'), '')
        bad = fixture(); bad['multiple_comparisons']['method'] = 'other'
        self.assertEqual(recovery_regime_evidence(bad, RULES, 'ja'), '')
        self.assertEqual(recovery_regime_evidence(fixture(), {}, 'ja'), '')

    def test_small_group_and_replicated_direction_are_explicit(self):
        bad = fixture(); bad['minimum_per_group_per_period'] = 30
        self.assertIn('標本数を満たしていません', recovery_regime_evidence(bad, RULES, 'ja'))
        stable = fixture(); stable['patterns'][0]['horizons'][0]['early'] = period(
            (100, 20, 2), (200, 10, 8), [.01,.4], [-.1,.1])
        stable['patterns'][0]['horizons'][0]['late']['contrasts'][10]['up']['difference_adjusted_interval'] = [.1,.8]
        self.assertIn('meeting this comparison’s replication criterion', recovery_regime_evidence(stable, RULES, 'en'))


if __name__ == '__main__':
    unittest.main()
