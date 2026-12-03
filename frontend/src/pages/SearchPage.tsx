import { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Empty, Form, InputNumber, Progress, Select, Spin, Table, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { SearchOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { getDrawing, listDrawings } from '../api/drawings';
import { searchSimilarDrawings } from '../api/search';
import QueryError from '../components/QueryError';
import { MatchClassTag } from '../components/TagBadges';
import { formatScore, toPercent } from '../utils/format';
import type { MatchResult, SearchPayload } from '../types';

const { Text, Title } = Typography;

const OPTION_LIMIT = 50;

interface SearchFormValues {
  drawing_id: number;
  top_n: number;
}

export default function SearchPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [form] = Form.useForm<SearchFormValues>();

  const [keyword, setKeyword] = useState('');
  const [debouncedKeyword, setDebouncedKeyword] = useState('');

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedKeyword(keyword.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [keyword]);

  const initialDrawingId = useMemo(() => {
    const raw = Number(searchParams.get('drawing_id'));
    return Number.isInteger(raw) && raw > 0 ? raw : undefined;
  }, [searchParams]);

  // 远程搜索查询图纸，避免一次拉取全部图纸
  const drawingsQuery = useQuery({
    queryKey: ['drawings', 'select', debouncedKeyword],
    queryFn: () => listDrawings({ q: debouncedKeyword || undefined, limit: OPTION_LIMIT }),
  });

  // 从图纸详情页跳转时，补全当前选中图纸的展示名称
  const initialDrawingQuery = useQuery({
    queryKey: ['drawing', initialDrawingId],
    queryFn: () => getDrawing(initialDrawingId as number),
    enabled: initialDrawingId !== undefined,
  });

  const searchMutation = useMutation({
    mutationFn: (payload: SearchPayload) => searchSimilarDrawings(payload),
  });

  useEffect(() => {
    if (initialDrawingId !== undefined) {
      form.setFieldsValue({ drawing_id: initialDrawingId, top_n: 10 });
    }
  }, [form, initialDrawingId]);

  const drawingOptions = useMemo(() => {
    const options = new Map<number, string>();
    if (initialDrawingQuery.data) {
      const drawing = initialDrawingQuery.data;
      options.set(
        drawing.id,
        [drawing.file_no, drawing.title].filter((part): part is string => Boolean(part)).join(' · ') ||
          `图纸 #${drawing.id}`,
      );
    }
    for (const drawing of drawingsQuery.data?.items ?? []) {
      options.set(
        drawing.id,
        [drawing.file_no, drawing.title].filter((part): part is string => Boolean(part)).join(' · ') ||
          `图纸 #${drawing.id}`,
      );
    }
    return Array.from(options, ([value, label]) => ({ value, label }));
  }, [drawingsQuery.data, initialDrawingQuery.data]);

  const results = searchMutation.data?.results ?? [];

  const columns: ColumnsType<MatchResult> = [
    {
      title: '候选图纸',
      key: 'candidate',
      ellipsis: true,
      render: (_, record) => (
        <div>
          <div>{record.candidate_name || `#${record.candidate_drawing_id}`}</div>
          <Text type="secondary" style={{ fontSize: 12 }}>
            图纸 #{record.candidate_drawing_id}
          </Text>
        </div>
      ),
    },
    {
      title: '相似度',
      dataIndex: 'score',
      width: 170,
      render: (score: number) => <Progress percent={toPercent(score)} size="small" format={() => formatScore(score)} />,
    },
    {
      title: '类别',
      dataIndex: 'class',
      width: 130,
      render: (value: MatchResult['class']) => <MatchClassTag value={value} />,
    },
    {
      title: '尺度系数 k',
      dataIndex: 'scale_k',
      width: 120,
      render: (value: number | null) => (value === null || value === undefined ? '—' : value.toFixed(3)),
    },
    { title: '匹配视图数', dataIndex: 'matched_views', width: 120 },
    {
      title: '理由',
      dataIndex: 'reason',
      ellipsis: true,
      render: (value: string | null) => value || '—',
    },
    {
      title: '操作',
      key: 'action',
      width: 160,
      fixed: 'right',
      render: (_, record) => (
        <>
          <Button type="link" size="small" onClick={() => navigate(`/matches/${record.id}`)}>
            查看报告
          </Button>
          <Button type="link" size="small" onClick={() => navigate(`/drawings/${record.candidate_drawing_id}`)}>
            候选详情
          </Button>
        </>
      ),
    },
  ];

  const handleFinish = (values: SearchFormValues) => {
    searchMutation.mutate({ drawing_id: values.drawing_id, top_n: values.top_n });
  };

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            图纸检索
          </Title>
          <Text type="secondary">选择一张图纸，检索历史库中相似的图纸与可复用零件</Text>
        </div>
      </div>

      <Card className="page-card" title="发起检索">
        {drawingsQuery.error ? (
          <QueryError error={drawingsQuery.error} onRetry={() => void drawingsQuery.refetch()} />
        ) : (
          <Form<SearchFormValues> form={form} layout="inline" initialValues={{ top_n: 10 }} onFinish={handleFinish}>
            <Form.Item
              name="drawing_id"
              label="查询图纸"
              rules={[{ required: true, message: '请选择查询图纸' }]}
              style={{ minWidth: 400, marginBottom: 8 }}
            >
              <Select
                showSearch
                allowClear
                filterOption={false}
                onSearch={setKeyword}
                placeholder="输入图号 / 标题搜索图纸"
                loading={drawingsQuery.isPending}
                notFoundContent={drawingsQuery.isFetching ? <Spin size="small" /> : undefined}
                options={drawingOptions}
                style={{ width: 400 }}
              />
            </Form.Item>
            <Form.Item name="top_n" label="返回数量" rules={[{ required: true, message: '请输入返回数量' }]} style={{ marginBottom: 8 }}>
              <InputNumber min={1} max={50} precision={0} addonAfter="条" style={{ width: 130 }} />
            </Form.Item>
            <Form.Item style={{ marginBottom: 8 }}>
              <Button type="primary" htmlType="submit" icon={<SearchOutlined />} loading={searchMutation.isPending}>
                开始检索
              </Button>
            </Form.Item>
          </Form>
        )}
      </Card>

      {searchMutation.error && (
        <div className="page-card">
          <QueryError error={searchMutation.error} title="检索失败" />
        </div>
      )}

      {searchMutation.data && (
        <Alert
          type="info"
          showIcon
          className="page-card"
          message={`检索任务 #${searchMutation.data.job_id} 已完成，共返回 ${results.length} 条候选结果`}
        />
      )}

      <Card title="检索结果" className="page-card">
        {!searchMutation.data ? (
          <Empty description="尚未发起检索，请选择查询图纸后点击「开始检索」" />
        ) : results.length === 0 ? (
          <Empty description="未找到相似图纸，可尝试增大返回数量或确认图纸已完成解析" />
        ) : (
          <Table<MatchResult>
            rowKey="id"
            size="middle"
            columns={columns}
            dataSource={results}
            loading={searchMutation.isPending}
            pagination={false}
            scroll={{ x: 1100 }}
          />
        )}
      </Card>
    </>
  );
}
