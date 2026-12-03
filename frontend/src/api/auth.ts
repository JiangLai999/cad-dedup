import { apiClient } from './client';
import type { AuthUser, TokenPair } from '../types';

/** 登录：后端要求 application/x-www-form-urlencoded 表单格式。 */
export async function login(username: string, password: string): Promise<TokenPair> {
  const body = new URLSearchParams();
  body.append('username', username);
  body.append('password', password);
  const { data } = await apiClient.post<TokenPair>('/auth/login', body);
  return data;
}

/** 获取当前登录用户信息。 */
export async function getMe(): Promise<AuthUser> {
  const { data } = await apiClient.get<AuthUser>('/auth/me');
  return data;
}
