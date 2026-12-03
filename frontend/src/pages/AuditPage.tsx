import { useMemo, useState } from 'react';
import { Button, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ReloadOutlined } from '@ant-design/icons';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { listAuditLogs } from '../api/audit';
import { listUsers } from '../api/users';
import QueryError from '../components/QueryError';
import { formatAuditAction, formatDateTime } from '../utils/format';
import type { AuditLog } from '../types';

const { Text, Title } = Typography;

type ActorMap = Map<number, string>;

function formatActor(record: AuditLog, actorMap: ActorMap): string {
  if (record.actor_id === null || record.actor_id === undefined) return '系统';
  return actorMap.get(record.actor_id) ?? `用户 #${record.actor_id}`;
}

function formatObject(record: AuditLog): string {
  const type = record.object_type ?? '';
  const hasId = record.object_id !== null && record.object_id !== undefined;
  const parts = [type, hasId ? `#${record.object_id}` : ''].filter(Boolean);
  return parts.length > 0 ? parts.join(' ') : '—';
}

export default function AuditPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const offset = (page - 1) * pageSize;

  const auditQuery = useQuery({
    queryKey: ['audit', { limit: pageSize, offset }],
    queryFn: () => listAuditLogs({ limit: pageSize, offset }),
    placeholderData: keepPreviousData,
  });

  // 审计日志仅记录 actor_id，用用户列表补全操作者姓名
  const usersQuery = useQuery({ queryKey: ['users'], queryFn: listUsers });

  const actorMap = useMemo<ActorMap>(
    () =>
      new Map(
        (usersQuery.data?.items ?? []).map((user) => [user.id, user.full_name || user.username] as const),
      ),
    [usersQuery.data],
  );

  const columns: ColumnsType<AuditLog> = [
    {
      title: '时间',
      dataIndex: 'created_at',
      width: 170,
      render: (value: string | null) => formatDateTime(value),
    },
    { title: '操作者', key: 'actor', width: 160, render: (_, record) => formatActor(record, actorMap) },
    {
      title: '动作',
      dataIndex: 'action',
      width: 170,
      render: (value: string) => <Tag color="blue">{formatAuditAction(value)}</Tag>,
    },
    { title: '对象', key: 'object', width: 220, render: (_, record) => formatObject(record) },
    {
      title: 'IP',
      dataIndex: 'ip',
      width: 160,
      render: (value: string | null | undefined) => value || '—',
    },
  ];

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            审计日志
          </Title>
          <Text type="secondary">登录、导入、删除、检索、复核与配置变更等敏感操作记录</Text>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => void auditQuery.refetch()}>
          刷新
        </Button>
      </div>

      {auditQuery.error ? (
        <QueryError error={auditQuery.error} onRetry={() => void auditQuery.refetch()} />
      ) : (
        <Table<AuditLog>
          rowKey="id"
          size="middle"
          columns={columns}
          dataSource={auditQuery.data?.items ?? []}
          loading={auditQuery.isPending || auditQuery.isFetching}
          scroll={{ x: 900 }}
          expandable={{
            rowExpandable: (record) => record.payload !== undefined && record.payload !== null,
            expandedRowRender: (record) => <pre className="mono-block">{JSON.stringify(record.payload, null, 2)}</pre>,
          }}
          pagination={{
            current: page,
            pageSize,
            total: auditQuery.data?.total ?? 0,
            showSizeChanger: true,
            showQuickJumper: true,
            pageSizeOptions: [10, 20, 50],
            showTotal: (total) => `共 ${total} 条审计记录`,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPageSize !== pageSize ? 1 : nextPage);
              setPageSize(nextPageSize);
            },
          }}
        />
      )}
    </>
  );
}
