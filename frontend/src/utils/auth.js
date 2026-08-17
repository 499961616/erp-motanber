/**
 * 认证工具函数 — Pinia store 的兼容包装层
 *
 * 用法：组件中推荐直接使用 useAuthStore()；非组件上下文中使用此模块。
 */
import { useAuthStore } from "../stores/auth";

function getStore() {
  return useAuthStore();
}

export function getToken() {
  return getStore().token;
}

export function setAuth(token, user) {
  getStore().setAuth(token, user);
}

export function clearAuth() {
  getStore().clearAuth();
}

export function getCurrentUser() {
  return getStore().user;
}

export function hasAnyRole(roleCodes = []) {
  return getStore().hasAnyRole(roleCodes);
}
