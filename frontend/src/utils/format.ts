import dayjs from 'dayjs';
import type { DrawingStatus, MatchClass, Role } from '../types';

export const ROLE_LABELS: Record<Role, string> = {
  admin: '管理员',
  engineer: '工程师',
  reviewer: '审核员',
  viewer: '只读用户',
};

export const ROLE_COLORS: Record<Role, string> = {
  admin: 'red',
  engineer: 'blue',
  reviewer: 'purple',
  viewer: 'default',
};

export const DRAWING_STATUS_META: Record<DrawingStatus, { label: string; color: string }> = {
  pending: { label: '等待解析', color: 'default' },
  parsing: { label: '解析中', color: 'processing' },
  ready: { label: '已就绪', color: 'success' },
  failed: { label: '解析失败', color: 'error' },
};

export const MATCH_CLASS_META: Record<MatchClass, { label: string; color: string }> = {
  A: { label: 'A · 同件同尺寸', color: 'green' },
  B: { label: 'B · 等比相似件', color: 'blue' },
  C: { label: 'C · 非等比相似件', color: 'orange' },
  D: { label: 'D · 不同件', color: 'red' },
};

const AUDIT_ACTION_LABELS: Record<string, string> = {
  'auth.login': '登录',
  'auth.logout': '退出登录',
  'drawing.import': '导入图纸',
  'drawing.delete': '删除图纸',
  'search.run': '发起检索',
  'match.review': '提交复核',
  'match.feedback': '提交标注反馈',
  'settings.update': '更新设置',
  'user.create': '创建用户',
  'user.update': '更新用户',
  'user.deactivate': '停用用户',
};

export function formatAuditAction(action: string): string {
  return AUDIT_ACTION_LABELS[action] ?? action;
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—';
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format('YYYY-MM-DD HH:mm') : value;
}

/** 相似度得分归一化为百分比（后端约定 0~1，兼容 0~100 的旧数据）。 */
export function toPercent(score: number | null | undefined): number {
  if (score === null || score === undefined || Number.isNaN(score)) return 0;
  const percent = score <= 1 ? score * 100 : score;
  return Math.min(100, Math.max(0, Math.round(percent)));
}

export function formatScore(score: number | null | undefined): string {
  if (score === null || score === undefined || Number.isNaN(score)) return '—';
  return `${toPercent(score)}%`;
}
