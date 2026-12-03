import { apiClient } from './client';
import type { AppUser, UserCreatePayload, UserListResponse } from '../types';

export async function listUsers(): Promise<UserListResponse> {
  const { data } = await apiClient.get<UserListResponse>('/users');
  return data;
}

export async function createUser(payload: UserCreatePayload): Promise<AppUser> {
  const { data } = await apiClient.post<AppUser>('/users', payload);
  return data;
}
