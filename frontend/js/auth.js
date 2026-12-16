import { api, clearToken, getToken, setToken } from "./api.js";

export const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateCredentials(email, password, { checkLength = true } = {}) {
  const errors = {};
  if (!email) {
    errors.email = "Enter your email address.";
  } else if (email.length > 254 || !EMAIL_PATTERN.test(email)) {
    errors.email = "Enter a valid email address, like name@example.com.";
  }
  if (!password) {
    errors.password = "Enter your password.";
  } else if (checkLength && (password.length < 8 || password.length > 128)) {
    errors.password = "Use 8 to 128 characters.";
  }
  return errors;
}

export async function signIn(email, password) {
  const result = await api.login(email, password);
  if (!result || typeof result.access_token !== "string") {
    throw new Error("The server did not return a session token.");
  }
  setToken(result.access_token);
  return email;
}

export function signOut() {
  clearToken();
}

export function hasSession() {
  return Boolean(getToken());
}

export function emailFromToken() {
  const token = getToken();
  const payloadPart = token ? token.split(".")[1] : null;
  if (!payloadPart) {
    return null;
  }
  try {
    const base64 = payloadPart.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
    const claims = JSON.parse(atob(padded));
    const candidate = [claims.email, claims.sub].find(
      (value) => typeof value === "string" && EMAIL_PATTERN.test(value),
    );
    return candidate || null;
  } catch {
    return null;
  }
}
