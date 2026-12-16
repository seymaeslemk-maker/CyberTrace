export const FEATURE_FIELDS = [
  {
    key: "failed_login_attempts",
    label: "Başarısız Giriş Denemeleri",
    type: "number",
    step: "1",
    min: 0,
    integerOnly: true,
    unit: "adet",
  },
  {
    key: "request_frequency_per_min",
    label: "İstek Sıklığı",
    type: "number",
    step: "any",
    min: 0,
    integerOnly: false,
    unit: "istek/dk",
  },
  {
    key: "data_transfer_kbps",
    label: "Veri Transfer Hızı",
    type: "number",
    step: "any",
    min: 0,
    integerOnly: false,
    unit: "kbps",
  },
  {
    key: "packet_size_bytes",
    label: "Ortalama Paket Boyutu",
    type: "number",
    step: "any",
    min: 0,
    integerOnly: false,
    unit: "bayt",
  },
  {
    key: "connection_duration_sec",
    label: "Bağlantı Süresi",
    type: "number",
    step: "any",
    min: 0,
    integerOnly: false,
    unit: "sn",
  },
  {
    key: "unique_dst_ports",
    label: "Benzersiz Hedef Port Sayısı",
    type: "number",
    step: "1",
    min: 0,
    integerOnly: true,
    unit: "port",
  },
  {
    key: "unusual_port_access",
    label: "Sıra Dışı Port Erişimi",
    type: "boolean",
  },
  {
    key: "off_hours_activity",
    label: "Mesai Dışı Aktivite",
    type: "boolean",
  },
];

export const INITIAL_LOG_STATE = {
  source_ip: "192.168.1.45",
  destination_ip: "10.0.15.20",
  explanation_method: "shap",
  features: {
    failed_login_attempts: 0,
    packet_size_bytes: 512,
    connection_duration_sec: 15,
    unusual_port_access: 0,
    data_transfer_kbps: 120,
    request_frequency_per_min: 18,
    unique_dst_ports: 2,
    off_hours_activity: 0,
  },
};

export const ATTACK_SAMPLE_PRESET = {
  source_ip: "185.220.101.42",
  destination_ip: "10.0.15.20",
  features: {
    failed_login_attempts: 18,
    packet_size_bytes: 340,
    connection_duration_sec: 3.5,
    unusual_port_access: 1,
    data_transfer_kbps: 210,
    request_frequency_per_min: 145,
    unique_dst_ports: 2,
    off_hours_activity: 1,
  },
};

export const NORMAL_SAMPLE_PRESET = {
  source_ip: "10.0.4.112",
  destination_ip: "10.0.15.20",
  features: {
    failed_login_attempts: 0,
    packet_size_bytes: 510,
    connection_duration_sec: 18,
    unusual_port_access: 0,
    data_transfer_kbps: 95,
    request_frequency_per_min: 14,
    unique_dst_ports: 2,
    off_hours_activity: 0,
  },
};
