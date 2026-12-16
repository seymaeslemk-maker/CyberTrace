-- SQLAlchemy parametreleri: dataset_version = 'v2', split_type = 'train' veya 'test'
SELECT
    failed_login_attempts,
    packet_size_bytes,
    connection_duration_sec,
    unusual_port_access,
    data_transfer_kbps,
    request_frequency_per_min,
    unique_dst_ports,
    off_hours_activity,
    is_threat
FROM network_logs
WHERE dataset_version = :dataset_version AND split_type = :split_type
ORDER BY id ASC;

SELECT split_type, attack_type, is_threat, count(*) AS n
FROM network_logs WHERE dataset_version = 'v2'
GROUP BY split_type, attack_type, is_threat ORDER BY split_type, attack_type;

SELECT * FROM model_runs WHERE id=:id;
