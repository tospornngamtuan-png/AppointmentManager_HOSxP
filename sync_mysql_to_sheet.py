import os
from datetime import date, datetime
from decimal import Decimal

import pymysql
import requests
from dotenv import load_dotenv

from app_paths import ENV_FILE


def get_config():
    required = (
        'MYSQL_HOST',
        'MYSQL_USER',
        'MYSQL_PASSWORD',
        'MYSQL_DATABASE',
        'APPS_SCRIPT_WEB_APP_URL',
        'APPS_SCRIPT_SYNC_TOKEN',
    )
    missing = [key for key in required if key not in os.environ or
               (key != 'MYSQL_PASSWORD' and not os.environ[key].strip())]
    if missing:
        names = ', '.join(missing)
        raise RuntimeError(
            f'Missing configuration: {names}. '
            'Copy .env.example to .env and fill in the values, or set them as environment variables.'
        )

    return {
        'db': {
            'host': os.environ['MYSQL_HOST'],
            'user': os.environ['MYSQL_USER'],
            'password': os.environ['MYSQL_PASSWORD'],
            'database': os.environ['MYSQL_DATABASE'],
            'charset': 'utf8mb4',
        },
        'web_app_url': os.environ['APPS_SCRIPT_WEB_APP_URL'],
        'secret_token': os.environ['APPS_SCRIPT_SYNC_TOKEN'],
    }

def convert_value(val):
    """แปลงชนิดข้อมูลที่ JSON ไม่รองรับให้เป็น string/float"""
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    if val is None:
        return ''
    return val

def sync_data():
    load_dotenv(ENV_FILE)
    config = get_config()
    conn = pymysql.connect(**config['db'])
    try:
        with conn.cursor() as cursor:
            sql = """
                SELECT DATE(a.nextdate) AS date,
                       COALESCE(c.name, 'ไม่ระบุคลินิก') AS clinic_name,
                       COUNT(*) AS count
                FROM oapp a
                LEFT JOIN clinic c ON c.clinic = a.clinic
                WHERE a.nextdate IS NOT NULL
                GROUP BY DATE(a.nextdate), a.clinic, c.name
                ORDER BY DATE(a.nextdate), c.name
            """
            cursor.execute(sql)

            headers = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            data_to_send = [headers]
            for row in rows:
                data_to_send.append([convert_value(v) for v in row])

        payload = {
            'token': config['secret_token'],
            'mode': 'replace',
            'data': data_to_send
        }

        res = requests.post(config['web_app_url'], json=payload, timeout=30)
        try:
            response = res.json()
        except ValueError as exc:
            content_type = res.headers.get('Content-Type', 'unknown').split(';', 1)[0]
            raise RuntimeError(
                f'Apps Script returned a non-JSON response '
                f'(HTTP {res.status_code}, {content_type}). Check that '
                'APPS_SCRIPT_WEB_APP_URL is the deployed Web app URL ending in /exec.'
            ) from exc
        if res.status_code != 200 or response.get('status') != 'success':
            raise RuntimeError(f"Apps Script sync failed: {response}")
        print("Status:", res.status_code)
        print("Response:", response)

    finally:
        conn.close()

if __name__ == '__main__':
    try:
        sync_data()
    except (RuntimeError, ValueError, pymysql.MySQLError, requests.RequestException) as error:
        raise SystemExit(f'Sync failed: {error}') from None