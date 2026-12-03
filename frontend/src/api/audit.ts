import { apiClient } from './client';
import type { AuditListParams, AuditLog, Paginated } from '../types';

export async function listAuditLogs(params: AuditListParams = {}): Promise<Paginated<AuditLog>> {
  const { data } = await apiClient.get<Paginated<AuditLog>>('/audit', { params });
  return data;
}
