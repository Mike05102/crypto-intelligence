import unittest
from unittest.mock import patch

from ci.market import get
from ci.sources import FSA, STALE_BLOCKS, require_approved


class Sources(unittest.TestCase):
    def test_unknown_sources_are_rejected_before_network_or_cache_access(self):
        with patch('ci.market.download') as download:
            for source in ('https://api.coin.z.com/public/v1/ticker',
                           'https://api.bitflyer.com/v1/markets',
                           FSA + '?alternate=true'):
                with self.subTest(source=source), self.assertRaises(ValueError):
                    get(source)
            download.assert_not_called()

    def test_approved_sources(self):
        for url in (FSA, STALE_BLOCKS):
            require_approved(url)
