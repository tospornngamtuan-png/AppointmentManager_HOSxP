import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import discord_bot


class DiscordBotTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            'appointments': {
                '2024-02-01': {
                    'total': 5,
                    'clinics': [
                        {'clinic_name': 'clinic_b', 'count': 2},
                        {'clinic_name': 'clinic_a', 'count': 3},
                    ],
                },
            },
            'holidayOverrides': {'2024-02-01': 'OFF'},
        }

    def test_calendar_has_one_weekly_date_select_with_every_day_available(self):
        self.assertEqual(len(discord_bot.get_month_dates(2, 2024)), 29)

        for month, year in ((2, 2024), (12, 2026)):
            view = discord_bot.CalendarView(month, year, self.data)
            selectors = [
                item for item in view.children
                if isinstance(item, (discord_bot.WeekSelect, discord_bot.DaySelect))
            ]
            self.assertEqual(len(selectors), 1)
            self.assertIsInstance(selectors[0], discord_bot.WeekSelect)

            available_dates = []
            for week_index in range(len(view.weeks)):
                view.show_week_days(week_index)
                selectors = [
                    item for item in view.children
                    if isinstance(item, (discord_bot.WeekSelect, discord_bot.DaySelect))
                ]
                self.assertEqual(len(selectors), 1)
                self.assertIsInstance(selectors[0], discord_bot.DaySelect)
                self.assertLessEqual(len(selectors[0].options), 25)
                available_dates.extend(
                    option.value
                    for option in selectors[0].options
                    if option.value != discord_bot.WEEK_MENU_VALUE
                )
            self.assertEqual(
                available_dates,
                discord_bot.get_month_dates(month, year),
            )

        embed = discord_bot.build_calendar_embed(2, 2024, self.data)
        self.assertIn('01* 5', embed.description)
        table_lines = embed.description.splitlines()[1:-1]
        self.assertEqual(len({len(line) for line in table_lines}), 1)
        self.assertTrue(table_lines[0].startswith('┌'))

    def test_day_embed_shows_clinics_in_count_order_and_holiday(self):
        embed = discord_bot.build_day_embed('2024-02-01', self.data)

        self.assertTrue(embed.fields[0].value.startswith('5'))
        self.assertLess(
            embed.description.index('clinic_a'),
            embed.description.index('clinic_b'),
        )
        self.assertTrue(any(field.value == 'OFF' for field in embed.fields))

    def test_holiday_save_validates_date_and_calls_api(self):
        with patch.object(
            discord_bot,
            'apps_script_request',
            return_value={'status': 'success'},
        ) as request:
            discord_bot.save_holiday('2026-03-03', 'OFF')

        request.assert_called_once_with(
            'bot_save_holiday',
            date='2026-03-03',
            description='OFF',
        )
        with self.assertRaises(RuntimeError):
            discord_bot.save_holiday('2026-02-30', 'OFF')

    def test_calendar_data_comes_from_mysql_without_apps_script_request(self):
        mysql_settings = {
            'MYSQL_HOST': 'db.local',
            'MYSQL_USER': 'calendar',
            'MYSQL_PASSWORD': '',
            'MYSQL_DATABASE': 'appointments',
        }
        appointments = {
            '2026-03-03': {
                'total': 4,
                'clinics': [{'clinic_name': 'clinic_a', 'count': 4}],
            },
        }
        with patch.object(
            discord_bot,
            'MYSQL_SETTINGS',
            mysql_settings,
        ), patch.object(
            discord_bot,
            'fetch_month_appointments',
            return_value=appointments,
        ) as fetch, patch.object(discord_bot, 'apps_script_request') as request:
            data = discord_bot.fetch_calendar_data(3, 2026)

        fetch.assert_called_once_with(mysql_settings, 2026, 3)
        request.assert_not_called()
        self.assertEqual(data['appointments'], appointments)
        self.assertEqual(data['holidayOverrides'], {})

    def test_mysql_errors_are_reported_as_calendar_fetch_errors(self):
        with patch.object(
            discord_bot,
            'fetch_month_appointments',
            side_effect=discord_bot.pymysql.MySQLError('unavailable'),
        ):
            with self.assertRaisesRegex(RuntimeError, 'MySQL'):
                discord_bot.fetch_calendar_data(3, 2026)

    def test_interactions_are_limited_to_configured_channel(self):
        with patch.object(discord_bot, 'GUILD_ID', 10), patch.object(
            discord_bot, 'CHANNEL_ID', 20
        ):
            self.assertTrue(discord_bot.is_allowed_interaction(
                SimpleNamespace(guild_id=10, channel_id=20)
            ))
            self.assertFalse(discord_bot.is_allowed_interaction(
                SimpleNamespace(guild_id=10, channel_id=21)
            ))

    def test_commands_are_slash_only(self):
        names = {command.name for command in discord_bot.bot.tree.get_commands()}

        self.assertEqual(names, {'start', 'calendar', 'edit'})
        self.assertFalse(discord_bot.bot.intents.message_content)

    def test_calendar_uses_bangkok_offset_without_system_timezone_database(self):
        self.assertEqual(
            discord_bot.BANGKOK_TIMEZONE.utcoffset(None),
            timedelta(hours=7),
        )

    def test_tomorrow_reminder_includes_counts_and_command_help(self):
        tomorrow = discord_bot.get_tomorrow_date(date(2026, 12, 31))
        self.assertEqual(tomorrow, date(2027, 1, 1))

        data = {
            'appointments': {
                '2027-01-01': {
                    'total': 7,
                    'clinics': [{'clinic_name': 'clinic_a', 'count': 7}],
                },
            },
            'holidayOverrides': {},
        }
        embed = discord_bot.build_tomorrow_reminder_embed(tomorrow, data)
        self.assertIn('01/01/2570', embed.title)
        self.assertTrue(embed.fields[0].value.startswith('7'))
        help_text = embed.fields[-1].value
        self.assertIn('/start', help_text)
        self.assertIn('/calendar', help_text)
        self.assertIn('/edit', help_text)

    def test_start_view_has_tomorrow_button_and_reminder_runs_at_1500(self):
        self.assertEqual(len(discord_bot.StartView().children), 3)
        self.assert_calendar_website_button(discord_bot.StartView())
        self.assertEqual(discord_bot.DAILY_REMINDER_TIME.hour, 15)
        self.assertEqual(discord_bot.DAILY_REMINDER_TIME.minute, 0)
        self.assertEqual(
            discord_bot.DAILY_REMINDER_TIME.utcoffset(),
            timedelta(hours=7),
        )

    def test_calendar_website_button_is_disabled_until_url_is_configured(self):
        with patch.object(discord_bot, 'CALENDAR_WEBSITE_URL', ''):
            disabled_view = discord_bot.CalendarWebsiteView()
            disabled_button = disabled_view.children[0]
            self.assertTrue(disabled_button.disabled)
            self.assertIsNone(disabled_button.url)

        website_url = 'https://calendar.example.com/'
        with patch.object(discord_bot, 'CALENDAR_WEBSITE_URL', website_url):
            enabled_view = discord_bot.CalendarWebsiteView()
            enabled_button = enabled_view.children[0]
            self.assertFalse(enabled_button.disabled)
            self.assertEqual(enabled_button.url, website_url)
            self.assertEqual(enabled_button.style, discord_bot.discord.ButtonStyle.link)

    def test_calendar_result_views_include_website_button(self):
        with patch.object(discord_bot, 'CALENDAR_WEBSITE_URL', ''):
            calendar_view = discord_bot.CalendarView(2, 2024, self.data)
            self.assert_calendar_website_button(calendar_view)

    def assert_calendar_website_button(self, view):
        buttons = [
            item for item in view.children
            if isinstance(item, discord_bot.discord.ui.Button)
            and item.label == 'เปิดปฏิทินบนเว็บไซต์'
        ]
        self.assertEqual(len(buttons), 1)


if __name__ == '__main__':
    unittest.main()
