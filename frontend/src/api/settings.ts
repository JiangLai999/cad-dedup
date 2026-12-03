import { apiClient } from './client';
import type { AppSettings } from '../types';

export async function getSettings(): Promise<AppSettings> {
  const { data } = await apiClient.get<AppSettings>('/settings');
  return data;
}

export async function updateSettings(payload: AppSettings): Promise<AppSettings> {
  const { data } = await apiClient.put<AppSettings>('/settings', payload);
  return data;
}
