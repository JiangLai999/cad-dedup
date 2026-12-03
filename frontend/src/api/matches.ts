import { apiClient } from './client';
import type {
  MatchDetail,
  MatchListParams,
  MessageResponse,
  Paginated,
  MatchResult,
  ReviewPayload,
} from '../types';

export async function listMatches(params: MatchListParams = {}): Promise<Paginated<MatchResult>> {
  const { data } = await apiClient.get<Paginated<MatchResult>>('/matches', { params });
  return data;
}

export async function getMatch(id: number): Promise<MatchDetail> {
  const { data } = await apiClient.get<MatchDetail>(`/matches/${id}`);
  return data;
}

/** 差异报告为 HTML 文本；iframe 无法携带 Authorization 头，因此由前端取回后用 srcDoc 渲染。 */
export async function getMatchReport(id: number): Promise<string> {
  const { data } = await apiClient.get<string>(`/matches/${id}/report`, {
    responseType: 'text',
    headers: { Accept: 'text/html' },
  });
  return data;
}

export async function reviewMatch(id: number, payload: ReviewPayload): Promise<MessageResponse> {
  const { data } = await apiClient.post<MessageResponse>(`/matches/${id}/review`, payload);
  return data;
}
