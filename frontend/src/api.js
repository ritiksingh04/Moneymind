const BASE = import.meta.env.VITE_API_URL || "";

export function getToken() {
  try {
    return localStorage.getItem("mm_token");
  } catch {
    return null;
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem("mm_token", token);
    else localStorage.removeItem("mm_token");
  } catch {
    /* storage unavailable */
  }
}

const SERVER_DOWN =
  "Can't reach the MoneyMind server. Start the backend (uvicorn main:app --reload in the backend folder) and try again.";

async function safeFetch(url, options) {
  try {
    return await fetch(url, options);
  } catch {
    throw new Error(SERVER_DOWN);
  }
}

// The dev proxy answers with a non-JSON error page when the backend is down.
async function readJson(res) {
  const text = await res.text();
  if (!text) {
    if (res.status >= 500) throw new Error(SERVER_DOWN);
    return {};
  }
  try {
    return JSON.parse(text);
  } catch {
    if (res.status >= 500) throw new Error(SERVER_DOWN);
    throw new Error(`Unexpected response from the server (${res.status})`);
  }
}

async function request(path, { method = "GET", body, form, raw } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await safeFetch(`${BASE}${path}`, { method, headers, body: payload });
  if (res.status === 401 && token) {
    setToken(null);
    window.location.href = "/login";
    return;
  }
  if (res.status === 204) return null;
  const data = raw ? res : await readJson(res);
  if (!res.ok) {
    const detail = data?.detail;
    const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  register: (data) => request("/api/auth/register", { method: "POST", body: data }),
  login: (email, password) => {
    const form = new URLSearchParams({ username: email, password });
    return safeFetch(`${BASE}/api/auth/login`, { method: "POST", body: form }).then(async (r) => {
      const data = await readJson(r);
      if (!r.ok) throw new Error(data.detail || "Login failed");
      return data;
    });
  },
  me: () => request("/api/auth/me"),
  updateMe: (data) => request("/api/auth/me", { method: "PATCH", body: data }),

  categories: () => request("/api/transactions/categories"),
  transactions: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return request(`/api/transactions${qs ? `?${qs}` : ""}`);
  },
  addTransaction: (data) => request("/api/transactions", { method: "POST", body: data }),
  updateTransaction: (id, data) => request(`/api/transactions/${id}`, { method: "PATCH", body: data }),
  deleteTransaction: (id) => request(`/api/transactions/${id}`, { method: "DELETE" }),
  previewCategory: (description, amount) =>
    request("/api/transactions/categorize", { method: "POST", body: { description, amount } }),
  importCsv: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/transactions/import", { method: "POST", form });
  },

  holdings: () => request("/api/investments"),
  addHolding: (data) => request("/api/investments", { method: "POST", body: data }),
  updateHolding: (id, data) => request(`/api/investments/${id}`, { method: "PATCH", body: data }),
  deleteHolding: (id) => request(`/api/investments/${id}`, { method: "DELETE" }),
  recommendations: () => request("/api/investments/recommendations"),

  insights: (ai = false) => request(`/api/insights${ai ? "?ai=true" : ""}`),
  health: () => request("/api/health"),

  uploadForm16: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/tax/form16", { method: "POST", form });
  },
  computeTax: (data) => request("/api/tax/compute", { method: "POST", body: data }),
  itrDraft: (data, regime) => request(`/api/tax/itr-draft${regime ? `?regime=${regime}` : ""}`, { method: "POST", body: data }),
};

export const inr = (n, digits = 0) =>
  n === null || n === undefined || Number.isNaN(n)
    ? "-"
    : (Number(n) < 0 ? "−₹" : "₹") +
      Math.abs(Number(n)).toLocaleString("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: 0 });

export const pct = (n, digits = 1) => (n === null || n === undefined ? "-" : `${(n * 100).toFixed(digits)}%`);
