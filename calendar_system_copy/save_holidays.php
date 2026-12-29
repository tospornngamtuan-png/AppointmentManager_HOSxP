<?php
// save_holidays.php
// Simple endpoint to get/save per-year holiday overrides stored in JSON.
// Protected by a simple code (not secure for production).

header('Content-Type: application/json; charset=utf-8');

$store = __DIR__ . DIRECTORY_SEPARATOR . 'holidays_overrides.json';

function read_store($path) {
    if(!file_exists($path)) return [];
    $txt = file_get_contents($path);
    $j = json_decode($txt, true);
    return is_array($j) ? $j : [];
}

function write_store($path, $data) {
    return file_put_contents($path, json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
}

$action = $_REQUEST['action'] ?? 'get';
if($action === 'get') {
    $data = read_store($store);
    echo json_encode($data);
    exit;
}

// Save: require POST with code and year and holidays object
if($action === 'save') {
    $code = $_POST['code'] ?? '';
    $timecode = $_POST['timecode'] ?? '';
    $year = intval($_POST['year'] ?? 0);
    $holidays = $_POST['holidays'] ?? null; // expected JSON string
    // first check admin code
    if($code !== '11377') {
        http_response_code(403);
        echo json_encode(['error' => 'auth_failed']);
        exit;
    }
    // then check timecode matching current Thailand time (HHMM) with small tolerance (±2 minutes)
    if(!$timecode || !preg_match('/^\d{3,4}$/', $timecode)) {
        http_response_code(403);
        echo json_encode(['error' => 'auth_failed']);
        exit;
    }
    // normalize to 4 digits
    $timecode = str_pad($timecode, 4, '0', STR_PAD_LEFT);
    // compute Thailand current time
    $dt = new DateTime('now', new DateTimeZone('UTC'));
    $dt->modify('+7 hours');
    $hh = $dt->format('H'); $mm = $dt->format('i');
    $current = intval($hh . $mm);
    $posted = intval($timecode);
    $diffMinutes = abs(($current - $posted) / 1); // simple minute-like diff when both HHMM
    // allow small tolerance: since HHMM math can be tricky at hour boundaries, compute minutes since midnight
    $currentMinutes = intval($hh) * 60 + intval($mm);
    $postedMinutes = intval(substr($timecode,0,2)) * 60 + intval(substr($timecode,2,2));
    $delta = abs($currentMinutes - $postedMinutes);
    if($delta > 2) {
        http_response_code(403);
        echo json_encode(['error' => 'auth_failed']);
        exit;
    }
    if($year < 1900 || !$holidays) {
        http_response_code(400);
        echo json_encode(['error' => 'ข้อมูลไม่ครบ']);
        exit;
    }
    $decoded = json_decode($holidays, true);
    if(!is_array($decoded)) {
        http_response_code(400);
        echo json_encode(['error' => 'รูปแบบ holidays ไม่ถูกต้อง']);
        exit;
    }
    $month = intval($_POST['month'] ?? 0);
    $all = read_store($store);
    if(!isset($all[$year]) || !is_array($all[$year])) $all[$year] = [];
    // Remove existing entries for this month in the year
    if($month >=1 && $month <= 12) {
        foreach(array_keys($all[$year]) as $key) {
            // key expected YYYY-MM-DD
            if(substr($key,5,2) === str_pad($month,2,'0', STR_PAD_LEFT)) {
                unset($all[$year][$key]);
            }
        }
    }
    // Merge new entries
    foreach($decoded as $k=>$v) {
        $all[$year][$k] = $v;
    }
    if(write_store($store, $all) === false) {
        http_response_code(500);
        echo json_encode(['error' => 'ไม่สามารถบันทึกข้อมูลได้']);
        exit;
    }
    echo json_encode(['ok' => true]);
    exit;
}

http_response_code(400);
echo json_encode(['error' => 'ไม่รองรับ action นี้']);

