import unittest
from datetime import date
from unittest.mock import MagicMock, patch

from mysql_calendar import fetch_month_appointments, test_mysql_connection


MYSQL_SETTINGS = {
    'MYSQL_HOST': 'db.local',
    'MYSQL_USER': 'calendar',
    'MYSQL_PASSWORD': '',
    'MYSQL_DATABASE': 'appointments',
}


class MySQLCalendarTests(unittest.TestCase):
    def test_fetches_month_and_groups_counts_by_date_and_clinic(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [
            (date(2026, 12, 4), 'คลินิก ก', 2),
            (date(2026, 12, 4), 'คลินิก ข', 3),
        ]

        with patch('mysql_calendar.pymysql.connect', return_value=connection) as connect:
            appointments = fetch_month_appointments(MYSQL_SETTINGS, 2026, 12)

        self.assertEqual(
            appointments['2026-12-04'],
            {
                'total': 5,
                'clinics': [
                    {'clinic_name': 'คลินิก ก', 'count': 2},
                    {'clinic_name': 'คลินิก ข', 'count': 3},
                ],
            },
        )
        self.assertEqual(
            cursor.execute.call_args.args[1],
            (date(2026, 12, 1), date(2027, 1, 1)),
        )
        connect.assert_called_once()
        connection.close.assert_called_once()

    def test_rejects_invalid_month_before_connecting(self):
        with patch('mysql_calendar.pymysql.connect') as connect:
            with self.assertRaises(ValueError):
                fetch_month_appointments(MYSQL_SETTINGS, 2026, 13)

        connect.assert_not_called()

    def test_connection_test_checks_calendar_tables_and_closes(self):
        connection = MagicMock()

        with patch('mysql_calendar.pymysql.connect', return_value=connection):
            test_mysql_connection(MYSQL_SETTINGS)

        query = connection.cursor.return_value.__enter__.return_value.execute.call_args.args[0]
        self.assertIn('FROM oapp', query)
        self.assertIn('LEFT JOIN clinic', query)
        connection.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
