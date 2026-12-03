import { useMemo, useState } from 'react';
import { App as AntdApp, Button, Input, Popconfirm, Select, Space, Table, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ReloadOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { deleteDrawing, listDrawings } from '../api/drawings';
import { useAuth } from '../auth/AuthContext';
import QueryError from '../components/QueryError';
import UploadDrawingModal from '../components/UploadDrawingModal';
import { DrawingStatusTag } from '../components/TagBadges';
import { DRAWING_STATUS_META, formatDateTime } from '../utils/format';
import { getErrorMessage } from '../utils/error';
import type { Drawing, DrawingListParams, DrawingStatus } from '../types';

const { Text, Title } = Typography;

const STATUS_OPTIONS = (Object.keys(DRAWING_STATUS_META) as DrawingStatus[]).map((value) => ({
  value,
  label: DRAWING_STATUS_META[value].label,
}));

export default function DrawingsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { message } = AntdApp.useApp();
  const { user } = useAuth();
  const canUpload = user?.role === 'admin' || user?.role === 'engineer';
  // 后端允许 admin / engineer 软删除图纸
  const canDelete = canUpload;

  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<DrawingStatus | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [uploadOpen, setUploadOpen] = useState(false);

  const offset = (page - 1) * pageSize;
  const params = useMemo<DrawingListParams>(
    () => ({ q: keyword || undefined, status, limit: pageSize, offset }),
    [keyword, status, pageSize, offset],
  );

  const drawingsQuery = useQuery({
    queryKey: ['drawings', 'list', params],
    queryFn: () => listDrawings(params),
    placeholderData: keepPreviousData,
  });

  const removeMutation = useMutation({
    mutationFn: deleteDrawing,
    onSuccess: () => {
      message.success('图纸已删除');
      void queryClient.invalidateQueries({ queryKey: ['drawings'] });
    },
    onError: (error) => {
      message.error(getErrorMessage(error, '删除图纸失败'));
    },
  });

  const columns: ColumnsType<Drawing> = [
    {
      title: '图号',
      dataIndex: 'file_no',
      width: 170,
      render: (value: string | null, record) => value || <Text type="secondary">#{record.id}</Text>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      ellipsis: true,
      render: (value: string | null) => value || '—',
    },
    {
      title: '材料',
      dataIndex: 'material',
      width: 130,
      render: (value: string | null) => value || '—',
    },
    {
      title: '厚度(mm)',
      dataIndex: 'thickness',
      width: 110,
      render: (value: number | null) => (value === null || value === undefined ? '—' : value),
    },
    {
      title: '格式',
      dataIndex: 'format',
      width: 90,
      render: (value: string | null) => (value ? value.toUpperCase() : '—'),
    },
    { title: '视图数', dataIndex: 'n_views', width: 90 },
    {
      title: '状态',
      dataIndex: 'status',
      width: 110,
      render: (value: DrawingStatus) => <DrawingStatusTag status={value} />,
    },
    {
      title: '上传时间',
      dataIndex: 'created_at',
      width: 170,
      render: (value: string) => formatDateTime(value),
    },
    {
      title: '操作',
      key: 'action',
      width: 150,
      fixed: 'right',
      render: (_, record) => (
        <Space size={0}>
          <Button type="link" size="small" onClick={() => navigate(`/drawings/${record.id}`)}>
            详情
          </Button>
          {canDelete && (
            <Popconfirm
              title="确认删除该图纸？"
              description="删除后该图纸将不再参与查重检索。"
              okText="删除"
              cancelText="取消"
              okButtonProps={{ danger: true }}
              onConfirm={() => removeMutation.mutate(record.id)}
            >
              <Button type="link" size="small" danger>
                删除
              </Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            图纸库
          </Title>
          <Text type="secondary">管理已导入的 DXF 图纸，查看解析状态与视图指纹</Text>
        </div>
        {canUpload && (
          <Button type="primary" icon={<UploadOutlined />} onClick={() => setUploadOpen(true)}>
            上传图纸
          </Button>
        )}
      </div>

      <div className="page-toolbar">
        <div className="page-toolbar-left">
          <Input.Search
            placeholder="搜索图号 / 标题 / 材料"
            allowClear
            enterButton
            style={{ width: 300 }}
            onSearch={(value) => {
              setKeyword(value.trim());
              setPage(1);
            }}
          />
          <Select<DrawingStatus>
            allowClear
            placeholder="按状态筛选"
            style={{ width: 160 }}
            value={status}
            options={STATUS_OPTIONS}
            onChange={(value) => {
              setStatus(value);
              setPage(1);
            }}
          />
          <Button icon={<ReloadOutlined />} onClick={() => void drawingsQuery.refetch()}>
            刷新
          </Button>
        </div>
        <Text type="secondary">共 {drawingsQuery.data?.total ?? 0} 张图纸</Text>
      </div>

      {drawingsQuery.error ? (
        <QueryError error={drawingsQuery.error} onRetry={() => void drawingsQuery.refetch()} />
      ) : (
        <Table<Drawing>
          rowKey="id"
          size="middle"
          columns={columns}
          dataSource={drawingsQuery.data?.items ?? []}
          loading={drawingsQuery.isPending || drawingsQuery.isFetching}
          scroll={{ x: 1200 }}
          pagination={{
            current: page,
            pageSize,
            total: drawingsQuery.data?.total ?? 0,
            showSizeChanger: true,
            showQuickJumper: true,
            pageSizeOptions: [10, 20, 50],
            showTotal: (total) => `共 ${total} 张图纸`,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPageSize !== pageSize ? 1 : nextPage);
              setPageSize(nextPageSize);
            },
          }}
        />
      )}

      <UploadDrawingModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={() => {
          setUploadOpen(false);
          void queryClient.invalidateQueries({ queryKey: ['drawings'] });
        }}
      />
    </>
  );
}
