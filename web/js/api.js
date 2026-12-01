/**
 * API client and local session storage.
 *
 * The bearer token lives in localStorage (prototype only — a production build
 * would use httpOnly cookies and CSRF protection). All calls go through
 * `request`, which normalises error payloads and signs the user out on 401.
 */

const TOKEN_KEY = "sortai.token";
const USER_KEY = "sortai.user";
const LANG_KEY = "sortai.lang";
const VOICE_KEY = "sortai.voice";

function read(key) {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key, value) {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* storage disabled: session lives in memory for this page only */
  }
}

function readJson(key) {
  try {
    return JSON.parse(read(key) || "null");
  } catch {
    return null;
  }
}

export const store = {
  get token() {
    return read(TOKEN_KEY);
  },
  get user() {
    return readJson(USER_KEY);
  },
  get lang() {
    const saved = read(LANG_KEY);
    if (saved === "en" || saved === "hi") return saved;
    const browser = (navigator.language || "en").toLowerCase();
    return browser.startsWith("hi") ? "hi" : "en";
  },
  get voiceOn() {
    return read(VOICE_KEY) !== "off";
  },
  setLang(lang) {
    write(LANG_KEY, lang);
  },
  setVoice(on) {
    write(VOICE_KEY, on ? "on" : "off");
  },
  signIn(token, user) {
    write(TOKEN_KEY, token);
    write(USER_KEY, JSON.stringify(user));
  },
  updateUser(user) {
    write(USER_KEY, JSON.stringify(user));
  },
  signOut() {
    write(TOKEN_KEY, null);
    write(USER_KEY, null);
  },
};

export class ApiError extends Error {
  constructor(status, detail, payload) {
    super(typeof detail === "string" ? detail : detail?.message || `Request failed (${status})`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.payload = payload;
  }

  get code() {
    return this.detail && typeof this.detail === "object" ? this.detail.code : null;
  }

  get scanId() {
    return this.detail && typeof this.detail === "object" ? this.detail.scan_id : null;
  }
}

let onUnauthorized = null;
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

async function request(path, { method = "GET", body, form, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  if (auth && store.token) headers.Authorization = `Bearer ${store.token}`;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "network");
  }

  if (response.status === 401 && auth) {
    store.signOut();
    if (onUnauthorized) onUnauthorized();
  }

  let data = null;
  const type = response.headers.get("content-type") || "";
  if (type.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    const detail = data && typeof data === "object" ? data.detail ?? data : null;
    throw new ApiError(response.status, detail, data);
  }
  return data;
}

export const api = {
  login: (username, password) =>
    request("/api/auth/login", { method: "POST", body: { username, password }, auth: false }),
  register: (body) => request("/api/auth/register", { method: "POST", body, auth: false }),
  me: () => request("/api/auth/me"),
  setLanguage: (language) => request("/api/auth/me", { method: "PATCH", body: { language } }),
  health: () => request("/api/health", { auth: false }),
  categories: () => request("/api/meta/categories", { auth: false }),

  scans: (limit = 20) => request(`/api/scans?limit=${limit}`),
  scan: (id) => request(`/api/scans/${id}`),
  uploadScan: (file, mode) => {
    const form = new FormData();
    form.append("file", file);
    form.append("mode", mode);
    return request("/api/scans", { method: "POST", form });
  },
  confirmScan: (id, body) => request(`/api/scans/${id}/confirm`, { method: "POST", body }),
  reviewScan: (id) => request(`/api/scans/${id}/review`, { method: "POST" }),
  rejectScan: (id) => request(`/api/scans/${id}/reject`, { method: "POST" }),

  collectorSummary: () => request("/api/collector/summary"),
  collectorCrates: () => request("/api/collector/crates"),
  collectorReview: () => request("/api/collector/review"),
  collectorMarket: () => request("/api/collector/market"),
  publishLot: (body) => request("/api/collector/lots", { method: "POST", body }),
  cancelLot: (lotId) => request(`/api/collector/lots/${lotId}/cancel`, { method: "POST" }),
  acceptBid: (lotId, bidId) =>
    request(`/api/collector/lots/${lotId}/bids/${bidId}/accept`, { method: "POST" }),
  markCollected: (pickupId, body) =>
    request(`/api/collector/pickups/${pickupId}/collected`, { method: "POST", body }),

  recyclerSummary: () => request("/api/recycler/summary"),
  recyclerMarket: () => request("/api/recycler/market"),
  placeBid: (lotId, body) =>
    request(`/api/recycler/lots/${lotId}/bids`, { method: "POST", body }),
  withdrawBid: (lotId) =>
    request(`/api/recycler/lots/${lotId}/bids/mine`, { method: "DELETE" }),
  verifyPickup: (pickupId, body) =>
    request(`/api/recycler/pickups/${pickupId}/verify`, { method: "POST", body }),
  payPickup: (pickupId) =>
    request(`/api/recycler/pickups/${pickupId}/pay`, { method: "POST" }),

  adminSummary: () => request("/api/admin/summary"),
  adminUsers: () => request("/api/admin/users"),
  adminReview: () => request("/api/admin/review-queue"),
};

export function scanImageUrl(id) {
  return `/api/scans/${id}/image`;
}
