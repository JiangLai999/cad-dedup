import { apiClient } from './client';
import type { Drawing, DrawingCreatePayload, DrawingListParams, Paginated } from '../types';

export async function listDrawings(params: DrawingListParams = {}): Promise<Paginated<Drawing>> {
  const { data } = await apiClient.get<Paginated<Drawing>>('/drawings', { params });
  return data;
}

export async function getDrawing(id: number): Promise<Drawing> {
  const { data } = await apiClient.get<Drawing>(`/drawings/${id}`);
  return data;
}

export async function createDrawing(payload: DrawingCreatePayload): Promise<Drawing> {
  const form = new FormData();
  form.append('file', payload.file);
  if (payload.file_no) form.append('file_no', payload.file_no);
  if (payload.title) form.append('title', payload.title);
  if (payload.material) form.append('material', payload.material);
  if (payload.thickness !== undefined && payload.thickness !== null) {
    form.append('thickness', String(payload.thickness));
  }
  const { data } = await apiClient.post<Drawing>('/drawings', form);
  return data;
}

export async function deleteDrawing(id: number): Promise<void> {
  await apiClient.delete(`/drawings/${id}`);
}
