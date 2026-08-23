import importlib.util
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

spec = importlib.util.spec_from_file_location('family_planner_app', ROOT / 'backend' / 'app.py')
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)


class CalendarAuthPersistenceTests(unittest.TestCase):
    def test_calendar_tokens_are_persisted_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir) / 'calendar_tokens.json'
            app_module.CALENDAR_TOKENS_PATH = temp_path

            tokens = {'access_token': 'abc', 'refresh_token': 'def'}
            app_module.save_calendar_tokens(tokens)

            loaded = app_module.load_calendar_tokens()

            self.assertEqual(loaded['access_token'], 'abc')
            self.assertEqual(loaded['refresh_token'], 'def')

    def test_filter_events_for_today_only(self):
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)
        yesterday = today - timedelta(days=1)

        events = [
            {'summary': 'Today event', 'start': {'dateTime': datetime.combine(today, datetime.min.time()).isoformat() + 'Z'}},
            {'summary': 'Tomorrow event', 'start': {'dateTime': datetime.combine(tomorrow, datetime.min.time()).isoformat() + 'Z'}},
            {'summary': 'Yesterday event', 'start': {'dateTime': datetime.combine(yesterday, datetime.min.time()).isoformat() + 'Z'}}
        ]

        filtered = app_module.filter_events_for_today(events)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]['summary'], 'Today event')

    def test_filter_events_for_today_accepts_string_start_values(self):
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)

        events = [
            {'summary': 'Today event', 'start': datetime.combine(today, datetime.min.time()).isoformat() + 'Z'},
            {'summary': 'Tomorrow event', 'start': datetime.combine(tomorrow, datetime.min.time()).isoformat() + 'Z'}
        ]

        filtered = app_module.filter_events_for_today(events)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]['summary'], 'Today event')

    def test_filter_events_for_week_range(self):
        today = datetime.now().date()
        in_week = today + timedelta(days=3)
        outside_week = today + timedelta(days=8)

        events = [
            {'summary': 'In week', 'start': datetime.combine(in_week, datetime.min.time()).isoformat() + 'Z'},
            {'summary': 'Outside week', 'start': datetime.combine(outside_week, datetime.min.time()).isoformat() + 'Z'}
        ]

        filtered = app_module.filter_events_for_range(events, today, today + timedelta(days=6))

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]['summary'], 'In week')

    def test_get_valid_google_access_token_refreshes_expired_token(self):
        tokens = {
            'access_token': 'expired-token',
            'refresh_token': 'refresh-token',
            'expires_at': int(time.time()) - 60,
        }

        with patch.object(app_module, 'refresh_google_tokens', return_value={'access_token': 'new-token', 'expires_in': 3600}) as mock_refresh:
            with patch.object(app_module, 'save_calendar_tokens') as mock_save:
                token = app_module.get_valid_google_access_token(tokens)

        self.assertEqual(token, 'new-token')
        mock_refresh.assert_called_once_with('refresh-token')
        mock_save.assert_called_once()

    def test_fetch_google_events_uses_time_range_for_google_query(self):
        with patch.object(app_module.requests, 'get') as mock_get:
            mock_get.return_value.raise_for_status.return_value = None
            mock_get.return_value.json.return_value = {
                'items': [
                    {
                        'id': '1',
                        'summary': 'Test event',
                        'start': {'dateTime': '2026-08-05T19:30:00+01:00'},
                        'end': {'dateTime': '2026-08-05T20:30:00+01:00'},
                    }
                ]
            }

            app_module.fetch_google_events('token', 'today')

        self.assertTrue(mock_get.called)
        url = mock_get.call_args.args[0]
        self.assertIn('timeMin=', url)
        self.assertIn('timeMax=', url)


if __name__ == '__main__':
    unittest.main()
