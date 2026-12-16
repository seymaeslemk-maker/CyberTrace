import { FEATURE_FIELDS } from "../constants/features";

function isValidIPv4(ip) {
  const parts = ip.split(".");
  if (parts.length !== 4) return false;
  return parts.every((part) => {
    if (!/^(0|[1-9]\d{0,2})$/.test(part)) return false;
    const num = Number(part);
    return num >= 0 && num <= 255;
  });
}

function isValidIPv6(ip) {
  if (!ip.includes(":")) return false;
  const doubleColonParts = ip.split("::");
  if (doubleColonParts.length > 2) return false;

  const isHexGroup = (g) => /^[0-9a-fA-F]{1,4}$/.test(g);

  if (doubleColonParts.length === 1) {
    const groups = ip.split(":");
    return groups.length === 8 && groups.every(isHexGroup);
  }

  const left = doubleColonParts[0] ? doubleColonParts[0].split(":") : [];
  const right = doubleColonParts[1] ? doubleColonParts[1].split(":") : [];
  if (left.length + right.length >= 8) return false;
  return left.every(isHexGroup) && right.every(isHexGroup);
}

export function isValidIpAddress(value) {
  if (typeof value !== "string") return false;
  const trimmed = value.trim();
  if (!trimmed) return false;
  return isValidIPv4(trimmed) || isValidIPv6(trimmed);
}

export function validateLogForm(formData) {
  const errors = {};

  if (!isValidIpAddress(formData.source_ip)) {
    errors.source_ip = "Geçerli bir IPv4 veya IPv6 adresi giriniz (ör. 192.168.1.45).";
  }

  if (!isValidIpAddress(formData.destination_ip)) {
    errors.destination_ip = "Geçerli bir IPv4 veya IPv6 adresi giriniz (ör. 10.0.15.20).";
  }

  if (!["shap", "lime"].includes(formData.explanation_method)) {
    errors.explanation_method = "XAI yöntemi yalnızca SHAP veya LIME olabilir.";
  }

  const cleanedFeatures = {};

  for (const field of FEATURE_FIELDS) {
    const raw = formData.features?.[field.key];

    if (field.type === "boolean") {
      if (raw !== 0 && raw !== 1 && raw !== "0" && raw !== "1") {
        errors[`features.${field.key}`] = `${field.label} yalnızca 0 veya 1 olabilir.`;
      } else {
        cleanedFeatures[field.key] = Number(raw);
      }
      continue;
    }

    if (raw === "" || raw === null || raw === undefined || typeof raw === "boolean") {
      errors[`features.${field.key}`] = `${field.label} alanı zorunludur.`;
      continue;
    }

    const strVal = String(raw).trim();
    if (!strVal) {
      errors[`features.${field.key}`] = `${field.label} alanı zorunludur.`;
      continue;
    }

    const num = Number(strVal);
    if (!Number.isFinite(num)) {
      errors[`features.${field.key}`] = `${field.label} geçerli bir sayı olmalıdır.`;
      continue;
    }

    if (num < 0) {
      errors[`features.${field.key}`] = `${field.label} negatif olamaz.`;
      continue;
    }

    if (field.integerOnly && !Number.isInteger(num)) {
      errors[`features.${field.key}`] = `${field.label} yalnızca tam sayı kabul eder (ondalıklı değer girilemez).`;
      continue;
    }

    cleanedFeatures[field.key] = num;
  }

  return {
    isValid: Object.keys(errors).length === 0,
    errors,
    cleanedPayload: {
      source_ip: String(formData.source_ip || "").trim(),
      destination_ip: String(formData.destination_ip || "").trim(),
      explanation_method: formData.explanation_method,
      features: cleanedFeatures,
    },
  };
}
