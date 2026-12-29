const SPREADSHEET_ID = '1uzuwITkauxcMdrJgS9qTKQydz7JAiMt6u2wgt6WGf3s';
const APPOINTMENTS_SHEET = 'Appointments';
const HOLIDAYS_SHEET = 'Holidays';
const TIME_ZONE = 'Asia/Bangkok';

// Set SYNC_TOKEN, HOLIDAY_ADMIN_CODE, and BOT_API_TOKEN in Script Properties.
function doGet() {
  return HtmlService.createHtmlOutputFromFile('index')
    .setTitle('ปฏิทินนัดหมายคนไข้')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function doPost(e) {
  try {
    if (!e || !e.postData || !e.postData.contents) {
      throw new Error('Missing request body');
    }
    const payload = JSON.parse(e.postData.contents);

    if (payload.action === 'bot_calendar') {
      authorizeBotRequest_(payload.token);
      return jsonOutput_({
        status: 'success',
        data: getCalendarData(payload.month, payload.year)
      });
    }
    if (payload.action === 'bot_save_holiday') {
      authorizeBotRequest_(payload.token);
      return jsonOutput_({
        status: 'success',
        result: saveHolidayEntryFromBot_(payload.date, payload.description)
      });
    }

    const token = PropertiesService.getScriptProperties().getProperty('SYNC_TOKEN');
    if (!token) {
      throw new Error('Missing SYNC_TOKEN in Script Properties');
    }
    if (payload.token !== token) {
      throw new Error('Unauthorized');
    }
    if (!Array.isArray(payload.data) || !payload.data.length ||
        !Array.isArray(payload.data[0])) {
      throw new Error('No tabular data provided');
    }

    const rows = payload.data;
    const width = rows[0].length;
    if (!width || rows.some(function(row) {
      return !Array.isArray(row) || row.length !== width;
    })) {
      throw new Error('Data rows must have the same number of columns');
    }

    const sheet = getOrCreateSheet_(APPOINTMENTS_SHEET, ['date', 'clinic_name', 'count']);
    if (payload.mode === 'replace') {
      sheet.clearContents();
      sheet.getRange(1, 1, rows.length, width).setValues(rows);
    } else {
      sheet.getRange(sheet.getLastRow() + 1, 1, rows.length, width).setValues(rows);
    }

    return jsonOutput_({ status: 'success', rows_written: rows.length });
  } catch (error) {
    return jsonOutput_({ status: 'error', message: error.message });
  }
}

function getCalendarData(month, year) {
  month = Number(month);
  year = Number(year);
  if (!Number.isInteger(month) || month < 1 || month > 12 ||
      !Number.isInteger(year) || year < 1900 || year > 9999) {
    throw new Error('Invalid month or year');
  }

  const monthPrefix = year + '-' + pad2_(month) + '-';
  const appointments = {};
  const appointmentSheet = getOrCreateSheet_(
    APPOINTMENTS_SHEET, ['date', 'clinic_name', 'count']
  );
  const appointmentValues = appointmentSheet.getDataRange().getValues();
  for (let i = 1; i < appointmentValues.length; i++) {
    const row = appointmentValues[i];
    const date = normalizeDate_(row[0]);
    if (!date || date.indexOf(monthPrefix) !== 0) continue;

    const clinicName = String(row[1] || 'ไม่ระบุคลินิก');
    const count = Number(row[2]) || 0;
    if (!appointments[date]) appointments[date] = { total: 0, clinics: [] };
    appointments[date].total += count;
    const existing = appointments[date].clinics.find(function(item) {
      return item.clinic_name === clinicName;
    });
    if (existing) existing.count += count;
    else appointments[date].clinics.push({ clinic_name: clinicName, count: count });
  }

  const holidayOverrides = {};
  const holidaySheet = getOrCreateSheet_(HOLIDAYS_SHEET, ['date', 'description']);
  const holidayValues = holidaySheet.getDataRange().getValues();
  for (let i = 1; i < holidayValues.length; i++) {
    const date = normalizeDate_(holidayValues[i][0]);
    if (date && date.indexOf(monthPrefix) === 0) {
      holidayOverrides[date] = String(holidayValues[i][1] || '');
    }
  }

  return { appointments: appointments, holidayOverrides: holidayOverrides };
}

function saveHolidayOverrides(year, month, entries, adminCode) {
  year = Number(year);
  month = Number(month);
  if (!Number.isInteger(year) || year < 1900 || year > 9999 ||
      !Number.isInteger(month) || month < 1 || month > 12 ||
      !Array.isArray(entries)) {
    throw new Error('ข้อมูลวันหยุดไม่ถูกต้อง');
  }

  const expectedCode = PropertiesService.getScriptProperties()
    .getProperty('HOLIDAY_ADMIN_CODE');
  if (!expectedCode) {
    throw new Error('ยังไม่ได้ตั้งค่า HOLIDAY_ADMIN_CODE ใน Script Properties');
  }
  if (String(adminCode || '').trim() !== expectedCode.trim()) {
    throw new Error('รหัสยืนยันไม่ถูกต้อง');
  }

  const monthPrefix = year + '-' + pad2_(month) + '-';
  const cleanedEntries = [];
  const seenDates = {};
  entries.forEach(function(entry) {
    const date = String(entry.date || '');
    const description = String(entry.description || '').trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || date.indexOf(monthPrefix) !== 0 ||
        !isValidDate_(date) || !description) {
      throw new Error('กรุณาระบุวันที่และรายละเอียดให้ถูกต้อง');
    }
    if (seenDates[date]) throw new Error('พบวันที่ซ้ำกัน: ' + date);
    seenDates[date] = true;
    cleanedEntries.push([date, description]);
  });

  return writeHolidayEntriesForMonth_(year, month, cleanedEntries, true);
}

function saveHolidayEntryFromBot_(date, description) {
  date = String(date || '');
  description = String(description || '').trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !isValidDate_(date) || !description) {
    throw new Error('กรุณาระบุวันที่และรายละเอียดให้ถูกต้อง');
  }

  const year = Number(date.substring(0, 4));
  const month = Number(date.substring(5, 7));
  return writeHolidayEntriesForMonth_(year, month, [[date, description]], false);
}

function authorizeBotRequest_(token) {
  const expectedToken = PropertiesService.getScriptProperties()
    .getProperty('BOT_API_TOKEN');
  if (!expectedToken) {
    throw new Error('Missing BOT_API_TOKEN in Script Properties');
  }
  if (String(token || '') !== expectedToken) {
    throw new Error('Unauthorized bot request');
  }
}

function writeHolidayEntriesForMonth_(year, month, entries, replaceMonth) {
  const monthPrefix = year + '-' + pad2_(month) + '-';
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const sheet = getOrCreateSheet_(HOLIDAYS_SHEET, ['date', 'description']);
    const values = sheet.getDataRange().getValues();
    const datesToReplace = {};
    entries.forEach(function(entry) {
      datesToReplace[entry[0]] = true;
    });
    const keptRows = [values[0]];
    for (let i = 1; i < values.length; i++) {
      const date = normalizeDate_(values[i][0]);
      const shouldReplace = replaceMonth
        ? date && date.indexOf(monthPrefix) === 0
        : Object.prototype.hasOwnProperty.call(datesToReplace, date);
      if (!date || !shouldReplace) {
        keptRows.push(values[i]);
      }
    }
    const newRows = keptRows.concat(entries);
    sheet.clearContents();
    sheet.getRange(1, 1, newRows.length, 2).setValues(newRows);
  } finally {
    lock.releaseLock();
  }

  return { ok: true };
}

function isValidDate_(dateText) {
  const parts = dateText.split('-').map(Number);
  const date = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  return date.getUTCFullYear() === parts[0] &&
    date.getUTCMonth() === parts[1] - 1 &&
    date.getUTCDate() === parts[2];
}

function normalizeDate_(value) {
  if (value instanceof Date && !isNaN(value.getTime())) {
    return Utilities.formatDate(value, TIME_ZONE, 'yyyy-MM-dd');
  }
  const text = String(value || '').trim();
  const match = text.match(/^(\d{4}-\d{2}-\d{2})/);
  return match && isValidDate_(match[1]) ? match[1] : '';
}

function getOrCreateSheet_(name, headers) {
  const spreadsheet = SpreadsheetApp.openById(SPREADSHEET_ID);
  let sheet = spreadsheet.getSheetByName(name);
  const isNewSheet = !sheet;
  if (isNewSheet) sheet = spreadsheet.insertSheet(name);
  if (isNewSheet || sheet.getLastRow() === 0) {
    sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  }
  if (isNewSheet && name === HOLIDAYS_SHEET) {
    sheet.getRange(2, 1, 9, 2).setValues([
      ['2026-12-07', 'หยุด'],
      ['2026-07-29', 'หยุด'],
      ['2026-07-30', 'หยุด'],
      ['2026-07-31', 'อาจมีการหยุด'],
      ['2026-06-01', 'หยุด'],
      ['2026-06-02', 'อาจมีการหยุด'],
      ['2026-06-03', 'หยุด'],
      ['2026-03-03', 'หยุดวันมาฆบูชา'],
      ['2026-05-13', 'หยุดวันพืชมงคลจรดพระนังคัลแรกนาขวัญ']
    ]);
  }
  return sheet;
}

function pad2_(value) {
  return ('0' + value).slice(-2);
}

function jsonOutput_(value) {
  return ContentService.createTextOutput(JSON.stringify(value))
    .setMimeType(ContentService.MimeType.JSON);
}
