import { Button, Card, Col, Progress, Row, Statistic, Table, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { DatabaseOutlined, FileTextOutlined, ForkOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { listDrawings } from '../api/drawings';
import { listMatches } from '../api/matches';
import QueryError from '../components/QueryError';
import { MatchClassTag } from '../components/TagBadges';
import { formatDateTime, toPercent } from '../utils/format';
import type { MatchResult } from '../types';

const { Text, Title } = Typography;

const matchColumns: ColumnsType<MatchResult> = [
  { title: '比对编号', dataIndex: 'id', width: 100 },
  {
    title: '查询图纸',
    key: 'query',
    ellipsis: true,
    render: (_, record) => (record.query_drawing_id ? `#${record.query_drawing_id}` : '—'),
  },
  {
    title: '候选图纸',
    key: 'candidate',
    ellipsis: true,
    render: (_, record) => record.candidate_name || `#${record.candidate_drawing_id}`,
  },
  {
    title: '相似度',
    dataIndex: 'score',
    width: 170,
    render: (score: number) => <Progress percent={toPercent(score)} size="small" />,
  },
  {
    title: '类别',
    dataIndex: 'class',
    width: 120,
    render: (value: MatchResult['class']) => <MatchClassTag value={value} />,
  },
  {
    title: '比对时间',
    dataIndex: 'created_at',
    width: 160,
    render: (value: string | null | undefined) => formatDateTime(value),
  },
];

export default function DashboardPage() {
  const navigate = useNavigate();
  const drawingsQuery = useQuery({
    queryKey: ['drawings', 'overview'],
    queryFn: () => listDrawings({ limit: 200 }),
  });
  const matchesQuery = useQuery({
    queryKey: ['matches', 'recent'],
    queryFn: () => listMatches({ limit: 10 }),
  });

  const drawingTotal = drawingsQuery.data?.total ?? 0;
  const loadedDrawings = drawingsQuery.data?.items ?? [];
  const viewTotal = loadedDrawings.reduce((total, drawing) => total + (drawing.n_views ?? 0), 0);
  const viewsPartial = drawingTotal > loadedDrawings.length;

  const recentColumns: ColumnsType<MatchResult> = [
    ...matchColumns,
    {
      title: '操作',
      key: 'action',
      width: 110,
      render: (_, record) => (
        <Button type="link" size="small" onClick={() => navigate(`/matches/${record.id}`)}>
          查看报告
        </Button>
      ),
    },
  ];

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            工作台
          </Title>
          <Text type="secondary">图纸查重与相似零件复用概览</Text>
        </div>
        <Button type="primary" onClick={() => navigate('/search')}>
          发起检索
        </Button>
      </div>

      {drawingsQuery.error ? (
        <QueryError error={drawingsQuery.error} onRetry={() => void drawingsQuery.refetch()} />
      ) : (
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} xl={8}>
            <Card loading={drawingsQuery.isPending}>
              <Statistic title="图纸总数" value={drawingTotal} prefix={<FileTextOutlined />} suffix="张" />
            </Card>
          </Col>
          <Col xs={24} sm={12} xl={8}>
            <Card loading={drawingsQuery.isPending}>
              <Statistic title="视图总数" value={viewTotal} prefix={<ForkOutlined />} suffix="个" />
              {viewsPartial && (
                <Text type="secondary" className="stat-hint">
                  基于最近加载的 {loadedDrawings.length} 张图纸统计
                </Text>
              )}
            </Card>
          </Col>
          <Col xs={24} sm={12} xl={8}>
            <Card loading={matchesQuery.isPending}>
              <Statistic
                title="比对记录总数"
                value={matchesQuery.data?.total ?? 0}
                prefix={<DatabaseOutlined />}
                suffix="条"
              />
              <Text type="secondary" className="stat-hint">
                最近 10 条比对记录见下表
              </Text>
            </Card>
          </Col>
        </Row>
      )}

      <Card title="最近比对记录" className="section-card">
        {matchesQuery.error ? (
          <QueryError error={matchesQuery.error} onRetry={() => void matchesQuery.refetch()} />
        ) : (
          <Table<MatchResult>
            rowKey="id"
            size="middle"
            columns={recentColumns}
            dataSource={matchesQuery.data?.items ?? []}
            loading={matchesQuery.isPending}
            pagination={false}
            scroll={{ x: 900 }}
            locale={{ emptyText: '暂无比对记录，可先到「检索」页发起一次图纸查重' }}
          />
        )}
      </Card>
    </>
  );
}
