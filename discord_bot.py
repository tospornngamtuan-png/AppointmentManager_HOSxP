import asyncio
import calendar
import logging
import os
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

import discord
import pymysql
import requests
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

from app_paths import ENV_FILE
from config_store import MYSQL_KEYS, validate_mysql_settings
from mysql_calendar import fetch_month_appointments

MONTH_NAMES = [
    'มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน',
    'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม',
]
WEEKDAY_NAMES = ['อา', 'จ', 'อ', 'พ', 'พฤ', 'ศ', 'ส']
BANGKOK_TIMEZONE = timezone(timedelta(hours=7))
DAILY_REMINDER_TIME = time(hour=15, minute=0, tzinfo=BANGKOK_TIMEZONE)

load_dotenv(ENV_FILE)

WEB_APP_URL = os.environ.get('APPS_SCRIPT_WEB_APP_URL', '')
CALENDAR_WEBSITE_URL = os.environ.get('CALENDAR_WEBSITE_URL', '').strip()
API_TOKEN = os.environ.get('APPS_SCRIPT_BOT_TOKEN', '')
MYSQL_SETTINGS = {}
GUILD_ID = 0
CHANNEL_ID = 0

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s',
)
logger = logging.getLogger('appointment_bot')

class AppointmentBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        synced = await self.tree.sync(guild=guild)
        logger.info('Synced %d slash commands to guild %d', len(synced), GUILD_ID)


bot = AppointmentBot()


def get_settings():
    required = (
        'DISCORD_BOT_TOKEN',
        'DISCORD_GUILD_ID',
        'DISCORD_CHANNEL_ID',
        'MYSQL_HOST',
        'MYSQL_USER',
        'MYSQL_DATABASE',
        'APPS_SCRIPT_WEB_APP_URL',
        'APPS_SCRIPT_BOT_TOKEN',
    )
    missing = [name for name in required if not os.environ.get(name, '').strip()]
    if missing:
        raise RuntimeError('Missing .env settings: ' + ', '.join(missing))

    try:
        guild_id = int(os.environ['DISCORD_GUILD_ID'])
        channel_id = int(os.environ['DISCORD_CHANNEL_ID'])
    except ValueError as error:
        raise RuntimeError('Discord server and channel IDs must be numeric') from error

    try:
        mysql_settings = validate_mysql_settings({
            key: os.environ.get(key, '')
            for key in MYSQL_KEYS
        })
    except ValueError as error:
        raise RuntimeError(str(error)) from error

    return {
        'discord_token': os.environ['DISCORD_BOT_TOKEN'],
        'guild_id': guild_id,
        'channel_id': channel_id,
        'web_app_url': os.environ['APPS_SCRIPT_WEB_APP_URL'],
        'calendar_website_url': os.environ.get('CALENDAR_WEBSITE_URL', '').strip(),
        'api_token': os.environ['APPS_SCRIPT_BOT_TOKEN'],
        'mysql_settings': mysql_settings,
    }


def apps_script_request(action, **values):
    if not WEB_APP_URL or not API_TOKEN:
        raise RuntimeError('Apps Script bot API is not configured')

    payload = {'action': action, 'token': API_TOKEN}
    payload.update(values)
    try:
        response = requests.post(WEB_APP_URL, json=payload, timeout=30)
    except requests.RequestException as error:
        raise RuntimeError('เชื่อมต่อ Apps Script ไม่สำเร็จ') from error

    try:
        result = response.json()
    except ValueError as error:
        raise RuntimeError(
            f'Apps Script ตอบกลับข้อมูลที่อ่านไม่ได้ (HTTP {response.status_code})'
        ) from error
    if not isinstance(result, dict) or response.status_code != 200 or result.get('status') != 'success':
        message = result.get('message', 'Apps Script ปฏิเสธคำขอ') if isinstance(result, dict) else 'Invalid response'
        raise RuntimeError(message)
    return result


def fetch_calendar_data(month, year):
    try:
        appointments = fetch_month_appointments(MYSQL_SETTINGS, year, month)
    except (pymysql.MySQLError, ValueError) as error:
        logger.exception('Could not fetch appointment data from MySQL')
        raise RuntimeError(
            'อ่านข้อมูลนัดจาก MySQL ไม่สำเร็จ กรุณาตรวจสอบการเชื่อมต่อและการตั้งค่า'
        ) from error

    return {'appointments': appointments, 'holidayOverrides': {}}


def save_holiday(date_text, description):
    try:
        parsed_date = datetime.strptime(date_text, '%Y-%m-%d').date()
    except ValueError as error:
        raise RuntimeError('วันที่ต้องอยู่ในรูปแบบ YYYY-MM-DD') from error
    if parsed_date.isoformat() != date_text or not description.strip():
        raise RuntimeError('กรุณาระบุวันที่และรายละเอียดวันหยุดให้ถูกต้อง')

    return apps_script_request(
        'bot_save_holiday',
        date=date_text,
        description=description.strip(),
    )


def build_calendar_embed(month, year, data):
    appointments = data.get('appointments', {})
    holiday_overrides = data.get('holidayOverrides', {})
    weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(year, month)
    totals = {}
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        date_text = f'{year:04d}-{month:02d}-{day:02d}'
        total = int(appointments.get(date_text, {}).get('total', 0) or 0)
        totals[date_text] = total

    count_width = max((len(str(total)) for total in totals.values()), default=1)
    cell_width = max(7, count_width + 4)

    def border(left, middle, right):
        return left + middle.join('─' * cell_width for _ in range(7)) + right

    def row(cells):
        return '│' + '│'.join(
            cell.center(cell_width) for cell in cells
        ) + '│'

    lines = [
        border('┌', '┬', '┐'),
        row(WEEKDAY_NAMES),
        border('├', '┼', '┤'),
    ]

    for week_index, week in enumerate(weeks):
        cells = []
        for day in week:
            if not day:
                cells.append('')
                continue
            date_text = f'{year:04d}-{month:02d}-{day:02d}'
            holiday_marker = '*' if holiday_overrides.get(date_text) else ' '
            cells.append(f'{day:02d}{holiday_marker} {totals[date_text]:>{count_width}}')
        lines.append(row(cells))
        if week_index == len(weeks) - 1:
            lines.append(border('└', '┴', '┘'))
        else:
            lines.append(border('├', '┼', '┤'))

    embed = discord.Embed(
        title=f'ปฏิทินนัดหมาย {MONTH_NAMES[month - 1]} {year + 543}',
        description='```text\n' + '\n'.join(lines) + '\n```',
        color=discord.Color.blue(),
    )
    embed.set_footer(text='ตัวเลขในแต่ละช่องคือจำนวนคน | * = วันหยุดพิเศษ')
    return embed


def build_day_embed(date_text, data):
    appointments = data.get('appointments', {})
    holiday_overrides = data.get('holidayOverrides', {})
    details = appointments.get(date_text, {})
    parsed_date = date.fromisoformat(date_text)
    embed = discord.Embed(
        title=f'รายละเอียดนัดหมาย {parsed_date.day:02d}/{parsed_date.month:02d}/{parsed_date.year + 543}',
        color=discord.Color.green(),
    )
    embed.add_field(name='นัดหมายรวม', value=f"{details.get('total', 0)} คน", inline=False)

    clinics = sorted(
        details.get('clinics', []),
        key=lambda item: (-int(item.get('count', 0)), str(item.get('clinic_name', ''))),
    )
    if clinics:
        lines = [
            f"• {item.get('clinic_name', 'ไม่ระบุคลินิก')}: {int(item.get('count', 0))} คน"
            for item in clinics
        ]
        embed.description = '\n'.join(lines)[:4000]
    else:
        embed.description = 'ไม่มีนัดหมาย'

    holiday = holiday_overrides.get(date_text)
    if holiday:
        embed.add_field(name='วันหยุดพิเศษ', value=holiday, inline=False)
    return embed


def build_tomorrow_reminder_embed(tomorrow, data):
    embed = build_day_embed(tomorrow.isoformat(), data)
    embed.title = (
        f'แจ้งเตือนยอดนัดพรุ่งนี้ '
        f'{tomorrow.day:02d}/{tomorrow.month:02d}/{tomorrow.year + 543}'
    )
    embed.add_field(
        name='วิธีใช้บอท',
        value=(
            '`/start` เปิดเมนูยอดนัดและปุ่มวันพรุ่งนี้\n'
            '`/calendar` ดูปฏิทินและเลือกวันที่\n'
            '`/edit` เพิ่มหรือแก้ไขวันหยุด'
        ),
        inline=False,
    )
    return embed


def get_month_dates(month, year):
    return [
        f'{year:04d}-{month:02d}-{day:02d}'
        for day in range(1, calendar.monthrange(year, month)[1] + 1)
    ]


def get_tomorrow_date(today):
    return today + timedelta(days=1)


def is_allowed_interaction(interaction):
    return interaction.guild_id == GUILD_ID and interaction.channel_id == CHANNEL_ID


class RestrictedView(discord.ui.View):
    async def interaction_check(self, interaction):
        if not is_allowed_interaction(interaction):
            await interaction.response.send_message(
                'บอทนี้ใช้ได้เฉพาะห้องที่กำหนด',
                ephemeral=True,
            )
            return False
        return True


def calendar_website_button():
    if CALENDAR_WEBSITE_URL:
        return discord.ui.Button(
            label='เปิดปฏิทินบนเว็บไซต์',
            style=discord.ButtonStyle.link,
            url=CALENDAR_WEBSITE_URL,
        )
    return discord.ui.Button(
        label='เปิดปฏิทินบนเว็บไซต์',
        style=discord.ButtonStyle.secondary,
        disabled=True,
    )


class CalendarWebsiteView(RestrictedView):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(calendar_website_button())


WEEK_MENU_VALUE = 'choose_week'


class WeekSelect(discord.ui.Select):
    def __init__(self, parent_view):
        options = []
        for index, week in enumerate(parent_view.weeks):
            days = [day for day in week if day]
            options.append(discord.SelectOption(
                label=f'สัปดาห์ {index + 1} ({days[0]:02d}-{days[-1]:02d})',
                value=str(index),
            ))
        super().__init__(
            placeholder='เลือกสัปดาห์เพื่อดูวันที่',
            min_values=1,
            max_values=1,
            options=options,
            row=1,
        )
        self.parent_view = parent_view

    async def callback(self, interaction):
        self.parent_view.show_week_days(int(self.values[0]))
        await interaction.response.edit_message(view=self.parent_view)


class DaySelect(discord.ui.Select):
    def __init__(self, parent_view, days):
        appointments = parent_view.data.get('appointments', {})
        holiday_overrides = parent_view.data.get('holidayOverrides', {})
        options = []
        for day in days:
            if not day:
                continue
            date_text = f'{parent_view.year:04d}-{parent_view.month:02d}-{day:02d}'
            count = appointments.get(date_text, {}).get('total', 0)
            holiday = holiday_overrides.get(date_text, '')
            options.append(discord.SelectOption(
                label=f'{day:02d} - {count} นัด',
                value=date_text,
                description=holiday[:100] if holiday else 'ดูยอดแยกตามคลินิก',
            ))
        options.append(discord.SelectOption(
            label='เลือกสัปดาห์อื่น',
            value=WEEK_MENU_VALUE,
            description='กลับไปเลือกรายการสัปดาห์',
        ))
        super().__init__(
            placeholder='เลือกวันที่เพื่อดูรายละเอียด',
            min_values=1,
            max_values=1,
            options=options,
            row=1,
        )
        self.parent_view = parent_view

    async def callback(self, interaction):
        date_text = self.values[0]
        if date_text == WEEK_MENU_VALUE:
            self.parent_view.show_week_selector()
            await interaction.response.edit_message(view=self.parent_view)
            return

        await interaction.response.send_message(
            embed=build_day_embed(date_text, self.parent_view.data),
            view=CalendarWebsiteView(),
            ephemeral=True,
        )


class CalendarView(RestrictedView):
    def __init__(self, month, year, data):
        super().__init__(timeout=300)
        self.month = month
        self.year = year
        self.data = data
        self.weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(year, month)
        self.add_item(calendar_website_button())
        self.show_week_selector()

    def show_week_selector(self):
        for item in list(self.children):
            if isinstance(item, (WeekSelect, DaySelect)):
                self.remove_item(item)
        self.add_item(WeekSelect(self))

    def show_week_days(self, week_index):
        for item in list(self.children):
            if isinstance(item, (WeekSelect, DaySelect)):
                self.remove_item(item)
        self.add_item(DaySelect(self, self.weeks[week_index]))

    async def change_month(self, interaction, offset):
        month = self.month + offset
        year = self.year
        if month < 1:
            month, year = 12, year - 1
        elif month > 12:
            month, year = 1, year + 1

        await interaction.response.defer()
        try:
            data = await asyncio.to_thread(fetch_calendar_data, month, year)
        except RuntimeError as error:
            await interaction.followup.send(str(error), ephemeral=True)
            return

        self.month = month
        self.year = year
        self.data = data
        self.weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(month=month, year=year)
        self.show_week_selector()
        await interaction.edit_original_response(
            embed=build_calendar_embed(month, year, data),
            view=self,
        )

    @discord.ui.button(label='เดือนก่อน', style=discord.ButtonStyle.secondary, row=0)
    async def previous_month(self, interaction, button):
        await self.change_month(interaction, -1)

    @discord.ui.button(label='เดือนถัดไป', style=discord.ButtonStyle.secondary, row=0)
    async def next_month(self, interaction, button):
        await self.change_month(interaction, 1)


class StartView(RestrictedView):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(calendar_website_button())

    @discord.ui.button(label='เช็คยอดนัด', style=discord.ButtonStyle.primary)
    async def show_calendar(self, interaction, button):
        today = datetime.now(BANGKOK_TIMEZONE)
        await interaction.response.defer()
        try:
            data = await asyncio.to_thread(fetch_calendar_data, today.month, today.year)
        except RuntimeError as error:
            await interaction.followup.send(str(error), ephemeral=True)
            return

        view = CalendarView(today.month, today.year, data)
        await interaction.edit_original_response(
            embed=build_calendar_embed(today.month, today.year, data),
            view=view,
        )

    @discord.ui.button(
        label='ยอดนัดวันพรุ่งนี้',
        style=discord.ButtonStyle.secondary,
    )
    async def show_tomorrow(self, interaction, _button):
        tomorrow = get_tomorrow_date(datetime.now(BANGKOK_TIMEZONE).date())
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            data = await asyncio.to_thread(
                fetch_calendar_data,
                tomorrow.month,
                tomorrow.year,
            )
        except RuntimeError as error:
            await interaction.followup.send(str(error), ephemeral=True)
            return

        await interaction.followup.send(
            embed=build_day_embed(tomorrow.isoformat(), data),
            view=CalendarWebsiteView(),
            ephemeral=True,
        )


class HolidayEditModal(discord.ui.Modal, title='เพิ่มหรือแก้ไขวันหยุด'):
    date_input = discord.ui.TextInput(
        label='วันที่ (YYYY-MM-DD)',
        placeholder='2026-12-31',
        max_length=10,
    )
    description_input = discord.ui.TextInput(
        label='รายละเอียดวันหยุด',
        placeholder='เช่น หยุดทำการ',
        max_length=200,
    )

    async def on_submit(self, interaction):
        if not is_allowed_interaction(interaction):
            await interaction.response.send_message(
                'บอทนี้ใช้ได้เฉพาะห้องที่กำหนด',
                ephemeral=True,
            )
            return

        date_text = self.date_input.value.strip()
        description = self.description_input.value.strip()
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await asyncio.to_thread(save_holiday, date_text, description)
        except RuntimeError as error:
            await interaction.followup.send(str(error), ephemeral=True)
            return

        await interaction.followup.send(
            f'บันทึกวันหยุด {date_text} เรียบร้อย',
            view=CalendarWebsiteView(),
            ephemeral=True,
        )


class HolidayEditView(RestrictedView):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(calendar_website_button())

    @discord.ui.button(label='เพิ่ม/แก้ไขวันหยุด', style=discord.ButtonStyle.primary)
    async def open_editor(self, interaction, button):
        await interaction.response.send_modal(HolidayEditModal())


@tasks.loop(time=DAILY_REMINDER_TIME)
async def daily_tomorrow_reminder():
    tomorrow = get_tomorrow_date(datetime.now(BANGKOK_TIMEZONE).date())
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        channel = await bot.fetch_channel(CHANNEL_ID)

    try:
        data = await asyncio.to_thread(
            fetch_calendar_data,
            tomorrow.month,
            tomorrow.year,
        )
    except RuntimeError as error:
        logger.error('Could not fetch daily appointment reminder data: %s', error)
        await channel.send('แจ้งเตือนยอดนัดพรุ่งนี้ไม่สำเร็จ กรุณาตรวจสอบระบบ')
        return

    await channel.send(
        embed=build_tomorrow_reminder_embed(tomorrow, data),
        view=CalendarWebsiteView(),
    )


@daily_tomorrow_reminder.error
async def on_daily_tomorrow_reminder_error(error):
    logger.error(
        'Daily appointment reminder task failed: %s',
        error,
        exc_info=(type(error), error, error.__traceback__),
    )


@bot.event
async def on_ready():
    logger.info('Bot connected as %s', bot.user)
    if not daily_tomorrow_reminder.is_running():
        daily_tomorrow_reminder.start()


@bot.tree.error
async def on_app_command_error(interaction, error):
    if isinstance(error, app_commands.CheckFailure):
        message = 'บอทนี้ใช้ได้เฉพาะห้องที่กำหนด'
    else:
        original = getattr(error, 'original', error)
        logger.error('Application command failed: %s', original)
        message = 'คำสั่งไม่สำเร็จ กรุณาลองใหม่'

    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


@bot.tree.command(name='start', description='แสดงปุ่มเปิดปฏิทินยอดนัด')
@app_commands.check(is_allowed_interaction)
async def start_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title='ระบบนัดหมาย',
        description='เลือกปุ่มด้านล่างเพื่อดูยอดนัดเดือนนี้หรือวันพรุ่งนี้',
        color=discord.Color.blue(),
    )
    await interaction.response.send_message(embed=embed, view=StartView())


@bot.tree.command(name='calendar', description='แสดงปฏิทินยอดนัดประจำเดือน')
@app_commands.check(is_allowed_interaction)
async def calendar_command(interaction: discord.Interaction):
    today = datetime.now(BANGKOK_TIMEZONE)
    try:
        data = await asyncio.to_thread(fetch_calendar_data, today.month, today.year)
    except RuntimeError as error:
        await interaction.response.send_message(str(error), ephemeral=True)
        return

    view = CalendarView(today.month, today.year, data)
    await interaction.response.send_message(
        embed=build_calendar_embed(today.month, today.year, data),
        view=view,
    )


@bot.tree.command(name='edit', description='เพิ่มหรือแก้ไขวันหยุด')
@app_commands.describe(
    date='วันที่ในรูปแบบ YYYY-MM-DD',
    description='รายละเอียดวันหยุด',
)
@app_commands.check(is_allowed_interaction)
async def edit_command(
    interaction: discord.Interaction,
    date: Optional[str] = None,
    description: Optional[str] = None,
):
    if date is None and description is None:
        embed = discord.Embed(
            title='เพิ่มหรือแก้ไขวันหยุด',
            description='กดปุ่มเพื่อเปิดฟอร์ม หรือกรอกวันที่และรายละเอียดในคำสั่งนี้',
            color=discord.Color.orange(),
        )
        await interaction.response.send_message(
            embed=embed,
            view=HolidayEditView(),
            ephemeral=True,
        )
        return

    if not date or not description:
        await interaction.response.send_message(
            'กรุณาระบุทั้งวันที่และรายละเอียดวันหยุด',
            ephemeral=True,
        )
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        await asyncio.to_thread(save_holiday, date, description)
    except RuntimeError as error:
        await interaction.followup.send(str(error), ephemeral=True)
        return
    await interaction.followup.send(
        f'บันทึกวันหยุด {date} เรียบร้อย',
        view=CalendarWebsiteView(),
        ephemeral=True,
    )


def main():
    global API_TOKEN, CALENDAR_WEBSITE_URL, CHANNEL_ID, GUILD_ID, MYSQL_SETTINGS, WEB_APP_URL
    settings = get_settings()
    API_TOKEN = settings['api_token']
    CHANNEL_ID = settings['channel_id']
    GUILD_ID = settings['guild_id']
    WEB_APP_URL = settings['web_app_url']
    CALENDAR_WEBSITE_URL = settings['calendar_website_url']
    MYSQL_SETTINGS = settings['mysql_settings']
    bot.run(settings['discord_token'])


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(f'Bot configuration error: {error}') from None
