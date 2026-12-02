import unittest

from ci.books import make_book, spread


def book(venue, observed, bids, asks, fee='0.001'):
    return make_book(venue, 'BTC', 'https://example.invalid', observed, observed,
                     ('0.1', '100', '0.1', fee), bids, asks)


class DepthComparison(unittest.TestCase):
    def test_walks_book_and_applies_both_fees(self):
        now = '2026-12-02T00:00:00+00:00'
        buy = book('buy', now, [], [('100', '50'), ('101', '50')])
        sell = book('sell', now, [('102', '100')], [])
        values = spread(buy, sell)['values']
        self.assertEqual(values['quantity'], 100)
        self.assertAlmostEqual(values['net_spread'], 10200 * .999 / (10050 * 1.001) - 1)

    def test_drops_inadequate_depth_and_mismatched_observation_time(self):
        now = '2026-12-02T00:00:00+00:00'
        buy = book('buy', now, [], [('100', '100')])
        self.assertIsNone(spread(buy, book('thin', now, [('102', '50')], [])))
        self.assertIsNone(spread(buy, book('later', '2026-12-02T00:00:06+00:00', [('102', '100')], [])))
