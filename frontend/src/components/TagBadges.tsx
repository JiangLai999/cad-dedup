import { Tag } from 'antd';
import type { DrawingStatus, MatchClass, Role } from '../types';
import { DRAWING_STATUS_META, MATCH_CLASS_META, ROLE_COLORS, ROLE_LABELS } from '../utils/format';

export function DrawingStatusTag({ status }: { status: DrawingStatus }) {
  const meta = DRAWING_STATUS_META[status];
  return <Tag color={meta?.color ?? 'default'}>{meta?.label ?? status}</Tag>;
}

export function MatchClassTag({ value }: { value: MatchClass }) {
  const meta = MATCH_CLASS_META[value];
  return <Tag color={meta?.color ?? 'default'}>{meta?.label ?? value}</Tag>;
}

export function RoleTag({ role }: { role: Role }) {
  return <Tag color={ROLE_COLORS[role] ?? 'default'}>{ROLE_LABELS[role] ?? role}</Tag>;
}
