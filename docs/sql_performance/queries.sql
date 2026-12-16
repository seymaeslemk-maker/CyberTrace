-- Q1 Eğitim
SELECT failed_login_attempts, packet_size_bytes, connection_duration_sec,
       unusual_port_access, data_transfer_kbps, request_frequency_per_min,
       unique_dst_ports, off_hours_activity, is_threat
FROM network_logs
WHERE dataset_version = 'v2' AND split_type = 'train'
ORDER BY id ASC;

-- Q2 Test
SELECT failed_login_attempts, packet_size_bytes, connection_duration_sec,
       unusual_port_access, data_transfer_kbps, request_frequency_per_min,
       unique_dst_ports, off_hours_activity, is_threat
FROM network_logs
WHERE dataset_version = 'v2' AND split_type = 'test'
ORDER BY id ASC;

-- Q3 Sınıf dağılımı
SELECT is_threat, count(*) FROM network_logs
WHERE dataset_version = 'v2' GROUP BY is_threat;

-- Q4 Kritik analiz geçmişi
SELECT * FROM threat_events WHERE risk_level = 'critical'
ORDER BY created_at DESC, id DESC LIMIT 10;

-- Q5 İki isteğe bağlı ilişki
SELECT t.id, t.prediction_label, t.risk_level, t.source_log_id,
       t.model_run_id, m.model_name, m.dataset_version, n.split_type
FROM threat_events t
LEFT JOIN model_runs m ON m.id = t.model_run_id
LEFT JOIN network_logs n ON n.id = t.source_log_id
ORDER BY t.id DESC;

-- Q6 Eğitim kaydı
SELECT * FROM model_runs WHERE id = 1;
