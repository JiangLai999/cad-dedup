import { Alert, Button, Card, Descriptions, Result, Skeleton, Space, Table, Typography } from 'antd';
import type { DescriptionsProps } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ArrowLeftOutlined, SearchOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getDrawing } from '../api/drawings';
import QueryError from '../components/QueryError';
import { DrawingStatusTag } from '../components/TagBadges';
import { formatDateTime } from '../utils/format';
import type { ViewFingerprint } from '../types';

const { Text, Title } = Typography;

const VIEW_COLUMNS: ColumnsType<ViewFingerprint> = [
  { title: '视图序号', dataIndex: 'view_idx', width: 120 },
  {
    title: '比例',
    dataIndex: 'scale',
    width: 130,
    render: (value: number | null) => (value === null || value === undefined ? '—' : String(value)),
  },
  { title: '轮廓环数 (n_loops)', dataIndex: 'n_loops', width: 170 },
  { title: '圆数 (n_circles)', dataIndex: 'n_circles', width: 150 },
  { title: '折弯数 (n_bend)', dataIndex: 'n_bend', width: 150 },
];

export default function DrawingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const drawingId = Number(id);
  const validId = Number.isInteger(drawingId) && drawingId > 0;

  const drawingQuery = useQuery({
    queryKey: ['drawing', drawingId],
    queryFn: () => getDrawing(drawingId),
    enabled: validId,
  });

  if (!validId) {
    return (
      <Result
        status="404"
        title="图纸编号无效"
        extra={
          <Button type="primary" onClick={() => navigate('/drawings')}>
            返回图纸库
          </Button>
        }
      />
    );
  }

  const drawing = drawingQuery.data;
  const statsEntries = drawing?.stats ? Object.entries(drawing.stats) : [];

  const items: DescriptionsProps['items'] = drawing
    ? [
        { key: 'file_no', label: '图号', children: drawing.file_no || '—' },
        { key: 'title', label: '标题', children: drawing.title || '—' },
        { key: 'material', label: '材料', children: drawing.material || '—' },
        {
          key: 'thickness',
          label: '厚度(mm)',
          children: drawing.thickness === null || drawing.thickness === undefined ? '—' : drawing.thickness,
        },
        { key: 'format', label: '文件格式', children: drawing.format ? drawing.format.toUpperCase() : '—' },
        { key: 'status', label: '解析状态', children: <DrawingStatusTag status={drawing.status} /> },
        { key: 'n_views', label: '视图数', children: drawing.n_views ?? 0 },
        { key: 'uploader', label: '上传人', children: drawing.uploader_id ? `#${drawing.uploader_id}` : '—' },
        { key: 'created_at', label: '上传时间', children: formatDateTime(drawing.created_at) },
        { key: 'updated_at', label: '更新时间', children: formatDateTime(drawing.updated_at) },
        {
          key: 'sha256',
          label: 'SHA256',
          span: 2,
          children: drawing.sha256 ? (
            <Text code copyable={{ text: drawing.sha256 }} style={{ wordBreak: 'break-all' }}>
              {drawing.sha256}
            </Text>
          ) : (
            '—'
          ),
        },
      ]
    : [];

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            图纸详情 {drawing?.file_no ? `· ${drawing.file_no}` : ''}
          </Title>
          <Text type="secondary">查看图纸元数据与视图指纹</Text>
        </div>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/drawings')}>
            返回图纸库
          </Button>
          <Button type="primary" icon={<SearchOutlined />} onClick={() => navigate(`/search?drawing_id=${drawingId}`)}>
            以此图检索
          </Button>
        </Space>
      </div>

      {drawingQuery.error ? (
        <QueryError error={drawingQuery.error} onRetry={() => void drawingQuery.refetch()} />
      ) : (
        <>
          {drawing?.status === 'failed' && drawing.parse_error && (
            <Alert
              type="error"
              showIcon
              message="图纸解析失败"
              description={drawing.parse_error}
              style={{ marginBottom: 16 }}
            />
          )}

          <Card title="元数据" loading={drawingQuery.isPending}>
            {drawing ? <Descriptions bordered column={{ xs: 1, sm: 1, md: 2 }} items={items} /> : null}
          </Card>

          <Card title="视图指纹" className="section-card">
            {drawingQuery.isPending ? (
              <Skeleton active paragraph={{ rows: 4 }} />
            ) : (
              <Table<ViewFingerprint>
                rowKey={(record) => String(record.id ?? record.view_idx)}
                size="middle"
                columns={VIEW_COLUMNS}
                dataSource={drawing?.views ?? []}
                pagination={false}
                locale={{ emptyText: '暂无视图指纹数据' }}
              />
            )}
          </Card>

          {statsEntries.length > 0 && (
            <Card title="图纸统计" className="section-card">
              <pre className="mono-block">{JSON.stringify(drawing?.stats, null, 2)}</pre>
            </Card>
          )}
        </>
      )}
    </>
  );
}
