<?php
// get_appointments.php: คืนข้อมูลนัดหมายแบบรวมจำนวนต่อวันและแยกตามคลินิก
header('Content-Type: application/json');
error_reporting(0);
$month = isset($_GET['month']) ? intval($_GET['month']) : date('n');
$year = isset($_GET['year']) ? intval($_GET['year']) : date('Y');
$conn = new mysqli('192.168.1.253', 'pth', 'Pth@4532', 'hos');
$conn->set_charset('utf8');
$data = [];
$sql = "
    SELECT a.nextdate, c.name as clinic_name, COUNT(*) as count
    FROM oapp a
    LEFT JOIN clinic c ON c.clinic = a.clinic
    WHERE MONTH(a.nextdate) = $month AND YEAR(a.nextdate) = $year
    GROUP BY a.nextdate, a.clinic
    ORDER BY a.nextdate
";
$result = $conn->query($sql);
if ($result) {
    while($row = $result->fetch_assoc()) {
        $date = $row['nextdate'];
        if (!isset($data[$date])) $data[$date] = ['total'=>0, 'clinics'=>[]];
        $data[$date]['total'] += intval($row['count']);
        $data[$date]['clinics'][] = [
            'clinic_name' => $row['clinic_name'] ?: 'ไม่ระบุคลินิก',
            'count' => intval($row['count'])
        ];
    }
}
echo json_encode($data);
$conn->close();
exit;
