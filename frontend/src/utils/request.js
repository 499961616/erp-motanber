import axios from "axios";
import { ElMessage } from "element-plus";

import { clearAuth, getToken } from "./auth";

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1",
  timeout: 15000
});

request.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const status = error?.response?.status;
    const isLoginRequest = error?.config?.url === "/auth/login";
    const shouldSkipGlobalError = error?.config?.skipGlobalError;
    const message = error?.response?.data?.detail || error.message || "请求失败";

    if (status === 401 && !isLoginRequest) {
      clearAuth();
      if (location.pathname !== "/login") {
        const redirect = encodeURIComponent(location.pathname + location.search);
        window.location.href = `/login?redirect=${redirect}`;
      }
    }

    if (!shouldSkipGlobalError) {
      ElMessage.error(message);
    }
    return Promise.reject(error);
  }
);

export default request;
