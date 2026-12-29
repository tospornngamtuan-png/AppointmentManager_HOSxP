import sys
import unittest
from unittest.mock import Mock, patch

import desktop_app


class DesktopAppTests(unittest.TestCase):
    def test_worker_launches_same_executable_in_frozen_build(self):
        with patch.object(desktop_app.sys, 'frozen', True, create=True):
            self.assertEqual(
                desktop_app.worker_command('--bot-worker'),
                [sys.executable, '--bot-worker'],
            )

    def test_worker_launches_source_script_during_development(self):
        with patch.object(desktop_app.sys, 'frozen', False, create=True):
            command = desktop_app.worker_command('--sync-worker')

        self.assertEqual(command[0], sys.executable)
        self.assertTrue(command[1].endswith('desktop_app.py'))
        self.assertEqual(command[2], '--sync-worker')

    def test_settings_button_opens_settings_tab(self):
        app = desktop_app.AppointmentManager.__new__(
            desktop_app.AppointmentManager,
        )
        app.tabs = Mock()
        app.settings_tab = object()

        app.open_settings()

        app.tabs.select.assert_called_once_with(app.settings_tab)

    def test_settings_help_covers_each_setting_key_and_credential_source(self):
        for key, _, _ in desktop_app.SETTING_FIELDS:
            with self.subTest(key=key):
                self.assertIn(key, desktop_app.SETTINGS_HELP_TEXT)

        self.assertIn('SYNC_TOKEN', desktop_app.SETTINGS_HELP_TEXT)
        self.assertIn('BOT_API_TOKEN', desktop_app.SETTINGS_HELP_TEXT)
        self.assertIn('Developer Mode', desktop_app.SETTINGS_HELP_TEXT)


if __name__ == '__main__':
    unittest.main()
