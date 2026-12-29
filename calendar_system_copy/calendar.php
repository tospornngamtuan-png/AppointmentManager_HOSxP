<?php
// calendar.php: ปฏิทินนัดหมายคนไข้
?>
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ปฏิทินนัดหมายคนไข้</title>
    <link rel="stylesheet" href="style.css">
    <style>
        html, body { height: 100%; margin: 0; padding: 0; box-sizing: border-box; }
        body { min-height: 100vh; background: #f5f7fa; }
        .calendar-container {
            width: 100%;
            max-width: 1200px;
            min-width: 0;
            margin: 24px auto 16px auto;
            background: #fff;
            border-radius: 22px;
            box-shadow: 0 4px 32px rgba(31,38,135,0.10);
            padding: 18px 2vw 24px 2vw;
            overflow-x: auto;
            overflow-y: auto;
            max-height: 98vh;
            min-height: 0;
            flex-grow: 1;
            display: flex;
            flex-direction: column;
            align-items: center;
            box-sizing: border-box;
        }
        .calendar-controls {
            display: flex;
            justify-content: center;
            align-items: center;
            margin-bottom: 18px;
            gap: 12px;
            flex-wrap: wrap;
        }
        .calendar-controls select, .calendar-controls button {
            font-size: 1em;
            padding: 6px 12px;
            border-radius: 8px;
            border: 1px solid #b6c6e3;
            background: #f5f7fa;
            cursor: pointer;
        }
        .calendar-controls button {
            background: #e3f2fd;
            color: #1976d2;
            font-weight: bold;
            border: none;
            transition: background 0.18s;
        }
        .calendar-controls button:hover {
            background: #bbdefb;
        }
        .calendar-back-btn {
            font-size: 1em;
            padding: 7px 18px;
            border-radius: 8px;
            background: #e3f2fd;
            color: #1976d2;
            border: none;
            margin-bottom: 18px;
            cursor: pointer;
            transition: background 0.18s;
            align-self: flex-start;
        }
        .calendar-back-btn:hover { background: #bbdefb; }
        .calendar-table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0 6px;
            min-width: 650px;
            background: none;
        }
        .calendar-table th, .calendar-table td {
            width: 14.28%;
            height: 82px;
            text-align: center;
            vertical-align: top;
            border: 1px solid #e0e7ef;
            position: relative;
            cursor: pointer;
            transition: background 0.18s;
            background: #fcfcfd;
            border-radius: 12px;
            padding: 6px 2px 2px 2px;
        }
        .calendar-table th {
            background: #f5f7fa;
            font-weight: bold;
            font-size: 1.08em;
            border-radius: 10px;
            padding: 8px 0;
        }
        .calendar-day {
            font-size: 1.18em;
            font-weight: bold;
            margin-bottom: 2px;
        }
        .calendar-count {
            font-size: 1.05em;
            color: #1976d2;
            margin-top: 4px;
        }
        .calendar-today {
            background: #e3f2fd !important;
            border: 2px solid #90caf9 !important;
        }
        .calendar-holiday {
            background: #ffeaea !important;
            color: #d32f2f !important;
            border: 2px solid #ffcdd2 !important;
        }
        .calendar-govholiday {
            background: #fff3e0 !important;
            color: #ff9800 !important;
            border: 2px solid #ffb74d !important;
        }
        .calendar-specialday {
            background: #e3f2fd !important;
            color: #1976d2 !important;
            border: 2px solid #90caf9 !important;
        }
        .calendar-table td:hover {
            background: #f0f7ff;
            box-shadow: 0 2px 8px rgba(31,38,135,0.08);
        }
        .calendar-popup {
            position: absolute;
            left: 50%;
            top: 100%;
            transform: translateX(-50%);
            min-width: 220px;
            max-width: 92vw;
            background: #fff;
            border-radius: 14px;
            box-shadow: 0 4px 24px rgba(31,38,135,0.13);
            padding: 18px 20px;
            z-index: 99;
            margin-top: 8px;
            display: none;
            word-break: break-word;
        }
        .calendar-popup h4 {
            margin: 0 0 8px 0;
            font-size: 1.08em;
        }
        .calendar-popup ul {
            margin: 0;
            padding: 0 0 0 16px;
            text-align: left;
        }
        .calendar-popup li {
            font-size: 1em;
            margin-bottom: 4px;
        }
        @media (max-width: 900px) {
            .calendar-container { padding: 8px 1vw; }
            .calendar-table { min-width: 320px; }
        }
        @media (max-width: 600px) {
            .calendar-container { padding: 2px 0; margin: 8px 0; border-radius: 0; }
            .calendar-table { min-width: 220px; font-size: 0.97em; }
            .calendar-popup { padding: 10px 2px; font-size: 0.97em; }
        }
    </style>
</head>
<body>
    <div style="display:flex;flex-direction:row;justify-content:center;align-items:flex-start;gap:12px;">
        <div class="calendar-container">
            <div style="display:flex;align-items:center;justify-content:space-between;width:100%;margin-bottom:18px;gap:8px;">
                <button class="calendar-back-btn" onclick="window.location='../index.php'">&larr; กลับหน้าหลัก</button>
                <h2 style="flex:1;text-align:center;margin:0;">ปฏิทินนัดหมายคนไข้</h2>
                <span style="width:120px;"></span>
            </div>
            <div class="calendar-controls">
                <button id="prevMonth">&#8592; เดือนก่อน</button>
                <select id="monthSelect"></select>
                <select id="yearSelect"></select>
                <select id="clinicSelect"><option value="all">ทุกคลินิก</option></select>
                <button id="editHolidaysBtn">แก้ไขวันหยุด</button>
                <button id="nextMonth">เดือนถัดไป &#8594;</button>
            </div>
            <div id="calendar"></div>
        </div>
        <div class="calendar-legend" style="min-width:220px;max-width:320px;background:#fff;border-radius:18px;box-shadow:0 2px 16px rgba(31,38,135,0.10);padding:18px 18px 14px 18px;margin-top:8px;font-size:1.07em;">
            <h3 style="margin-top:0;margin-bottom:10px;font-size:1.13em;">หมายเหตุสีวัน</h3>
            <div style="display:flex;align-items:center;margin-bottom:8px;">
                <span style="display:inline-block;width:22px;height:22px;background:#fff3e0;border:2px solid #ffb74d;border-radius:7px;margin-right:10px;"></span>
                <span>วันหยุดราชการ</span>
            </div>
            <div style="display:flex;align-items:center;margin-bottom:8px;">
                <span style="display:inline-block;width:22px;height:22px;background:#ffeaea;border:2px solid #ffcdd2;border-radius:7px;margin-right:10px;"></span>
                <span>วันเสาร์/อาทิตย์</span>
            </div>
            <div style="display:flex;align-items:center;margin-bottom:8px;">
                <span style="display:inline-block;width:22px;height:22px;background:#e3f2fd;border:2px solid #90caf9;border-radius:7px;margin-right:10px;"></span>
                <span>วันสำคัญอื่นๆ</span>
            </div>
            <div style="display:flex;align-items:center;margin-bottom:8px;">
                <span style="display:inline-block;width:22px;height:22px;background:#e3f2fd;border:2px solid #90caf9;border-radius:7px;margin-right:10px;"></span>
                <span>วันปัจจุบัน (วันนี้)</span>
            </div>
        </div>
    </div>
    <div class="calendar-container" id="calendar-container">
    </div>
    
    <!-- Edit Holidays Modal -->
    <div id="holidayModal" style="display:none;position:fixed;left:0;top:0;width:100vw;height:100vh;background:rgba(0,0,0,0.45);align-items:center;justify-content:center;z-index:200;">
        <div style="background:#fff;padding:18px;border-radius:12px;max-width:520px;width:92%;box-shadow:0 8px 40px rgba(0,0,0,0.2);">
            <h3 style="margin-top:0;">แก้ไขวันหยุดพิเศษ (ต้องใส่รหัส)</h3>
            <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;">
                <input id="authCode" placeholder="รหัสผู้ดูแล" style="flex:0 0 140px;padding:8px;border:1px solid #ccc;border-radius:8px;" />
                <input id="timeCode" placeholder="" style="flex:0 0 100px;padding:8px;border:1px solid #ccc;border-radius:8px;" />
                <select id="modalYear" style="padding:8px;border-radius:8px;border:1px solid #ccc;"></select>
                <button id="addHolidayRow" style="padding:8px 12px;border-radius:8px;background:#1976d2;color:#fff;border:none;">เพิ่ม</button>
            </div>
            <div id="holidayRows" style="max-height:360px;overflow:auto;padding:6px;border:1px dashed #e0e0e0;border-radius:8px;background:#fafafa;"></div>
            <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:10px;">
                <button id="saveHolidaysBtn" style="padding:8px 12px;border-radius:8px;background:#4caf50;color:#fff;border:none;">บันทึก</button>
                <button id="closeHolidayModal" style="padding:8px 12px;border-radius:8px;background:#e0e0e0;border:none;">ปิด</button>
            </div>
        </div>
    </div>
    
    <script>
    // Server-provided holiday overrides (loaded on start)
    let serverHolidayOverrides = {};

    // Load overrides from server (save_holidays.php?action=get)
    function loadHolidayOverrides() {
        return fetch('save_holidays.php?action=get')
            .then(r => r.json())
            .then(json => { serverHolidayOverrides = json || {}; })
            .catch(err => { console.warn('ไม่สามารถโหลดวันหยุดพิเศษจากเซิร์ฟเวอร์ได้', err); serverHolidayOverrides = {}; });
    }

    // Helper to merge server overrides into getGovHolidays per-year lookup
    const originalGetGovHolidays = getGovHolidays;
    function getGovHolidays(year) {
        // call original implementation (which is declared above) by name collision trick
        // we will reconstruct base holidays by duplicating original logic here minimally
        // For simplicity, call the original function body via evaluating the function string is complex;
        // Instead, we'll compute base holidays by reusing the same fixed set here.
        let holidays = {};
        holidays[`${year}-01-01`] = 'วันขึ้นปีใหม่';
        holidays[`${year}-02-14`] = 'วันวาเลนไทน์ (ไม่ใช่วันหยุดราชการ)';
        holidays[`${year}-04-06`] = 'วันจักรี';
        holidays[`${year}-04-13`] = 'วันสงกรานต์ (เริ่ม)';
        holidays[`${year}-04-14`] = 'วันสงกรานต์';
        holidays[`${year}-04-15`] = 'วันสงกรานต์ (สิ้นสุด)';
        holidays[`${year}-05-01`] = 'วันแรงงานแห่งชาติ';
        holidays[`${year}-05-04`] = 'วันฉัตรมงคล / วันพระราชพิธี';
        holidays[`${year}-07-28`] = 'วันเฉลิมพระชนมพรรษา รัชกาลที่ ๑๐';
        holidays[`${year}-08-12`] = 'วันแม่แห่งชาติ';
        holidays[`${year}-10-13`] = 'วันคล้ายวันสวรรคต ร.9';
        holidays[`${year}-10-23`] = 'วันปิยมหาราช';
        holidays[`${year}-12-05`] = 'วันพ่อแห่งชาติ / วันเฉลิมพระชนมพรรษา';
        holidays[`${year}-12-10`] = 'วันรัฐธรรมนูญ';
        holidays[`${year}-12-31`] = 'วันสิ้นปี';
        holidays[`${year}-01-16`] = 'วันครู (ตัวอย่าง)';
        holidays[`${year}-02-03`] = 'วันทหารผ่านศึก (ตัวอย่าง)';
        // merge server overrides if present for this year
        if (serverHolidayOverrides && serverHolidayOverrides[year]) {
            Object.keys(serverHolidayOverrides[year]).forEach(d => {
                holidays[d] = serverHolidayOverrides[year][d];
            });
        }
        return holidays;
    }

    // Modal and editing logic
    const editBtn = document.getElementById('editHolidaysBtn');
    const modal = document.getElementById('holidayModal');
    const closeModal = document.getElementById('closeHolidayModal');
    const addRowBtn = document.getElementById('addHolidayRow');
    const holidayRows = document.getElementById('holidayRows');
    const modalYear = document.getElementById('modalYear');
    const saveHolidaysBtn = document.getElementById('saveHolidaysBtn');
    const authCodeInput = document.getElementById('authCode');

    function populateModalYearOptions() {
        modalYear.innerHTML = '';
        const start = thisYear - 3;
        for (let y = start; y <= thisYear + 5; y++) {
            let opt = document.createElement('option'); opt.value = y; opt.text = y + 543;
            if (y === year) opt.selected = true;
            modalYear.appendChild(opt);
        }
    }

    function renderHolidayRowsForYear(y) {
        holidayRows.innerHTML = '';
        const map = (serverHolidayOverrides && serverHolidayOverrides[y]) ? serverHolidayOverrides[y] : {};
        // show only entries for the currently selected calendar month to avoid huge lists
        const monthPad = String(month).padStart(2,'0');
        const keys = Object.keys(map).filter(d => {
            return d.indexOf(`${y}-${monthPad}-`) === 0;
        }).sort();
        keys.forEach(d => {
            addHolidayRow(d, map[d]);
        });
        // allow an empty row if none for this month
        if (keys.length === 0) addHolidayRow('', '');
    }

    function addHolidayRow(dateStr = '', label = '') {
        // default new rows to the modal year + currently selected month
        if (!dateStr) {
            const m = String(month).padStart(2,'0');
            const y = modalYear.value || String(year);
            dateStr = `${y}-${m}-01`;
        }
        const row = document.createElement('div');
        row.style.display = 'flex'; row.style.gap = '8px'; row.style.marginBottom = '6px';
    const d = document.createElement('input'); d.type = 'date'; d.value = dateStr; d.style.flex = '0 0 150px'; d.style.padding='6px';
        const t = document.createElement('input'); t.type = 'text'; t.value = label; t.placeholder = 'คำอธิบายวันหยุด'; t.style.flex = '1'; t.style.padding='6px';
        const del = document.createElement('button'); del.textContent='ลบ'; del.style.background='#e53935'; del.style.color='#fff'; del.style.border='none'; del.style.padding='6px 8px'; del.style.borderRadius='6px';
        del.onclick = () => row.remove();
        row.appendChild(d); row.appendChild(t); row.appendChild(del);
        holidayRows.appendChild(row);
    }

    editBtn.onclick = async function() {
        await loadHolidayOverrides();
        populateModalYearOptions();
    // make modal year default to current calendar year
    modalYear.value = String(year);
    renderHolidayRowsForYear(year);
    // leave timeCode blank for user to enter
        modal.style.display = 'flex';
    };
    closeModal.onclick = function() { modal.style.display = 'none'; };
    addRowBtn.onclick = function() { addHolidayRow('', ''); };

    // when modal year changes, re-render rows for that year
    modalYear.onchange = function() {
        const y = parseInt(this.value);
        renderHolidayRowsForYear(y);
    };

    saveHolidaysBtn.onclick = function() {
        const code = authCodeInput.value.trim();
        if(!code) { alert('ต้องใส่รหัสผู้ดูแล'); return; }
        const y = parseInt(modalYear.value);
        const rows = Array.from(holidayRows.children);
        const obj = {};
        rows.forEach(r => {
            const dateInput = r.querySelector('input[type="date"]');
            const textInput = r.querySelector('input[type="text"]');
            if(dateInput && dateInput.value) obj[dateInput.value] = textInput.value || '';
        });
        // send to server
        const form = new FormData();
        form.append('action','save');
    form.append('code', code);
    form.append('timecode', document.getElementById('timeCode').value || '');
    form.append('year', y);
    form.append('month', month);
        form.append('holidays', JSON.stringify(obj, null, 2));
        fetch('save_holidays.php?action=save', { method: 'POST', body: form })
            .then(r => r.json())
            .then(j => {
                if(j && j.ok) {
                    alert('บันทึกสำเร็จ');
                    modal.style.display = 'none';
                    // reload overrides and re-render calendar
                    loadHolidayOverrides().then(()=> renderCalendar(month, year));
                } else {
                    if (j && j.error === 'auth_failed') {
                        alert('การยืนยันล้มเหลว');
                    } else {
                        alert('เกิดข้อผิดพลาด: ' + (j.error||JSON.stringify(j)));
                    }
                }
            }).catch(e => { alert('ไม่สามารถบันทึกได้'); console.error(e); });
    };

    // Load overrides at startup
    loadHolidayOverrides().then(()=> renderCalendar(month, year));

    const calendarEl = document.getElementById('calendar');
    const monthSelect = document.getElementById('monthSelect');
    const yearSelect = document.getElementById('yearSelect');
    const clinicSelect = document.getElementById('clinicSelect');
    const prevMonthBtn = document.getElementById('prevMonth');
    const nextMonthBtn = document.getElementById('nextMonth');
    let appointments = {};
    let allClinics = [];
    let today = new Date();
    let month = today.getMonth()+1;
    let year = today.getFullYear();
    let selectedClinic = 'all';
    // สร้าง dropdown เดือน/ปี
    const monthNames = ['มกราคม','กุมภาพันธ์','มีนาคม','เมษายน','พฤษภาคม','มิถุนายน','กรกฎาคม','สิงหาคม','กันยายน','ตุลาคม','พฤศจิกายน','ธันวาคม'];
    for(let i=1;i<=12;i++) {
        let opt = document.createElement('option');
        opt.value = i; opt.text = monthNames[i-1];
        if(i===month) opt.selected = true;
        monthSelect.appendChild(opt);
    }
    let thisYear = today.getFullYear();
    for(let y=thisYear-3;y<=thisYear+2;y++) {
        let opt = document.createElement('option');
        opt.value = y; opt.text = y+543;
        if(y===year) opt.selected = true;
        yearSelect.appendChild(opt);
    }
    function renderClinicDropdown() {
        // สร้าง dropdown คลินิกใหม่ โดยเรียงตามจำนวนการนัดหมายในเดือนนั้นมากสุดขึ้นก่อน
        let old = clinicSelect.value;
        clinicSelect.innerHTML = '<option value="all">ทุกคลินิก</option>';
        // นับจำนวนแต่ละคลินิกเฉพาะ appointments ของเดือนนั้น
        let clinicCounts = {};
        Object.values(appointments).forEach(day => {
            if(day.clinics) {
                day.clinics.forEach(c => {
                    clinicCounts[c.clinic_name] = (clinicCounts[c.clinic_name]||0) + c.count;
                });
            }
        });
        // เรียงคลินิกตามจำนวนมากสุดในเดือนนั้น
        let sortedClinics = Object.keys(clinicCounts).sort((a,b) => clinicCounts[b]-clinicCounts[a]);
        sortedClinics.forEach(c => {
            let opt = document.createElement('option');
            opt.value = c;
            opt.text = c + (clinicCounts[c] ? ` (${clinicCounts[c]})` : '');
            if(c === old) opt.selected = true;
            clinicSelect.appendChild(opt);
        });
    }
    // กำหนดวันหยุดราชการและวันสำคัญแบบ dynamic ตามปี
    function getGovHolidays(year) {
        let holidays = {};
            // Comprehensive (fixed) public holidays and placeholders for movable Buddhist holidays.
            // Note: Some Buddhist holidays (มาฆบูชา, วิสาขบูชา, อาสาฬหบูชา, เข้าพรรษา) follow the lunar calendar
            // and must be provided per-year. Use the perYearOverrides table below to set exact dates for
            // BE years (or Gregorian year) when known. By default we return a rich set of fixed holidays.
            // Fixed-date public holidays
            holidays[`${year}-01-01`] = 'วันขึ้นปีใหม่';
            // New Year holiday (บางครั้งมีวันที่ 2 เป็นวันหยุดชดเชย) - user can add per-year overrides
            holidays[`${year}-02-14`] = 'วันวาเลนไทน์ (ไม่ใช่วันหยุดราชการ)';
            // Chakri Day
            holidays[`${year}-04-06`] = 'วันจักรี';
            // Songkran (สงกรานต์)
            holidays[`${year}-04-13`] = 'วันสงกรานต์ (เริ่ม)';
            holidays[`${year}-04-14`] = 'วันสงกรานต์';
            holidays[`${year}-04-15`] = 'วันสงกรานต์ (สิ้นสุด)';
            // Labour Day
            holidays[`${year}-05-01`] = 'วันแรงงานแห่งชาติ';
            // Coronation / Chakri related (ฉัตรมงคล / วันเฉลิมพระราชพิธี)
            holidays[`${year}-05-04`] = 'วันฉัตรมงคล / วันพระราชพิธี';
            // Royal and national days
            holidays[`${year}-07-28`] = 'วันเฉลิมพระชนมพรรษา รัชกาลที่ ๑๐';
            holidays[`${year}-08-12`] = 'วันแม่แห่งชาติ';
            holidays[`${year}-10-13`] = 'วันคล้ายวันสวรรคต ร.9';
            holidays[`${year}-10-23`] = 'วันปิยมหาราช';
            holidays[`${year}-12-05`] = 'วันพ่อแห่งชาติ / วันเฉลิมพระชนมพรรษา';
            holidays[`${year}-12-10`] = 'วันรัฐธรรมนูญ';
            holidays[`${year}-12-31`] = 'วันสิ้นปี';

            // Additional common observances (not always public holidays but useful to display)
            holidays[`${year}-01-16`] = 'วันครู (ตัวอย่าง)';
            holidays[`${year}-02-03`] = 'วันทหารผ่านศึก (ตัวอย่าง)';

            // Per-year overrides for movable holidays (lunar-based). Add entries for the Gregorian year when known.
            // You can add BE year keys like 2569 -> Gregorian 2026 mapping if preferred. Here we use Gregorian year.
            const perYearOverrides = {
                // Example: Gregorian 2026 (BE 2569)
                2026: {
                    // Fill accurate lunar holiday dates here (format 'YYYY-MM-DD') if you know them.
                    // Common Buddhist holidays to set: Makha Bucha (มาฆบูชา), Visakha Bucha (วิสาขบูชา), Asalha Bucha (อาสาฬหบูชา), Khao Phansa (เข้าพรรษา)
                    // Example placeholders (please verify official dates):
                    //'2026-02-xx': 'มาฆบูชา',
                    //'2026-05-xx': 'วิสาขบูชา',
                    //'2026-07-xx': 'อาสาฬหบูชา',
                    //'2026-07-xx': 'เข้าพรรษา',
                    // If there are special one-off royal or national holidays in 2026, add them here.
                }
            };

            if (perYearOverrides[year]) {
                Object.keys(perYearOverrides[year]).forEach(d => {
                    holidays[d] = perYearOverrides[year][d];
                });
            }

            // Merge any server-side overrides saved via the editor
            try {
                if (typeof serverHolidayOverrides !== 'undefined' && serverHolidayOverrides && serverHolidayOverrides[year]) {
                    Object.keys(serverHolidayOverrides[year]).forEach(d => {
                        holidays[d] = serverHolidayOverrides[year][d];
                    });
                }
            } catch(e) {
                // ignore
            }

            return holidays;
    }
    function getSpecialDays(year) {
        let days = {};
        // วันวาเลนไทน์
        days[`${year}-02-14`] = 'วันวาเลนไทน์';
        // วันช้างไทย
        days[`${year}-03-13`] = 'วันช้างไทย';
        // วันสิ่งแวดล้อมโลก
        days[`${year}-06-05`] = 'วันสิ่งแวดล้อมโลก';
        // วันเด็กสากล
        days[`${year}-11-20`] = 'วันเด็กสากล';
        return days;
    }
    function renderCalendar(month, year) {
        const govHolidays = getGovHolidays(year);
        const specialDays = getSpecialDays(year);
        fetch(`get_appointments.php?month=${month}&year=${year}`)
        .then(res => res.json())
        .then(data => {
            appointments = data;
            // รวมรายชื่อคลินิกทั้งหมดในเดือนนี้
            let clinicsSet = new Set();
            Object.values(appointments).forEach(day => {
                if(day.clinics) day.clinics.forEach(c => clinicsSet.add(c.clinic_name));
            });
            allClinics = Array.from(clinicsSet).sort();
            renderClinicDropdown();
            const firstDay = new Date(year, month-1, 1);
            const lastDay = new Date(year, month, 0);
            let html = '<table class="calendar-table">';
            html += '<tr><th>อา</th><th>จ</th><th>อ</th><th>พ</th><th>พฤ</th><th>ศ</th><th>ส</th></tr><tr>';
            let dayOfWeek = firstDay.getDay();
            for(let i=0;i<dayOfWeek;i++) html += '<td></td>';
            for(let d=1;d<=lastDay.getDate();d++) {
                let dateStr = `${year}-${String(month).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
                let isToday = (new Date()).toDateString() === (new Date(year,month-1,d)).toDateString();
                let count = 0;
                if(selectedClinic==='all') {
                    count = appointments[dateStr]?.total||0;
                } else if(appointments[dateStr]?.clinics) {
                    let found = appointments[dateStr].clinics.find(c=>c.clinic_name===selectedClinic);
                    count = found ? found.count : 0;
                }
                // กำหนด class สี
                let dayClass = '';
                let dayObj = new Date(year, month-1, d);
                let dow = dayObj.getDay();
                if (dow === 0 || dow === 6) dayClass = 'calendar-holiday'; // อาทิตย์/เสาร์
                if (govHolidays[dateStr]) dayClass = 'calendar-govholiday';
                if (specialDays[dateStr]) dayClass = 'calendar-specialday';
                if (isToday) dayClass += ' calendar-today';
                html += `<td class="${dayClass}" data-date="${dateStr}">
                    <div class="calendar-day">${d}</div>
                    <div class="calendar-count">${count} คน</div>`;
                // แสดงชื่อวันหยุดราชการและวันสำคัญในช่องวันที่ทันที
                if (govHolidays[dateStr]) html += `<div class="calendar-holiday-label" style="color:#ff9800;font-size:0.95em;font-weight:bold;">${govHolidays[dateStr]}</div>`;
                if (specialDays[dateStr]) html += `<div class="calendar-specialday-label" style="color:#1976d2;font-size:0.95em;font-weight:bold;">${specialDays[dateStr]}</div>`;
                html += `<div class="calendar-popup" id="popup-${dateStr}"></div></td>`;
                if((dayOfWeek+d)%7===0) html+='</tr><tr>';
            }
            html += '</tr></table>';
            calendarEl.innerHTML = html;
            document.querySelectorAll('.calendar-table td[data-date]').forEach(td => {
                td.addEventListener('click', function(e) {
                    const date = this.getAttribute('data-date');
                    const popup = document.getElementById('popup-'+date);
                    if (!popup) return;
                    if (popup.style.display==='block') { popup.style.display='none'; return; }
                    document.querySelectorAll('.calendar-popup').forEach(p=>p.style.display='none');
                    let html = `<h4>รายละเอียด ${date}</h4><ul>`;
                    if (appointments[date] && appointments[date].clinics) {
                        let clinics = appointments[date].clinics;
                        if(selectedClinic==='all') {
                            clinics.forEach(c => {
                                html += `<li>${c.clinic_name}: <b>${c.count}</b> คน</li>`;
                            });
                        } else {
                            let found = clinics.find(c=>c.clinic_name===selectedClinic);
                            if(found) html += `<li>${found.clinic_name}: <b>${found.count}</b> คน</li>`;
                            else html += '<li>ไม่มีนัดหมายในคลินิกนี้</li>';
                        }
                    } else {
                        html += '<li>ไม่มีนัดหมาย</li>';
                    }
                    html += '</ul>';
                    popup.innerHTML = html;
                    popup.style.display = 'block';
                    setTimeout(() => {
                        const rect = popup.getBoundingClientRect();
                        if(rect.right > window.innerWidth) {
                            popup.style.left = 'auto';
                            popup.style.right = '0';
                            popup.style.transform = 'none';
                        } else {
                            popup.style.left = '50%';
                            popup.style.right = 'auto';
                            popup.style.transform = 'translateX(-50%)';
                        }
                        if(rect.bottom > window.innerHeight) {
                            popup.style.top = 'auto';
                            popup.style.bottom = '100%';
                            popup.style.marginTop = '0';
                            popup.style.marginBottom = '8px';
                        } else {
                            popup.style.top = '100%';
                            popup.style.bottom = 'auto';
                            popup.style.marginTop = '8px';
                            popup.style.marginBottom = '0';
                        }
                    }, 10);
                    e.stopPropagation();
                });
            });
            document.body.onclick = function(e) {
                if(!e.target.closest('.calendar-table td')) {
                    document.querySelectorAll('.calendar-popup').forEach(p=>p.style.display='none');
                }
            };
        });
    }
    monthSelect.onchange = function() {
        month = parseInt(this.value);
        renderCalendar(month, year);
    };
    yearSelect.onchange = function() {
        year = parseInt(this.value);
        renderCalendar(month, year);
    };
    clinicSelect.onchange = function() {
        selectedClinic = this.value;
        renderCalendar(month, year);
    };
    prevMonthBtn.onclick = function() {
        month--;
        if(month<1) { month=12; year--; yearSelect.value=year; }
        monthSelect.value=month;
        renderCalendar(month, year);
    };
    nextMonthBtn.onclick = function() {
        month++;
        if(month>12) { month=1; year++; yearSelect.value=year; }
        monthSelect.value=month;
        renderCalendar(month, year);
    };
    renderCalendar(month, year);
    </script>
</body>
</html>
