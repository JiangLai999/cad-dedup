import { apiClient } from './client';
import type { SearchPayload, SearchResponse } from '../types';

/** 发起相似图纸检索（持久化为 job + results）。 */
export async function searchSimilarDrawings(payload: SearchPayload): Promise<SearchResponse> {
  const { data } = await apiClient.post<SearchResponse>('/search', payload);
  return data;
}
