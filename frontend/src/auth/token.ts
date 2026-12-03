import type { TokenPair } from '../types';

const ACCESS_TOKEN_KEY = 'cad_dedup_access_token';
const REFRESH_TOKEN_KEY = 'cad_dedup_refresh_token';

function readItem(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeItem(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // 隐私模式下 localStorage 可能不可写，忽略即可（仅影响登录态持久化）
  }
}

function removeItem(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // 同上
  }
}

export function getAccessToken(): string | null {
  return readItem(ACCESS_TOKEN_KEY);
}

export function saveTokens(tokens: TokenPair): void {
  writeItem(ACCESS_TOKEN_KEY, tokens.access_token);
  writeItem(REFRESH_TOKEN_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  removeItem(ACCESS_TOKEN_KEY);
  removeItem(REFRESH_TOKEN_KEY);
}

export function hasSession(): boolean {
  return Boolean(getAccessToken());
}
