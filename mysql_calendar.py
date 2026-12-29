from datetime import date, datetime

import pymysql

from config_store import validate_mysql_settings


CALENDAR_QUERY = """
    SELECT DATE(a.nextdate) AS date,
           COALESCE(c.name, 'ไม่ระบุคลินิก') AS clinic_name,
           COUNT(*) AS count
    FROM oapp a
    LEFT JOIN clinic c ON c.clinic = a.clinic
    WHERE a.nextdate IS NOT NULL
      AND a.nextdate >= %s
      AND a.nextdate < %s
    GROUP BY DATE(a.nextdate), a.clinic, c.name
    ORDER BY DATE(a.nextdate), c.name
"""


def _connect(settings):
    mysql = validate_mysql_settings(settings)
    return pymysql.connect(
        host=mysql['MYSQL_HOST'],
        user=mysql['MYSQL_USER'],
        password=mysql['MYSQL_PASSWORD'],
        database=mysql['MYSQL_DATABASE'],
        charset='utf8mb4',
        connect_timeout=5,
        read_timeout=15,
        write_timeout=5,
    )


def test_mysql_connection(settings):
    connection = _connect(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT a.nextdate, c.name '
                'FROM oapp a '
                'LEFT JOIN clinic c ON c.clinic = a.clinic '
                'LIMIT 0'
            )
    finally:
        connection.close()


def fetch_month_appointments(settings, year, month):
    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    connection = _connect(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute(CALENDAR_QUERY, (start_date, end_date))
            rows = cursor.fetchall()
    finally:
        connection.close()

    appointments = {}
    for appointment_date, clinic_name, count in rows:
        if isinstance(appointment_date, datetime):
            date_key = appointment_date.date().isoformat()
        elif isinstance(appointment_date, date):
            date_key = appointment_date.isoformat()
        else:
            date_key = str(appointment_date)[:10]

        clinic_name = clinic_name or 'ไม่ระบุคลินิก'
        count = int(count)
        day = appointments.setdefault(
            date_key,
            {'total': 0, 'clinics': []},
        )
        day['total'] += count
        day['clinics'].append({
            'clinic_name': str(clinic_name),
            'count': count,
        })
    return appointments
