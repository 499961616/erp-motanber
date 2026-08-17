import { defineStore } from "pinia";
import { ref, computed } from "vue";

const TOKEN_KEY = "logistics_token";
const USER_KEY = "logistics_user";

function loadPersisted(key) {
  try {
    const raw = localStorage.getItem(key);
    return raw || null;
  } catch {
    return null;
  }
}

function savePersisted(key, value) {
  try {
    if (value === null || value === undefined) {
      localStorage.removeItem(key);
    } else {
      localStorage.setItem(key, value);
    }
  } catch {
    // localStorage unavailable (e.g., private browsing) — store lives in-memory only
  }
}

export const useAuthStore = defineStore("auth", () => {
  const token = ref(loadPersisted(TOKEN_KEY) || "");
  const userJson = ref(loadPersisted(USER_KEY));
  const user = computed(() => {
    if (!userJson.value) return null;
    try {
      return JSON.parse(userJson.value);
    } catch {
      return null;
    }
  });
  const roles = computed(() => user.value?.roles || []);
  const isLoggedIn = computed(() => !!token.value);

  function setAuth(newToken, newUser) {
    token.value = newToken;
    userJson.value = newUser ? JSON.stringify(newUser) : null;
    savePersisted(TOKEN_KEY, newToken);
    savePersisted(USER_KEY, userJson.value);
  }

  function clearAuth() {
    token.value = "";
    userJson.value = null;
    savePersisted(TOKEN_KEY, null);
    savePersisted(USER_KEY, null);
  }

  function hasAnyRole(roleCodes = []) {
    return roleCodes.some((code) => roles.value.includes(code));
  }

  return { token, user, roles, isLoggedIn, setAuth, clearAuth, hasAnyRole };
});
