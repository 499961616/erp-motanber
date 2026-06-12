const TOKEN_KEY = "logistics_token";
const USER_KEY = "logistics_user";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setAuth(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user ?? null));
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getCurrentUser() {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) {
    return null;
  }

  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function hasAnyRole(roleCodes = []) {
  const user = getCurrentUser();
  const roles = user?.roles || [];
  return roleCodes.some((roleCode) => roles.includes(roleCode));
}
