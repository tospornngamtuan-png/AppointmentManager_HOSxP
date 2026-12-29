import tempfile
import unittest
from pathlib import Path

from dotenv import dotenv_values

from config_store import (
    save_mysql_settings,
    save_settings,
    validate_sync_settings,
    validate_bot_settings,
)


class ConfigStoreTests(unittest.TestCase):
    def test_saves_bot_settings_and_preserves_unrelated_values(self):
        settings = {
            'APPS_SCRIPT_WEB_APP_URL': 'https://script.google.com/macros/s/test/exec',
            'CALENDAR_WEBSITE_URL': 'https://calendar.example.com/',
            'APPS_SCRIPT_BOT_TOKEN': 'test-api-token',
            'DISCORD_BOT_TOKEN': 'test-discord-token',
            'DISCORD_GUILD_ID': '123456',
            'DISCORD_CHANNEL_ID': '789012',
        }
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            env_file.write_text('CUSTOM_SETTING=keep-me\n', encoding='utf-8')

            save_settings(settings, env_file)
            saved = dotenv_values(str(env_file))

        self.assertEqual(saved['CUSTOM_SETTING'], 'keep-me')
        self.assertEqual(saved['APPS_SCRIPT_BOT_TOKEN'], 'test-api-token')
        self.assertEqual(saved['DISCORD_BOT_TOKEN'], 'test-discord-token')
        self.assertEqual(saved['CALENDAR_WEBSITE_URL'], 'https://calendar.example.com/')

    def test_calendar_website_url_is_optional_but_must_be_http_or_https(self):
        settings = {'CALENDAR_WEBSITE_URL': ''}
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            save_settings(settings, env_file)

            settings['CALENDAR_WEBSITE_URL'] = 'javascript:alert(1)'
            with self.assertRaises(ValueError):
                save_settings(settings, env_file)

    def test_bot_requires_mysql_settings_for_direct_calendar_queries(self):
        settings = {
            'APPS_SCRIPT_WEB_APP_URL': 'https://script.google.com/macros/s/test/exec',
            'APPS_SCRIPT_BOT_TOKEN': 'test-api-token',
            'DISCORD_BOT_TOKEN': 'test-discord-token',
            'DISCORD_GUILD_ID': '123456',
            'DISCORD_CHANNEL_ID': '789012',
        }
        with self.assertRaisesRegex(ValueError, 'MYSQL_HOST'):
            validate_bot_settings(settings)

        settings.update({
            'MYSQL_HOST': 'db.local',
            'MYSQL_USER': 'calendar',
            'MYSQL_DATABASE': 'appointments',
        })
        validate_bot_settings(settings)

    def test_rejects_invalid_ids_and_partial_mysql_configuration(self):
        settings = {
            'APPS_SCRIPT_WEB_APP_URL': 'https://script.google.com/macros/s/test/exec',
            'APPS_SCRIPT_BOT_TOKEN': 'test-api-token',
            'DISCORD_BOT_TOKEN': 'test-discord-token',
            'DISCORD_GUILD_ID': 'not-a-number',
            'DISCORD_CHANNEL_ID': '789012',
        }
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            with self.assertRaises(ValueError):
                save_settings(settings, env_file)

            settings['DISCORD_GUILD_ID'] = '123456'
            settings['MYSQL_HOST'] = 'db.local'
            save_settings(settings, env_file)
            with self.assertRaises(ValueError):
                validate_sync_settings(settings)

    def test_allows_mysql_without_password_when_other_sync_values_are_set(self):
        settings = {
            'APPS_SCRIPT_WEB_APP_URL': 'https://script.google.com/macros/s/test/exec',
            'APPS_SCRIPT_BOT_TOKEN': 'test-api-token',
            'DISCORD_BOT_TOKEN': 'test-discord-token',
            'DISCORD_GUILD_ID': '123456',
            'DISCORD_CHANNEL_ID': '789012',
            'MYSQL_HOST': 'db.local',
            'MYSQL_USER': 'calendar',
            'MYSQL_DATABASE': 'appointments',
            'APPS_SCRIPT_SYNC_TOKEN': 'test-sync-token',
            'MYSQL_PASSWORD': '',
        }
        with tempfile.TemporaryDirectory() as directory:
            save_settings(settings, Path(directory) / '.env')

    def test_saves_mysql_only_without_overwriting_other_settings(self):
        settings = {
            'MYSQL_HOST': 'db.local',
            'MYSQL_USER': 'calendar',
            'MYSQL_PASSWORD': '',
            'MYSQL_DATABASE': 'appointments',
        }
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            env_file.write_text(
                'DISCORD_BOT_TOKEN="preserve-me"\nCUSTOM_SETTING=keep-me\n',
                encoding='utf-8',
            )

            save_mysql_settings(settings, env_file)
            saved = dotenv_values(str(env_file))

        self.assertEqual(saved['MYSQL_HOST'], 'db.local')
        self.assertEqual(saved['MYSQL_PASSWORD'], '')
        self.assertEqual(saved['DISCORD_BOT_TOKEN'], 'preserve-me')
        self.assertEqual(saved['CUSTOM_SETTING'], 'keep-me')


if __name__ == '__main__':
    unittest.main()
