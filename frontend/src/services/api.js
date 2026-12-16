const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

let inMemoryCsrfToken = "";

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || "";
}

export function clearCsrfToken() {
  inMemoryCsrfToken = "";
}

async function handleResponse(res, fallbackMessage) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || `${fallbackMessage} (${res.status})`);
    err.status = res.status;
    if (data.details && typeof data.details === "object") {
      err.details = data.details;
    }
    throw err;
  }
  return data;
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE_URL}/health`, {
    credentials: "include",
  });
  if (res.status === 503) return res.json();
  return handleResponse(res, "Sağlık kontrolü başarısız");
}

export async function fetchCurrentUser() {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    credentials: "include",
  });
  const data = await handleResponse(res, "Oturum doğrulanamadı");
  setCsrfToken(data.csrf_token);
  return data;
}

export async function loginAnalyst({ username, password }) {
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await handleResponse(res, "Giriş işlemi başarısız");
  setCsrfToken(data.csrf_token);
  return data;
}

export async function logoutAnalyst() {
  const res = await fetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": inMemoryCsrfToken,
    },
  });
  clearCsrfToken();
  return handleResponse(res, "Çıkış işlemi başarısız");
}

export async function predictThreat({
  source_ip,
  destination_ip,
  explanation_method = "shap",
  features,
}) {
  const res = await fetch(`${API_BASE_URL}/predict`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": inMemoryCsrfToken,
    },
    body: JSON.stringify({
      source_ip,
      destination_ip,
      explanation_method,
      features,
    }),
  });
  return handleResponse(res, "Tehdit analizi başarısız");
}

export async function fetchLogs({
  page = 1,
  perPage = 10,
  prediction = "",
  riskLevel = "",
} = {}) {
  const params = new URLSearchParams({
    page: String(page),
    per_page: String(perPage),
  });
  if (prediction) params.set("prediction", prediction);
  if (riskLevel) params.set("risk_level", riskLevel);

  const res = await fetch(`${API_BASE_URL}/logs?${params.toString()}`, {
    credentials: "include",
  });
  return handleResponse(res, "Geçmiş analizler alınamadı");
}

export async function fetchLogDetail(eventId) {
  const res = await fetch(`${API_BASE_URL}/logs/${eventId}`, {
    credentials: "include",
  });
  return handleResponse(res, "Kayıt detayı alınamadı");
}

export async function fetchMetrics() {
  return handleResponse(await fetch(`${API_BASE_URL}/model/metrics`, { credentials: "include" }), "Model bilgisi alınamadı.");
}

export async function fetchSamples() {
  return handleResponse(await fetch(`${API_BASE_URL}/network-logs`, { credentials: "include" }), "Örnekler alınamadı.");
}

export async function analyzeSample(id, method) {
  const response = await fetch(`${API_BASE_URL}/network-logs/${id}/analyze`, {
    method: "POST", credentials: "include",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": inMemoryCsrfToken },
    body: JSON.stringify({ explanation_method: method }),
  });
  return handleResponse(response, "Kayıt analiz edilemedi.");
}
