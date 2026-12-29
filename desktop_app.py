import calendar as calendar_module
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tkinter import messagebox, ttk

import pymysql

from app_paths import ENV_FILE, application_directory
from config_store import (
    MYSQL_KEYS,
    SETTING_KEYS,
    load_settings,
    save_mysql_settings as persist_mysql_settings,
    save_settings,
    validate_bot_settings,
    validate_mysql_settings,
    validate_sync_settings,
)
from mysql_calendar import fetch_month_appointments, test_mysql_connection


APP_DIRECTORY = application_directory()
LOG_DIRECTORY = APP_DIRECTORY / 'logs'
LOG_FILE = LOG_DIRECTORY / 'appointment_manager.log'
STATE_FILE = APP_DIRECTORY / 'manager_state.json'
APP_TIMEZONE = timezone(timedelta(hours=7))
LOG_TAIL_BYTES = 128 * 1024

SETTING_FIELDS = (
    ('MYSQL_HOST', 'MySQL host (ปฏิทิน/ซิงก์ข้อมูล)', False),
    ('MYSQL_USER', 'MySQL user (ปฏิทิน/ซิงก์ข้อมูล)', False),
    ('MYSQL_PASSWORD', 'MySQL password (ปฏิทิน/ซิงก์ข้อมูล)', True),
    ('MYSQL_DATABASE', 'MySQL database (ปฏิทิน/ซิงก์ข้อมูล)', False),
    ('APPS_SCRIPT_WEB_APP_URL', 'Apps Script Web app URL (/exec)', False),
    ('CALENDAR_WEBSITE_URL', 'URL เว็บไซต์ปฏิทิน (ปุ่มใน Discord)', False),
    ('APPS_SCRIPT_SYNC_TOKEN', 'Apps Script sync token', True),
    ('APPS_SCRIPT_BOT_TOKEN', 'Apps Script bot API token', True),
    ('DISCORD_BOT_TOKEN', 'Discord bot token', True),
    ('DISCORD_GUILD_ID', 'Discord server ID', False),
    ('DISCORD_CHANNEL_ID', 'Discord channel ID', False),
)
SECRET_KEYS = {key for key, _, secret in SETTING_FIELDS if secret}
MONTH_NAMES = (
    'มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน',
    'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม',
)
WEEKDAYS = ('อา', 'จ', 'อ', 'พ', 'พฤ', 'ศ', 'ส')
PUBLIC_HOLIDAYS = {
    (1, 1): 'วันขึ้นปีใหม่',
    (2, 14): 'วันวาเลนไทน์ (ไม่ใช่วันหยุดราชการ)',
    (4, 6): 'วันจักรี',
    (4, 13): 'วันสงกรานต์ (เริ่ม)',
    (4, 14): 'วันสงกรานต์',
    (4, 15): 'วันสงกรานต์ (สิ้นสุด)',
    (5, 1): 'วันแรงงานแห่งชาติ',
    (5, 4): 'วันฉัตรมงคล / วันพระราชพิธี',
    (7, 28): 'วันเฉลิมพระชนมพรรษา รัชกาลที่ ๑๐',
    (8, 12): 'วันแม่แห่งชาติ',
    (10, 13): 'วันคล้ายวันสวรรคต ร.9',
    (10, 23): 'วันปิยมหาราช',
    (12, 5): 'วันพ่อแห่งชาติ / วันเฉลิมพระชนมพรรษา',
    (12, 10): 'วันรัฐธรรมนูญ',
    (12, 31): 'วันสิ้นปี',
    (1, 16): 'วันครู (ตัวอย่าง)',
    (2, 3): 'วันทหารผ่านศึก (ตัวอย่าง)',
}
SPECIAL_DAYS = {
    (2, 14): 'วันวาเลนไทน์',
    (3, 13): 'วันช้างไทย',
    (6, 5): 'วันสิ่งแวดล้อมโลก',
    (11, 20): 'วันเด็กสากล',
}
SETTINGS_HELP_BUTTON_TEXT = 'ความหมายและวิธีหาค่าตั้งค่า'
SETTINGS_HELP_TEXT = """วิธีใช้
กรอกค่าในช่องที่ตรงกับงานที่ต้องการ แล้วกดปุ่มบันทึกที่เกี่ยวข้อง ค่า MySQL บันทึกแยกได้โดยไม่ต้องกรอก Discord หรือ Apps Script

MySQL — ใช้กับแท็บปฏิทินนัดหมายและปุ่มซิงก์
MYSQL_HOST
ที่อยู่เครื่อง/เซิร์ฟเวอร์ฐานข้อมูล เช่น IP หรือ hostname ไม่ใช่ URL ของเว็บไซต์ ขอค่าจากผู้ดูแล MySQL

MYSQL_USER
ชื่อบัญชี MySQL ที่ใช้เชื่อมต่อ ควรมีสิทธิ์อ่านตาราง oapp และ clinic ขอจากผู้ดูแลฐานข้อมูล

MYSQL_PASSWORD
รหัสผ่านของบัญชี MYSQL_USER ถ้าฐานข้อมูลกำหนดรหัสผ่านให้ใส่ที่นี่ เว้นว่างเฉพาะกรณีบัญชีไม่มีรหัสผ่าน

MYSQL_DATABASE
ชื่อฐานข้อมูลที่มีตาราง oapp และ clinic ขอชื่อจากผู้ดูแลฐานข้อมูล

กด “บันทึกการตั้งค่า MySQL” เพื่อบันทึก 4 ค่านี้แยกจากค่าอื่น หรือกด “ทดสอบการเชื่อมต่อ MySQL” เพื่อตรวจการเชื่อมต่อและตารางที่ปฏิทินต้องใช้ ค่าเหล่านี้เก็บใน .env ข้างโปรแกรม

Google Apps Script — ใช้กับการซิงก์ Sheet และการทำงานของ Bot
APPS_SCRIPT_WEB_APP_URL
URL ของ Web app ที่ deploy จาก Apps Script ต้องลงท้ายด้วย /exec หาได้ที่ Apps Script > Deploy > Manage deployments แล้วคัดลอก Web app URL

CALENDAR_WEBSITE_URL
URL หน้าเว็บหลักที่แสดงปฏิทิน ใช้เป็นปุ่มลิงก์ในผลลัพธ์ของ Discord เว้นว่างได้ หากยังไม่ตั้งค่า ปุ่มจะแสดงเป็นสีจางและกดไม่ได้

APPS_SCRIPT_SYNC_TOKEN
รหัสลับสำหรับยืนยันงานซิงก์ MySQL ไป Google Sheets ต้องตรงกับ Script Property ชื่อ SYNC_TOKEN ใน Apps Script Project Settings

APPS_SCRIPT_BOT_TOKEN
รหัสลับสำหรับให้ Discord Bot บันทึกการแก้ไขวันหยุดผ่าน Apps Script ต้องตรงกับ Script Property ชื่อ BOT_API_TOKEN ใน Apps Script Project Settings ค่านี้ไม่ใช่ Discord bot token ส่วนยอดนัดใน Discord อ่านจาก MySQL โดยตรง และไม่ดึงหมายเหตุวันหยุดจาก Apps Script

Discord — ใช้สำหรับเชื่อมต่อ Bot และระบุเซิร์ฟเวอร์/ห้องแจ้งเตือน
DISCORD_BOT_TOKEN
Token ของบอท หาได้จาก Discord Developer Portal > Applications > เลือกแอป > Bot หากยังไม่มีให้สร้าง Bot ก่อน เก็บเป็นความลับ และอย่าโพสต์หรือส่งให้ผู้อื่น

DISCORD_GUILD_ID
ID ของเซิร์ฟเวอร์ Discord เปิด Developer Mode ที่ User Settings > Advanced แล้วคลิกขวาที่ไอคอน/ชื่อเซิร์ฟเวอร์และเลือก Copy Server ID

DISCORD_CHANNEL_ID
ID ของห้อง Discord เปิด Developer Mode แบบเดียวกัน แล้วคลิกขวาที่ห้องเป้าหมายและเลือก Copy Channel ID

หมายเหตุความปลอดภัย
อย่าแชร์ Discord token, Apps Script token หรือไฟล์ .env หาก token ถูกเปิดเผย ให้สร้าง/เปลี่ยน token ใหม่ที่บริการต้นทาง แล้วอัปเดตค่าที่นี่ให้ตรงกัน
"""


def worker_command(mode):
    if getattr(sys, 'frozen', False):
        return [sys.executable, mode]
    return [sys.executable, str(Path(__file__).resolve()), mode]


def run_worker(mode):
    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    worker_log = LOG_FILE.open('a', encoding='utf-8', buffering=1)
    sys.stdout = worker_log
    sys.stderr = worker_log
    started_at = datetime.now(APP_TIMEZONE).isoformat(timespec='seconds')
    print(f'{started_at} [WORKER] Started {mode}')

    if mode == '--bot-worker':
        from discord import DiscordException

        from discord_bot import main as run_bot

        try:
            run_bot()
        except (RuntimeError, DiscordException) as error:
            print(f'[BOT] Failed: {error}')
            return 1
        return 0

    if mode == '--sync-worker':
        import pymysql
        import requests

        from sync_mysql_to_sheet import sync_data

        try:
            sync_data()
        except (
            RuntimeError,
            ValueError,
            pymysql.MySQLError,
            requests.RequestException,
        ) as error:
            print(f'[SYNC] Failed: {error}')
            return 1
        print('[SYNC] Completed successfully.')
        return 0

    print(f'[WORKER] Unknown mode: {mode}')
    return 2


class AppointmentManager:
    def __init__(self, root):
        self.root = root
        self.root.title('Appointment System Manager')
        self.root.geometry('1100x780')
        self.root.minsize(900, 650)
        self.root.protocol('WM_DELETE_WINDOW', self.close)

        LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
        self.log_position = None
        self.bot_process = None
        self.sync_process = None
        self.bot_stop_requested = False
        self.background_results = queue.Queue()
        self.calendar_request_id = 0
        self.mysql_test_request_id = 0
        self.calendar_data = {}
        self.calendar_year = date.today().year
        self.calendar_month = date.today().month

        current_settings = load_settings()
        self.setting_variables = {
            key: tk.StringVar(value=current_settings[key])
            for key in SETTING_KEYS
        }
        auto_start, state_error = self.load_auto_start()
        self.auto_start_variable = tk.BooleanVar(value=auto_start)
        self.bot_status_variable = tk.StringVar(value='หยุดอยู่')
        self.sync_status_variable = tk.StringVar(value='ยังไม่รัน')
        self.config_status_variable = tk.StringVar()
        self.mysql_status_variable = tk.StringVar(value='ยังไม่ได้ทดสอบ MySQL')
        self.calendar_status_variable = tk.StringVar(value='เลือกแท็บเพื่อโหลดข้อมูลจาก MySQL')

        self.build_ui()
        self.update_config_status()
        self.refresh_log()
        self.write_log('Manager started.')
        if state_error:
            self.write_log(state_error)

        self.root.after(500, self.poll_workers)
        if auto_start:
            self.root.after(800, lambda: self.start_bot(automatic=True))

    def build_ui(self):
        container = ttk.Frame(self.root, padding=12)
        container.pack(fill='both', expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(4, weight=1)

        ttk.Label(
            container,
            text='Appointment System Manager',
            font=('TkDefaultFont', 16, 'bold'),
        ).grid(row=0, column=0, sticky='w', pady=(0, 10))

        status_frame = ttk.LabelFrame(container, text='สถานะ', padding=10)
        status_frame.grid(row=1, column=0, sticky='ew', pady=(0, 8))
        status_frame.columnconfigure(1, weight=1)
        status_frame.columnconfigure(3, weight=1)
        ttk.Label(status_frame, text='Bot:').grid(row=0, column=0, sticky='w')
        ttk.Label(
            status_frame,
            textvariable=self.bot_status_variable,
        ).grid(row=0, column=1, sticky='w', padx=(6, 20))
        ttk.Label(status_frame, text='MySQL sync:').grid(row=0, column=2, sticky='w')
        ttk.Label(
            status_frame,
            textvariable=self.sync_status_variable,
        ).grid(row=0, column=3, sticky='w', padx=6)
        ttk.Label(
            status_frame,
            textvariable=self.config_status_variable,
            wraplength=1020,
            justify='left',
        ).grid(row=1, column=0, columnspan=4, sticky='ew', pady=(8, 0))

        controls = ttk.Frame(container)
        controls.grid(row=2, column=0, sticky='ew', pady=(0, 8))
        self.start_bot_button = ttk.Button(
            controls,
            text='รัน Bot',
            command=self.start_bot,
        )
        self.start_bot_button.pack(side='left', padx=(0, 6))
        self.stop_bot_button = ttk.Button(
            controls,
            text='หยุด Bot',
            command=self.stop_bot,
            state='disabled',
        )
        self.stop_bot_button.pack(side='left', padx=(0, 6))
        self.sync_button = ttk.Button(
            controls,
            text='ซิงก์ MySQL ไป Sheet',
            command=self.run_sync,
        )
        self.sync_button.pack(side='left', padx=(0, 16))
        ttk.Button(
            controls,
            text='ตั้งค่า',
            command=self.open_settings,
        ).pack(side='left', padx=(0, 16))
        ttk.Checkbutton(
            controls,
            text='รัน Bot อัตโนมัติเมื่อเปิดโปรแกรม',
            variable=self.auto_start_variable,
            command=self.save_auto_start,
        ).pack(side='left')

        self.tabs = ttk.Notebook(container)
        self.tabs.grid(row=4, column=0, sticky='nsew')
        self.build_log_tab()
        self.build_calendar_tab()
        self.build_settings_tab()
        self.tabs.bind('<<NotebookTabChanged>>', self.on_tab_changed)

    def build_log_tab(self):
        tab = ttk.Frame(self.tabs, padding=8)
        tab.rowconfigure(0, weight=1)
        tab.columnconfigure(0, weight=1)
        self.log_text = tk.Text(
            tab,
            wrap='word',
            state='disabled',
            font=('Consolas', 10),
        )
        scrollbar = ttk.Scrollbar(tab, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')
        ttk.Label(
            tab,
            text=f'Log file: {LOG_FILE}',
            wraplength=1000,
        ).grid(row=1, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self.tabs.add(tab, text='Log การทำงาน')

    def build_settings_tab(self):
        self.settings_tab = ttk.Frame(self.tabs, padding=14)
        tab = self.settings_tab
        tab.columnconfigure(1, weight=1)

        ttk.Label(
            tab,
            text=f'ไฟล์ตั้งค่า: {ENV_FILE}',
            wraplength=620,
        ).grid(row=0, column=0, sticky='w', pady=(0, 10))
        ttk.Button(
            tab,
            text=SETTINGS_HELP_BUTTON_TEXT,
            command=self.show_settings_help,
        ).grid(row=0, column=1, sticky='e', pady=(0, 10))

        self.setting_entries = {}
        for index, (key, label, secret) in enumerate(SETTING_FIELDS):
            row = index + 1 + (1 if index >= len(MYSQL_KEYS) else 0)
            ttk.Label(tab, text=label).grid(
                row=row,
                column=0,
                sticky='w',
                padx=(0, 16),
                pady=4,
            )
            entry = ttk.Entry(
                tab,
                textvariable=self.setting_variables[key],
                show='*' if secret else '',
            )
            entry.grid(row=row, column=1, sticky='ew', pady=4)
            self.setting_entries[key] = entry
            self.setting_variables[key].trace_add(
                'write',
                lambda *_: self.update_config_status(),
            )

        mysql_actions = ttk.Frame(tab)
        mysql_actions.grid(
            row=len(MYSQL_KEYS) + 1,
            column=0,
            columnspan=2,
            sticky='ew',
            pady=(4, 8),
        )
        ttk.Button(
            mysql_actions,
            text='บันทึกการตั้งค่า MySQL',
            command=self.save_mysql_settings,
        ).pack(side='left', padx=(0, 6))
        self.mysql_test_button = ttk.Button(
            mysql_actions,
            text='ทดสอบการเชื่อมต่อ MySQL',
            command=self.test_mysql_settings,
        )
        self.mysql_test_button.pack(side='left', padx=(0, 10))
        ttk.Label(
            mysql_actions,
            textvariable=self.mysql_status_variable,
        ).pack(side='left')

        show_row = len(SETTING_FIELDS) + 2
        self.show_secrets_variable = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            tab,
            text='แสดงค่าลับ',
            variable=self.show_secrets_variable,
            command=self.toggle_secrets,
        ).grid(row=show_row, column=1, sticky='w', pady=(4, 8))

        note_row = show_row + 1
        ttk.Label(
            tab,
            text=(
                'APPS_SCRIPT_BOT_TOKEN ต้องตรงกับ Script Property BOT_API_TOKEN '
                'ใน Apps Script\n'
                'ค่าของ MySQL และ APPS_SCRIPT_SYNC_TOKEN จำเป็นเฉพาะเมื่อใช้ปุ่มซิงก์\n'
                'ข้อมูลใน .env เป็นข้อความธรรมดา เก็บไว้ข้างโปรแกรมและอย่าแชร์ไฟล์นี้'
            ),
            wraplength=1000,
            justify='left',
        ).grid(row=note_row, column=0, columnspan=2, sticky='w', pady=(0, 10))

        ttk.Button(
            tab,
            text='บันทึกการตั้งค่า',
            command=self.save_settings,
        ).grid(row=note_row + 1, column=1, sticky='e')
        self.tabs.add(tab, text='ตั้งค่า')

    def show_settings_help(self):
        dialog = tk.Toplevel(self.root)
        dialog.title('ความหมายและวิธีหาค่าตั้งค่า')
        dialog.geometry('800x660')
        dialog.minsize(620, 480)
        dialog.transient(self.root)

        content = ttk.Frame(dialog, padding=12)
        content.pack(fill='both', expand=True)
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=1)

        help_text = tk.Text(
            content,
            wrap='word',
            font=('TkDefaultFont', 10),
            padx=10,
            pady=8,
        )
        scrollbar = ttk.Scrollbar(content, command=help_text.yview)
        help_text.configure(yscrollcommand=scrollbar.set)
        help_text.insert('1.0', SETTINGS_HELP_TEXT)
        help_text.configure(state='disabled')
        help_text.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')
        ttk.Button(
            content,
            text='ปิด',
            command=dialog.destroy,
        ).grid(row=1, column=0, columnspan=2, sticky='e', pady=(10, 0))
        dialog.bind('<Escape>', lambda _event: dialog.destroy())
        dialog.grab_set()

    def build_calendar_tab(self):
        tab = ttk.Frame(self.tabs, padding=10)
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        controls = ttk.Frame(tab)
        controls.grid(row=0, column=0, sticky='ew', pady=(0, 8))
        ttk.Button(
            controls,
            text='← เดือนก่อน',
            command=lambda: self.change_calendar_month(-1),
        ).pack(side='left', padx=(0, 6))
        self.calendar_month_variable = tk.StringVar(
            value=MONTH_NAMES[self.calendar_month - 1],
        )
        self.calendar_month_select = ttk.Combobox(
            controls,
            textvariable=self.calendar_month_variable,
            values=MONTH_NAMES,
            state='readonly',
            width=12,
        )
        self.calendar_month_select.pack(side='left', padx=4)
        self.calendar_month_select.bind(
            '<<ComboboxSelected>>',
            self.select_calendar_month,
        )
        self.calendar_year_variable = tk.StringVar(
            value=str(self.calendar_year + 543),
        )
        self.calendar_year_select = ttk.Combobox(
            controls,
            textvariable=self.calendar_year_variable,
            values=tuple(
                str(year + 543)
                for year in range(self.calendar_year - 3, self.calendar_year + 6)
            ),
            state='readonly',
            width=8,
        )
        self.calendar_year_select.pack(side='left', padx=4)
        self.calendar_year_select.bind(
            '<<ComboboxSelected>>',
            self.select_calendar_year,
        )
        self.calendar_clinic_variable = tk.StringVar(value='ทุกคลินิก')
        self.calendar_clinic_select = ttk.Combobox(
            controls,
            textvariable=self.calendar_clinic_variable,
            values=('ทุกคลินิก',),
            state='readonly',
            width=28,
        )
        self.calendar_clinic_select.pack(side='left', padx=4)
        self.calendar_clinic_select.bind(
            '<<ComboboxSelected>>',
            lambda _event: self.render_calendar_grid(),
        )
        ttk.Button(
            controls,
            text='เดือนถัดไป →',
            command=lambda: self.change_calendar_month(1),
        ).pack(side='left', padx=6)
        self.calendar_refresh_button = ttk.Button(
            controls,
            text='โหลดใหม่',
            command=self.load_calendar_month,
        )
        self.calendar_refresh_button.pack(side='left', padx=(6, 0))

        ttk.Label(
            tab,
            textvariable=self.calendar_status_variable,
            wraplength=950,
            justify='left',
        ).grid(row=1, column=0, sticky='ew', pady=(0, 6))

        self.calendar_grid = ttk.Frame(tab)
        self.calendar_grid.grid(row=2, column=0, sticky='nsew')
        for column in range(7):
            self.calendar_grid.columnconfigure(
                column,
                weight=1,
                uniform='calendar-day',
            )
        for week_index in range(6):
            self.calendar_grid.rowconfigure(
                week_index + 1,
                weight=1,
                minsize=72,
            )

        legend = ttk.Frame(tab)
        legend.grid(row=3, column=0, sticky='w', pady=(8, 0))
        ttk.Label(
            legend,
            text='สีวัน: ',
        ).pack(side='left')
        for text, color in (
            ('วันหยุด/สุดสัปดาห์', '#ffeaea'),
            ('วันสำคัญ', '#fff3e0'),
            ('วันพิเศษ', '#e3f2fd'),
        ):
            tk.Label(
                legend,
                text=text,
                background=color,
                padx=6,
                pady=2,
            ).pack(side='left', padx=(0, 6))

        self.render_calendar_grid()
        self.tabs.add(tab, text='ปฏิทินนัดหมาย')
        self.calendar_tab = tab

    def on_tab_changed(self, _event=None):
        if self.tabs.select() == str(self.calendar_tab):
            self.load_calendar_month()

    def selected_mysql_settings(self):
        return {
            key: self.setting_variables[key].get()
            for key in MYSQL_KEYS
        }

    def save_mysql_settings(self):
        try:
            persist_mysql_settings(self.selected_mysql_settings())
        except (OSError, ValueError) as error:
            self.mysql_status_variable.set(f'บันทึก MySQL ไม่สำเร็จ: {error}')
            self.write_log(f'MySQL settings were not saved: {error}')
            messagebox.showerror(
                'บันทึก MySQL ไม่ได้',
                str(error),
                parent=self.root,
            )
            return

        self.mysql_status_variable.set('บันทึกการตั้งค่า MySQL แล้ว')
        self.write_log('MySQL settings saved independently.')
        self.update_config_status()
        messagebox.showinfo(
            'บันทึกสำเร็จ',
            'บันทึกการตั้งค่า MySQL แล้ว โดยไม่เปลี่ยนการตั้งค่า Bot หรือ Apps Script',
            parent=self.root,
        )

    def test_mysql_settings(self):
        if self.mysql_test_button.instate(('disabled',)):
            return
        try:
            settings = validate_mysql_settings(self.selected_mysql_settings())
        except ValueError as error:
            self.mysql_status_variable.set(str(error))
            messagebox.showerror(
                'ทดสอบ MySQL ไม่ได้',
                str(error),
                parent=self.root,
            )
            return

        self.mysql_test_request_id += 1
        request_id = self.mysql_test_request_id
        self.mysql_test_button.configure(state='disabled')
        self.mysql_status_variable.set('กำลังทดสอบการเชื่อมต่อและตารางนัดหมาย...')
        threading.Thread(
            target=self.run_mysql_test,
            args=(request_id, settings),
            daemon=True,
        ).start()

    def run_mysql_test(self, request_id, settings):
        try:
            test_mysql_connection(settings)
            result = None
        except (OSError, ValueError, pymysql.MySQLError) as error:
            result = error
        self.background_results.put(('mysql_test', request_id, result))

    def change_calendar_month(self, offset):
        self.calendar_month += offset
        if self.calendar_month < 1:
            self.calendar_month = 12
            self.calendar_year -= 1
        elif self.calendar_month > 12:
            self.calendar_month = 1
            self.calendar_year += 1
        self.calendar_month_variable.set(MONTH_NAMES[self.calendar_month - 1])
        self.calendar_year_variable.set(str(self.calendar_year + 543))
        known_years = list(self.calendar_year_select['values'])
        if self.calendar_year_variable.get() not in known_years:
            known_years.append(self.calendar_year_variable.get())
            self.calendar_year_select.configure(values=known_years)
        self.load_calendar_month()

    def select_calendar_month(self, _event=None):
        self.calendar_month = MONTH_NAMES.index(self.calendar_month_variable.get()) + 1
        self.load_calendar_month()

    def select_calendar_year(self, _event=None):
        self.calendar_year = int(self.calendar_year_variable.get()) - 543
        self.load_calendar_month()

    def load_calendar_month(self):
        self.calendar_request_id += 1
        request_id = self.calendar_request_id
        year = self.calendar_year
        month = self.calendar_month
        self.calendar_status_variable.set(
            f'กำลังโหลดข้อมูล MySQL สำหรับ {MONTH_NAMES[month - 1]} {year + 543}...'
        )
        self.calendar_refresh_button.configure(state='disabled')
        self.render_calendar_grid()
        threading.Thread(
            target=self.run_calendar_query,
            args=(request_id, year, month),
            daemon=True,
        ).start()

    def run_calendar_query(self, request_id, year, month):
        try:
            data = fetch_month_appointments(load_settings(), year, month)
            result = (data, None)
        except (OSError, ValueError, pymysql.MySQLError) as error:
            result = ({}, error)
        self.background_results.put(('calendar', request_id, result))

    def process_background_results(self):
        while True:
            try:
                task, request_id, result = self.background_results.get_nowait()
            except queue.Empty:
                return

            if task == 'mysql_test':
                if request_id != self.mysql_test_request_id:
                    continue
                self.mysql_test_button.configure(state='normal')
                if result is None:
                    self.mysql_status_variable.set(
                        'เชื่อมต่อ MySQL และพบตาราง oapp/clinic แล้ว',
                    )
                    self.write_log('MySQL connection and calendar tables verified.')
                    messagebox.showinfo(
                        'ทดสอบสำเร็จ',
                        'เชื่อมต่อ MySQL และตรวจพบตาราง oapp/clinic แล้ว',
                        parent=self.root,
                    )
                else:
                    self.mysql_status_variable.set(f'ทดสอบ MySQL ไม่สำเร็จ: {result}')
                    self.write_log(f'MySQL connection test failed: {result}')
                    messagebox.showerror(
                        'ทดสอบ MySQL ไม่สำเร็จ',
                        str(result),
                        parent=self.root,
                    )
                continue

            if task != 'calendar' or request_id != self.calendar_request_id:
                continue
            data, error = result
            self.calendar_refresh_button.configure(state='normal')
            self.calendar_data = data
            self.update_calendar_clinics()
            if error is None:
                self.calendar_status_variable.set(
                    f'โหลดข้อมูลสำเร็จ: {MONTH_NAMES[self.calendar_month - 1]} '
                    f'{self.calendar_year + 543}',
                )
                self.write_log(
                    f'MySQL calendar loaded for {self.calendar_year:04d}-'
                    f'{self.calendar_month:02d}.',
                )
            else:
                self.calendar_status_variable.set(f'โหลดข้อมูล MySQL ไม่สำเร็จ: {error}')
                self.write_log(f'MySQL calendar load failed: {error}')
            self.render_calendar_grid()

    def update_calendar_clinics(self):
        selected = self.calendar_clinic_selection()
        counts = {}
        for day in self.calendar_data.values():
            for clinic in day['clinics']:
                name = clinic['clinic_name']
                counts[name] = counts.get(name, 0) + clinic['count']

        names = sorted(counts, key=lambda name: (-counts[name], name))
        self.calendar_clinic_labels = {'ทุกคลินิก': 'all'}
        labels = ['ทุกคลินิก']
        for name in names:
            label = f'{name} ({counts[name]})'
            labels.append(label)
            self.calendar_clinic_labels[label] = name
        self.calendar_clinic_select.configure(values=labels)
        selected_label = next(
            (
                label for label, name in self.calendar_clinic_labels.items()
                if name == selected
            ),
            'ทุกคลินิก',
        )
        self.calendar_clinic_variable.set(selected_label)

    def calendar_clinic_selection(self):
        labels = getattr(self, 'calendar_clinic_labels', {'ทุกคลินิก': 'all'})
        return labels.get(self.calendar_clinic_variable.get(), 'all')

    def render_calendar_grid(self):
        for child in self.calendar_grid.winfo_children():
            child.destroy()

        for column, weekday in enumerate(WEEKDAYS):
            ttk.Label(
                self.calendar_grid,
                text=weekday,
                anchor='center',
                font=('TkDefaultFont', 10, 'bold'),
            ).grid(row=0, column=column, sticky='ew', padx=2, pady=(0, 3))

        weeks = calendar_module.Calendar(
            firstweekday=calendar_module.SUNDAY,
        ).monthdayscalendar(self.calendar_year, self.calendar_month)
        while len(weeks) < 6:
            weeks.append([0] * 7)

        for week_index, week in enumerate(weeks[:6], start=1):
            for column, day_number in enumerate(week):
                if day_number == 0:
                    ttk.Frame(self.calendar_grid).grid(
                        row=week_index,
                        column=column,
                        sticky='nsew',
                        padx=2,
                        pady=2,
                    )
                    continue

                date_key = (
                    f'{self.calendar_year:04d}-{self.calendar_month:02d}-'
                    f'{day_number:02d}'
                )
                day = self.calendar_data.get(
                    date_key,
                    {'total': 0, 'clinics': []},
                )
                clinic_name = self.calendar_clinic_selection()
                if clinic_name == 'all':
                    count = day['total']
                else:
                    count = next(
                        (
                            clinic['count'] for clinic in day['clinics']
                            if clinic['clinic_name'] == clinic_name
                        ),
                        0,
                    )

                date_value = date(self.calendar_year, self.calendar_month, day_number)
                background, holiday = self.calendar_day_style(date_value)
                label_lines = [str(day_number), f'{count} คน']
                if holiday:
                    label_lines.append(holiday)
                cell = tk.Frame(
                    self.calendar_grid,
                    background=background,
                    borderwidth=1,
                    relief='solid',
                )
                cell.grid(
                    row=week_index,
                    column=column,
                    sticky='nsew',
                    padx=2,
                    pady=2,
                )
                button = tk.Button(
                    cell,
                    text='\\n'.join(label_lines),
                    command=lambda value=date_value: self.show_calendar_details(value),
                    background=background,
                    activebackground=background,
                    foreground='#c62828' if background == '#ffeaea' else '#233044',
                    relief='flat',
                    wraplength=125,
                    justify='center',
                    cursor='hand2',
                )
                button.pack(fill='both', expand=True)

    @staticmethod
    def calendar_day_style(day):
        holiday = PUBLIC_HOLIDAYS.get((day.month, day.day))
        special = SPECIAL_DAYS.get((day.month, day.day))
        if special and not holiday:
            return '#e3f2fd', special
        if holiday:
            return '#fff3e0', holiday
        if day.weekday() in (5, 6):
            return '#ffeaea', ''
        if day == date.today():
            return '#e3f2fd', 'วันนี้'
        return '#fcfcfd', ''

    def show_calendar_details(self, day):
        date_key = day.isoformat()
        details = self.calendar_data.get(
            date_key,
            {'total': 0, 'clinics': []},
        )
        selected = self.calendar_clinic_selection()
        clinics = [
            clinic for clinic in details['clinics']
            if selected == 'all' or clinic['clinic_name'] == selected
        ]
        lines = [
            f"{clinic['clinic_name']}: {clinic['count']} คน"
            for clinic in clinics
        ]
        if not lines:
            lines.append(
                'ไม่มีนัดหมายในคลินิกนี้'
                if selected != 'all'
                else 'ไม่มีนัดหมาย'
            )
        holiday = PUBLIC_HOLIDAYS.get((day.month, day.day))
        special = SPECIAL_DAYS.get((day.month, day.day))
        if holiday:
            lines.append(f'วันหยุด: {holiday}')
        if special:
            lines.append(f'วันสำคัญ: {special}')
        messagebox.showinfo(
            f'รายละเอียด {date_key}',
            '\\n'.join(lines),
            parent=self.root,
        )

    def open_settings(self):
        self.tabs.select(self.settings_tab)

    def settings_from_form(self):
        return {
            key: variable.get()
            for key, variable in self.setting_variables.items()
        }

    def update_config_status(self):
        values = self.settings_from_form()
        try:
            validate_bot_settings(values)
            bot_status = 'Bot พร้อม'
        except ValueError as error:
            bot_status = f'Bot ขาดการตั้งค่า: {error}'

        try:
            validate_sync_settings(values)
            sync_status = 'MySQL sync พร้อม'
        except ValueError as error:
            sync_status = f'MySQL sync ขาดการตั้งค่า: {error}'

        self.config_status_variable.set(f'{bot_status}  |  {sync_status}')

    def toggle_secrets(self):
        show = '' if self.show_secrets_variable.get() else '*'
        for key in SECRET_KEYS:
            self.setting_entries[key].configure(show=show)

    def save_settings(self):
        try:
            save_settings(self.settings_from_form())
        except (OSError, ValueError) as error:
            self.write_log(f'Settings were not saved: {error}')
            messagebox.showerror('บันทึกไม่ได้', str(error), parent=self.root)
            return

        self.write_log('Settings saved to .env.')
        self.update_config_status()
        messagebox.showinfo(
            'บันทึกสำเร็จ',
            'บันทึก .env แล้ว การตั้งค่ามีผลกับ Bot/Scheduler ที่เริ่มใหม่',
            parent=self.root,
        )

    def load_auto_start(self):
        try:
            with STATE_FILE.open('r', encoding='utf-8') as state_file:
                state = json.load(state_file)
        except FileNotFoundError:
            return False, None
        except (OSError, json.JSONDecodeError) as error:
            return False, f'Could not load auto-start setting: {error}'

        if not isinstance(state, dict):
            return False, 'Auto-start settings file must contain a JSON object.'
        return bool(state.get('auto_start_bot', False)), None

    def save_auto_start(self):
        try:
            with STATE_FILE.open('w', encoding='utf-8') as state_file:
                json.dump(
                    {'auto_start_bot': self.auto_start_variable.get()},
                    state_file,
                    indent=2,
                )
        except OSError as error:
            self.write_log(f'Could not save auto-start setting: {error}')
            messagebox.showerror(
                'บันทึกไม่ได้',
                'บันทึกตัวเลือกเริ่ม Bot อัตโนมัติไม่ได้',
                parent=self.root,
            )
            return
        self.write_log(
            'Auto-start Bot enabled.'
            if self.auto_start_variable.get()
            else 'Auto-start Bot disabled.'
        )

    def start_bot(self, automatic=False):
        if self.bot_process and self.bot_process.poll() is None:
            self.write_log('Bot is already running.')
            return

        values = self.settings_from_form()
        try:
            validate_bot_settings(values)
            save_settings(values)
        except (OSError, ValueError) as error:
            self.bot_status_variable.set('ยังไม่พร้อม')
            self.write_log(f'Bot not started: {error}')
            if not automatic:
                messagebox.showerror('เริ่ม Bot ไม่ได้', str(error), parent=self.root)
            return

        self.bot_stop_requested = False
        self.bot_status_variable.set('กำลังเริ่ม')
        self.bot_process = self.start_worker_process('--bot-worker')
        if self.bot_process:
            self.write_log('Starting Discord bot.')
        else:
            self.bot_status_variable.set('เริ่มไม่ได้')
        self.update_button_states()

    def stop_bot(self):
        if not self.bot_process or self.bot_process.poll() is not None:
            self.bot_status_variable.set('หยุดอยู่')
            return
        self.bot_stop_requested = True
        self.bot_status_variable.set('กำลังหยุด')
        self.write_log('Stopping Discord bot.')
        self.bot_process.terminate()
        self.update_button_states()

    def run_sync(self):
        if self.sync_process and self.sync_process.poll() is None:
            self.write_log('MySQL sync is already running.')
            return

        values = self.settings_from_form()
        try:
            validate_sync_settings(values)
            save_settings(values)
        except (OSError, ValueError) as error:
            self.sync_status_variable.set('ยังไม่พร้อม')
            self.write_log(f'MySQL sync not started: {error}')
            messagebox.showerror('ซิงก์ไม่ได้', str(error), parent=self.root)
            return

        confirmed = messagebox.askyesno(
            'ยืนยันการซิงก์',
            'การซิงก์จะแทนที่ข้อมูลในแท็บ Appointments ด้วยข้อมูลล่าสุดจาก MySQL ต้องการทำต่อหรือไม่?',
            parent=self.root,
        )
        if not confirmed:
            return

        self.sync_status_variable.set('กำลังซิงก์')
        self.sync_process = self.start_worker_process('--sync-worker')
        if self.sync_process:
            self.write_log('Started MySQL to Google Sheets sync.')
        else:
            self.sync_status_variable.set('เริ่มไม่ได้')
        self.update_button_states()

    def start_worker_process(self, mode):
        environment = os.environ.copy()
        for key in SETTING_KEYS:
            environment.pop(key, None)
        try:
            return subprocess.Popen(
                worker_command(mode),
                cwd=str(APP_DIRECTORY),
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
        except OSError as error:
            self.write_log(f'Could not start worker {mode}: {error}')
            messagebox.showerror(
                'เริ่มโปรแกรมไม่ได้',
                'เปิดโปรแกรมย่อยไม่สำเร็จ ดูรายละเอียดใน Log',
                parent=self.root,
            )
            return None

    def poll_workers(self):
        self.process_background_results()
        self.update_worker_status('bot')
        self.update_worker_status('sync')
        self.update_button_states()
        self.refresh_log()
        self.root.after(500, self.poll_workers)

    def update_button_states(self):
        bot_running = self.bot_process is not None and self.bot_process.poll() is None
        sync_running = self.sync_process is not None and self.sync_process.poll() is None
        self.start_bot_button.configure(
            state='disabled' if bot_running else 'normal'
        )
        self.stop_bot_button.configure(
            state='normal' if bot_running else 'disabled'
        )
        self.sync_button.configure(
            state='disabled' if sync_running else 'normal'
        )

    def update_worker_status(self, worker_name):
        process_attribute = f'{worker_name}_process'
        process = getattr(self, process_attribute)
        if process is None:
            return

        exit_code = process.poll()
        if exit_code is None:
            if worker_name == 'bot':
                self.bot_status_variable.set('กำลังทำงาน')
            else:
                self.sync_status_variable.set('กำลังซิงก์')
            return

        setattr(self, process_attribute, None)
        if worker_name == 'bot':
            if self.bot_stop_requested:
                self.bot_status_variable.set('หยุดแล้ว')
                self.write_log(f'Bot stopped (exit code {exit_code}).')
            else:
                self.bot_status_variable.set(
                    'ทำงานเสร็จ' if exit_code == 0 else f'Error (exit {exit_code})'
                )
                self.write_log(f'Bot exited with code {exit_code}.')
        elif exit_code == 0:
            self.sync_status_variable.set('ซิงก์สำเร็จ')
            self.write_log('MySQL sync completed successfully.')
        else:
            self.sync_status_variable.set(f'Error (exit {exit_code})')
            self.write_log(f'MySQL sync failed with exit code {exit_code}.')

    def write_log(self, message):
        timestamp = datetime.now(APP_TIMEZONE).strftime('%Y-%m-%d %H:%M:%S')
        try:
            with LOG_FILE.open('a', encoding='utf-8') as log_file:
                log_file.write(f'{timestamp} [APP] {message}\n')
        except OSError as error:
            self.config_status_variable.set(f'เขียน Log ไม่ได้: {error}')
            return

    def refresh_log(self):
        if not LOG_FILE.is_file():
            return

        try:
            with LOG_FILE.open('rb') as log_file:
                log_file.seek(0, 2)
                size = log_file.tell()
                if self.log_position is None or size < self.log_position:
                    start = max(0, size - LOG_TAIL_BYTES)
                    log_file.seek(start)
                    if start:
                        log_file.readline()
                else:
                    log_file.seek(self.log_position)
                new_bytes = log_file.read()
                self.log_position = log_file.tell()
        except OSError as error:
            self.config_status_variable.set(f'อ่าน Log ไม่ได้: {error}')
            return

        if not new_bytes:
            return

        self.log_text.configure(state='normal')
        self.log_text.insert('end', new_bytes.decode('utf-8', errors='replace'))
        line_count = int(self.log_text.index('end-1c').split('.')[0])
        if line_count > 2500:
            self.log_text.delete('1.0', f'{line_count - 2000}.0')
        self.log_text.see('end')
        self.log_text.configure(state='disabled')

    def terminate_process(self, process):
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def close(self):
        if self.sync_process and self.sync_process.poll() is None:
            if not messagebox.askyesno(
                'กำลังซิงก์ข้อมูล',
                'ปิดโปรแกรมจะหยุดการซิงก์ที่กำลังทำงาน ต้องการปิดหรือไม่?',
                parent=self.root,
            ):
                return

        self.terminate_process(self.bot_process)
        self.terminate_process(self.sync_process)
        self.root.destroy()


def main():
    root = tk.Tk()
    AppointmentManager(root)
    root.mainloop()


if __name__ == '__main__':
    worker_modes = {'--bot-worker', '--sync-worker'}
    if len(sys.argv) > 1 and sys.argv[1] in worker_modes:
        raise SystemExit(run_worker(sys.argv[1]))
    main()
