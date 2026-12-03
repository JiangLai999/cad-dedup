/**
 * 与后端 REST API（前缀 /api/v1）对应的 TypeScript 类型定义。
 * 契约见 docs/enterprise-design.md 与团队接口约定。
 */

export type Role = 'admin' | 'engineer' | 'reviewer' | 'viewer';

export interface AuthUser {
  id: number;
  username: string;
  full_name: string | null;
  role: Role;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

/** 统一分页响应：{ items, total, limit, offset } */
export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

/* ---------------------------------- 图纸 ---------------------------------- */

export type DrawingStatus = 'pending' | 'parsing' | 'ready' | 'failed';

export interface ViewFingerprint {
  id?: number;
  view_idx: number;
  scale: number | null;
  n_loops: number;
  n_circles: number;
  n_bend: number;
}

export interface Drawing {
  id: number;
  file_no: string | null;
  title: string | null;
  material: string | null;
  thickness: number | null;
  format: string | null;
  sha256?: string | null;
  status: DrawingStatus;
  parse_error?: string | null;
  n_views: number;
  stats?: Record<string, unknown> | null;
  uploader_id?: number | null;
  created_at: string;
  updated_at?: string | null;
  /** 仅 GET /drawings/{id} 返回 */
  views?: ViewFingerprint[];
}

export interface DrawingListParams {
  q?: string;
  status?: DrawingStatus;
  limit?: number;
  offset?: number;
}

export interface DrawingCreatePayload {
  file: File;
  file_no?: string;
  title?: string;
  material?: string;
  thickness?: number | null;
}

/* ------------------------------- 检索 / 比对 ------------------------------- */

export type MatchClass = 'A' | 'B' | 'C' | 'D';

export interface MatchResult {
  id: number;
  job_id?: number;
  query_drawing_id?: number;
  candidate_drawing_id: number;
  candidate_name: string | null;
  score: number;
  class: MatchClass;
  scale_k: number | null;
  matched_views: number;
  reason: string | null;
  created_at?: string | null;
}

export type ReviewDecision = 'reused' | 'rework' | 'rejected';

export interface MatchDetail extends MatchResult {
  status?: string | null;
  view_pairs?: Record<string, unknown>[] | null;
  report_url?: string | null;
}

export interface MatchListParams {
  limit?: number;
  offset?: number;
  drawing_id?: number;
}

export interface SearchPayload {
  drawing_id: number;
  top_n: number;
}

export interface SearchResponse {
  job_id: number;
  query_drawing_id?: number;
  status?: string;
  results: MatchResult[];
}

export interface ReviewPayload {
  decision: ReviewDecision;
  reason: string;
}

/** 后端统一消息响应：{ message: "..." } */
export interface MessageResponse {
  message: string;
}

/* -------------------------------- 系统管理 -------------------------------- */

export interface AppSettings {
  thresholds: Record<string, number>;
  weights: {
    view: Record<string, number>;
    drawing: Record<string, number>;
  };
}

export interface AuditLog {
  id: number;
  actor_id?: number | null;
  action: string;
  object_type?: string | null;
  object_id?: number | string | null;
  payload?: unknown;
  ip?: string | null;
  created_at: string | null;
}

export interface AuditListParams {
  limit?: number;
  offset?: number;
}

export interface AppUser {
  id: number;
  username: string;
  full_name: string | null;
  role: Role;
  email?: string | null;
  is_active?: boolean;
  created_at?: string | null;
}

export interface UserListResponse {
  items: AppUser[];
  total?: number;
}

export interface UserCreatePayload {
  username: string;
  password: string;
  full_name: string;
  role: Role;
}
