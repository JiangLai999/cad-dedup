import axios from 'axios';
import { clearTokens, getAccessToken } from '../auth/token';

/** API 统一前缀，生产由 Nginx 反代 /api -> http://api:8000 */
const API_BASE_URL = '/api/v1';

/** 全局 axios 实例：统一 API 前缀、Bearer 认证与 401 处理。 */
export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000,
  headers: { Accept: 'application/json' },
});

function isAuthEndpoint(url: string | undefined): boolean {
  if (!url) return false;
  return url.includes('/auth/login') || url.includes('/auth/refresh');
}

function redirectToLogin(): void {
  if (window.location.pathname === '/login') return;
  const current = `${window.location.pathname}${window.location.search}`;
  const query = current && current !== '/' ? `?redirect=${encodeURIComponent(current)}` : '';
  window.location.replace(`/login${query}`);
}

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.set('Authorization', `Bearer ${token}`);
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401 && !isAuthEndpoint(error.config?.url)) {
      // 登录态失效：清理本地 token 并回到登录页
      clearTokens();
      redirectToLogin();
    }
    return Promise.reject(error);
  },
);
