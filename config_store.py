from urllib.parse import urlsplit

from dotenv import dotenv_values, set_key

from app_paths import ENV_FILE


SETTING_KEYS = (
    'MYSQL_HOST',
    'MYSQL_USER',
    'MYSQL_PASSWORD',
    'MYSQL_DATABASE',
    'APPS_SCRIPT_WEB_APP_URL',
    'CALENDAR_WEBSITE_URL',
    'APPS_SCRIPT_SYNC_TOKEN',
    'APPS_SCRIPT_BOT_TOKEN',
    'DISCORD_BOT_TOKEN',
    'DISCORD_GUILD_ID',
    'DISCORD_CHANNEL_ID',
)
BOT_REQUIRED_KEYS = (
    'MYSQL_HOST',
    'MYSQL_USER',
    'MYSQL_DATABASE',
    'APPS_SCRIPT_WEB_APP_URL',
    'APPS_SCRIPT_BOT_TOKEN',
    'DISCORD_BOT_TOKEN',
    'DISCORD_GUILD_ID',
    'DISCORD_CHANNEL_ID',
)
SYNC_REQUIRED_KEYS = (
    'MYSQL_HOST',
    'MYSQL_USER',
    'MYSQL_DATABASE',
    'APPS_SCRIPT_SYNC_TOKEN',
)
MYSQL_KEYS = (
    'MYSQL_HOST',
    'MYSQL_USER',
    'MYSQL_PASSWORD',
    'MYSQL_DATABASE',
)


def _normalize_settings(values):
    return {
        key: str(values.get(key, '')).strip()
        for key in SETTING_KEYS
    }


def _validate_web_app_url(value):
    web_app = urlsplit(value)
    if (
        web_app.scheme != 'https'
        or web_app.netloc.lower() != 'script.google.com'
        or not web_app.path.endswith('/exec')
    ):
        raise ValueError('Apps Script URL ต้องเป็น Web app URL ที่ลงท้ายด้วย /exec')


def _validate_calendar_website_url(value):
    website = urlsplit(value)
    if website.scheme not in ('http', 'https') or not website.netloc:
        raise ValueError('URL เว็บไซต์ปฏิทินต้องขึ้นต้นด้วย http:// หรือ https://')


def _validate_optional_calendar_website_url(settings):
    if settings['CALENDAR_WEBSITE_URL']:
        _validate_calendar_website_url(settings['CALENDAR_WEBSITE_URL'])


def load_settings(env_file=ENV_FILE):
    current = dotenv_values(str(env_file))
    return {key: current.get(key) or '' for key in SETTING_KEYS}


def validate_bot_settings(values):
    cleaned = _normalize_settings(values)
    missing = [key for key in BOT_REQUIRED_KEYS if not cleaned[key]]
    if missing:
        raise ValueError('กรุณากรอกค่า: ' + ', '.join(missing))

    _validate_optional_calendar_website_url(cleaned)
    try:
        int(cleaned['DISCORD_GUILD_ID'])
        int(cleaned['DISCORD_CHANNEL_ID'])
    except ValueError as error:
        raise ValueError('Server ID และ Channel ID ต้องเป็นตัวเลข') from error

    _validate_web_app_url(cleaned['APPS_SCRIPT_WEB_APP_URL'])
    return cleaned


def validate_sync_settings(values):
    cleaned = _normalize_settings(values)
    missing = [
        key for key in ('APPS_SCRIPT_WEB_APP_URL',) + SYNC_REQUIRED_KEYS
        if not cleaned[key]
    ]
    if missing:
        raise ValueError('กรุณากรอกค่าสำหรับซิงก์: ' + ', '.join(missing))

    _validate_optional_calendar_website_url(cleaned)
    _validate_web_app_url(cleaned['APPS_SCRIPT_WEB_APP_URL'])
    return cleaned


def validate_mysql_settings(values):
    cleaned = _normalize_settings(values)
    missing = [key for key in ('MYSQL_HOST', 'MYSQL_USER', 'MYSQL_DATABASE')
               if not cleaned[key]]
    if missing:
        raise ValueError('กรุณากรอกค่า MySQL: ' + ', '.join(missing))
    return {key: cleaned[key] for key in MYSQL_KEYS}


def save_mysql_settings(values, env_file=ENV_FILE):
    cleaned = validate_mysql_settings(values)
    env_file.parent.mkdir(parents=True, exist_ok=True)
    for key, value in cleaned.items():
        set_key(str(env_file), key, value, quote_mode='always')
    return env_file


def save_settings(values, env_file=ENV_FILE):
    cleaned = _normalize_settings(values)
    for key in ('DISCORD_GUILD_ID', 'DISCORD_CHANNEL_ID'):
        if cleaned[key]:
            try:
                int(cleaned[key])
            except ValueError as error:
                raise ValueError(f'{key} ต้องเป็นตัวเลข') from error
    if cleaned['APPS_SCRIPT_WEB_APP_URL']:
        _validate_web_app_url(cleaned['APPS_SCRIPT_WEB_APP_URL'])
    _validate_optional_calendar_website_url(cleaned)

    env_file.parent.mkdir(parents=True, exist_ok=True)
    for key, value in cleaned.items():
        set_key(str(env_file), key, value, quote_mode='always')
    return env_file
