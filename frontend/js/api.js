const TOKEN_KEY = "iat.token";

export const NETWORK_MESSAGE = "Can't reach the server. Check your connection and try again.";
export const NOT_FOUND_MESSAGE = "This application was not found.";
export const SESSION_ENDED_MESSAGE = "Your session has ended. Please sign in again.";

const FALLBACK_MESSAGES = {
  400: "The request could not be processed.",
  401: SESSION_ENDED_MESSAGE,
  403: "You do not have access to this.",
  404: NOT_FOUND_MESSAGE,
  409: "This change is not allowed.",
  422: "Some fields need attention.",
};

let sessionExpiredHandler = () => {};

export class ApiError extends Error {
  constructor(status, message, fieldErrors = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.sessionEnded = false;
  }

  get isRetryable() {
    return this.status === 0 || this.status >= 500;
  }
}

export function onSessionExpired(handler) {
  sessionExpiredHandler = handler;
}

export function getToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token) {
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    throw new ApiError(0, "This browser blocked session storage, so you cannot stay signed in.");
  }
}

export function clearToken() {
  try {
    sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    return;
  }
}

function cleanMessage(message) {
  return String(message || "").replace(/^Value error,\s*/i, "").trim();
}

function collectFieldErrors(detail) {
  const fieldErrors = {};
  if (!Array.isArray(detail)) {
    return fieldErrors;
  }
  for (const item of detail) {
    const location = Array.isArray(item?.loc) ? item.loc : [];
    const field = location.length ? String(location[location.length - 1]) : "form";
    if (!fieldErrors[field]) {
      fieldErrors[field] = cleanMessage(item?.msg) || "This value is not valid.";
    }
  }
  return fieldErrors;
}

function messageFor(status, payload, path) {
  if (status === 404 && path.startsWith("/api/applications")) {
    const detail = typeof payload?.detail === "string" ? payload.detail.trim() : "";
    return detail && detail !== "Application not found." ? detail : NOT_FOUND_MESSAGE;
  }
  if (status >= 500) {
    return `The server could not finish the request (error ${status}). Try again in a moment.`;
  }
  if (typeof payload?.detail === "string" && payload.detail.trim()) {
    return payload.detail.trim();
  }
  return FALLBACK_MESSAGES[status] || `The request failed (error ${status}).`;
}

async function readJson(response) {
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

export async function request(method, path, body) {
  const headers = { Accept: "application/json" };
  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const init = { method, headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, NETWORK_MESSAGE);
  }

  if (response.status === 204) {
    return null;
  }

  const payload = await readJson(response);
  if (response.ok) {
    return payload;
  }

  const error = new ApiError(
    response.status,
    messageFor(response.status, payload, path),
    response.status === 422 ? collectFieldErrors(payload?.detail) : {},
  );

  if (response.status === 401 && !path.startsWith("/api/auth/")) {
    error.sessionEnded = true;
    error.message = SESSION_ENDED_MESSAGE;
    sessionExpiredHandler();
  }
  throw error;
}

export const api = {
  register: (email, password) => request("POST", "/api/auth/register", { email, password }),
  login: (email, password) => request("POST", "/api/auth/login", { email, password }),
  getProfile: () => request("GET", "/api/me"),
  updateProfile: (fields) => request("PATCH", "/api/me", fields),
  changePassword: (currentPassword, newPassword) =>
    request("POST", "/api/me/password", { current_password: currentPassword, new_password: newPassword }),
  listApplications: ({ status, query, sort } = {}) => {
    const params = new URLSearchParams();
    if (status) {
      params.set("status", status);
    }
    if (query) {
      params.set("q", query);
    }
    if (sort && sort !== "deadline") {
      params.set("sort", sort);
    }
    const suffix = params.toString();
    return request("GET", suffix ? `/api/applications?${suffix}` : "/api/applications");
  },
  getApplication: (id) => request("GET", `/api/applications/${encodeURIComponent(id)}`),
  createApplication: (fields) => request("POST", "/api/applications", fields),
  updateApplication: (id, fields) => request("PATCH", `/api/applications/${encodeURIComponent(id)}`, fields),
  deleteApplication: (id) => request("DELETE", `/api/applications/${encodeURIComponent(id)}`),
  changeStatus: (id, status) => request("PATCH", `/api/applications/${encodeURIComponent(id)}/status`, { status }),
  getHistory: (id) => request("GET", `/api/applications/${encodeURIComponent(id)}/history`),
  suggestNextMove: (id) => request("POST", `/api/applications/${encodeURIComponent(id)}/next-move`),
  listChecklist: (id) => request("GET", `/api/applications/${encodeURIComponent(id)}/checklist`),
  addChecklistItem: (id, label) => request("POST", `/api/applications/${encodeURIComponent(id)}/checklist`, { label }),
  updateChecklistItem: (id, itemId, fields) =>
    request("PATCH", `/api/applications/${encodeURIComponent(id)}/checklist/${encodeURIComponent(itemId)}`, fields),
  listInterviews: (id) => request("GET", `/api/applications/${encodeURIComponent(id)}/interviews`),
  addInterview: (id, fields) => request("POST", `/api/applications/${encodeURIComponent(id)}/interviews`, fields),
  updateInterview: (id, interviewId, fields) =>
    request("PATCH", `/api/applications/${encodeURIComponent(id)}/interviews/${encodeURIComponent(interviewId)}`, fields),
  deleteInterview: (id, interviewId) =>
    request("DELETE", `/api/applications/${encodeURIComponent(id)}/interviews/${encodeURIComponent(interviewId)}`),
  upcomingInterviews: () => request("GET", "/api/interviews/upcoming?limit=3"),
  analytics: () => request("GET", "/api/analytics"),
  deleteChecklistItem: (id, itemId) =>
    request("DELETE", `/api/applications/${encodeURIComponent(id)}/checklist/${encodeURIComponent(itemId)}`),
};
