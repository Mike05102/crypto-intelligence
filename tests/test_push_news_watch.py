from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import Mock

from ci.push_news_watch import recover_if_stale


class PushNewsWatchTests(unittest.TestCase):
    now = datetime(2026, 12, 24, 8, 12, tzinfo=timezone.utc)

    def index(self, age):
        return {'checked_at': (self.now - timedelta(minutes=age)).isoformat()}

    def test_recent_does_not_even_call_actions(self):
        for age in (0, 30, 64.99):
            run, dispatch = Mock(), Mock()
            self.assertEqual(recover_if_stale(self.index(age), self.now, run=run, dispatch=dispatch), 'recent')
            run.assert_not_called()
            dispatch.assert_not_called()

    def test_expired_or_invalid_requests_latest_main_watchdog_only(self):
        for index in (self.index(65), self.index(80), self.index(-1), {}):
            run, dispatch = Mock(return_value='[{"status":"completed"}]'), Mock()
            self.assertEqual(recover_if_stale(index, self.now, run=run, dispatch=dispatch), 'requested')
            self.assertIn('news.yml', run.call_args.args[0])
            dispatch.assert_called_once_with([
                'gh', 'workflow', 'run', 'news.yml', '--repo', 'Mike05102/crypto-intelligence',
                '--ref', 'main', '-f', 'watchdog=true'
            ], timeout=20)

    def test_pending_jobs_or_uncertain_status_dont_dispatch(self):
        for state in ('queued', 'in_progress', 'requested', 'waiting', 'pending', None):
            run, dispatch = Mock(return_value=json.dumps([{'status': state}])), Mock()
            self.assertEqual(recover_if_stale(self.index(80), self.now, run=run, dispatch=dispatch), 'already_running')
            dispatch.assert_not_called()

    def test_failed_status_check_is_not_permission_to_dispatch(self):
        run, dispatch = Mock(side_effect=RuntimeError('API error')), Mock()
        with self.assertRaises(RuntimeError):
            recover_if_stale(self.index(80), self.now, run=run, dispatch=dispatch)
        dispatch.assert_not_called()
