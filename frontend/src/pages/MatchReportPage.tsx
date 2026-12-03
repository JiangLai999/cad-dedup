import {
  Alert,
  App as AntdApp,
  Button,
  Card,
  Descriptions,
  Form,
  Input,
  Radio,
  Result,
  Space,
  Spin,
  Typography,
} from 'antd';
import type { DescriptionsProps } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { getMatch, getMatchReport, reviewMatch } from '../api/matches';
import { useAuth } from '../auth/AuthContext';
import QueryError from '../components/QueryError';
import { MatchClassTag } from '../components/TagBadges';
import { formatDateTime, formatScore } from '../utils/format';
import { getErrorMessage } from '../utils/error';
import type { ReviewDecision, ReviewPayload } from '../types';

const { Text, Title } = Typography;

interface ReviewFormValues {
  decision: ReviewDecision;
  reason: string;
}

export default function MatchReportPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { message } = AntdApp.useApp();
  const [form] = Form.useForm<ReviewFormValues>();
  const queryClient = useQueryClient();
  const { user } = useAuth();

  const matchId = Number(id);
  const validId = Number.isInteger(matchId) && matchId > 0;

  const detailQuery = useQuery({
    queryKey: ['match', matchId],
    queryFn: () => getMatch(matchId),
    enabled: validId,
    retry: false,
  });

  const reportQuery = useQuery({
    queryKey: ['match-report', matchId],
    queryFn: () => getMatchReport(matchId),
    enabled: validId,
    retry: false,
  });

  const reviewMutation = useMutation({
    mutationFn: (payload: ReviewPayload) => reviewMatch(matchId, payload),
    onSuccess: () => {
      message.success('复核意见已提交');
      void queryClient.invalidateQueries({ queryKey: ['match', matchId] });
      void queryClient.invalidateQueries({ queryKey: ['matches'] });
    },
    onError: (error) => {
      message.error(getErrorMessage(error, '提交复核意见失败'));
    },
  });

  if (!validId) {
    return (
      <Result
        status="404"
        title="比对记录编号无效"
        extra={
          <Button type="primary" onClick={() => navigate('/search')}>
            返回检索
          </Button>
        }
      />
    );
  }

  const detail = detailQuery.data;

  const detailItems: DescriptionsProps['items'] = detail
    ? [
        {
          key: 'query',
          label: '查询图纸',
          children: detail.query_drawing_id ? `#${detail.query_drawing_id}` : '—',
        },
        {
          key: 'candidate',
          label: '候选图纸',
          children: detail.candidate_name || `#${detail.candidate_drawing_id}`,
        },
        { key: 'score', label: '相似度', children: formatScore(detail.score) },
        { key: 'class', label: '类别', children: <MatchClassTag value={detail.class} /> },
        {
          key: 'scale_k',
          label: '尺度系数 k',
          children: detail.scale_k === null || detail.scale_k === undefined ? '—' : detail.scale_k.toFixed(3),
        },
        { key: 'matched_views', label: '匹配视图数', children: detail.matched_views ?? '—' },
        { key: 'created_at', label: '比对时间', children: formatDateTime(detail.created_at) },
        {
          key: 'reason',
          label: '比对理由',
          span: 2,
          children: detail.reason || '—',
        },
      ]
    : [];

  const canReview = user?.role !== 'viewer';

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            比对报告 #{matchId}
          </Title>
          <Text type="secondary">查看差异报告并进行人工复核</Text>
        </div>
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/search')}>
          返回检索
        </Button>
      </div>

      {detailQuery.error && (
        <Alert
          type="warning"
          showIcon
          message="比对详情加载失败"
          description="报告与复核功能仍可正常使用。"
          style={{ marginBottom: 16 }}
        />
      )}

      {detail && (
        <Card title="比对信息" className="page-card" loading={detailQuery.isPending}>
          <Descriptions bordered size="small" column={{ xs: 1, sm: 1, md: 2 }} items={detailItems} />
        </Card>
      )}

      <Card
        title="差异报告"
        className="page-card"
        extra={
          <Button size="small" icon={<ReloadOutlined />} onClick={() => void reportQuery.refetch()}>
            刷新报告
          </Button>
        }
      >
        {reportQuery.isPending ? (
          <div className="center-loading">
            <Spin size="large" />
          </div>
        ) : reportQuery.error ? (
          <QueryError error={reportQuery.error} title="报告加载失败" onRetry={() => void reportQuery.refetch()} />
        ) : (
          <iframe
            className="report-frame"
            title={`比对报告 ${matchId}`}
            srcDoc={reportQuery.data ?? ''}
            sandbox="allow-same-origin"
          />
        )}
      </Card>

      <Card title="人工复核" className="page-card">
        <Form<ReviewFormValues>
          form={form}
          layout="vertical"
          initialValues={{ decision: 'reused', reason: '' }}
          onFinish={(values) => reviewMutation.mutate({ decision: values.decision, reason: values.reason.trim() })}
        >
          <Form.Item name="decision" label="复核结论" rules={[{ required: true, message: '请选择复核结论' }]}>
            <Radio.Group>
              <Radio.Button value="reused">复用（可直接借用）</Radio.Button>
              <Radio.Button value="rework">改图（修改后复用）</Radio.Button>
              <Radio.Button value="rejected">不复用</Radio.Button>
            </Radio.Group>
          </Form.Item>
          <Form.Item
            name="reason"
            label="复核原因"
            rules={[
              { required: true, message: '请填写复核原因' },
              { min: 2, message: '复核原因至少 2 个字符' },
            ]}
          >
            <Input.TextArea
              rows={3}
              maxLength={500}
              showCount
              placeholder="请说明复用 / 改图 / 不复用的判断依据，便于后续追溯"
              disabled={!canReview}
            />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0 }}>
            <Space>
              <Button type="primary" htmlType="submit" loading={reviewMutation.isPending} disabled={!canReview}>
                提交复核
              </Button>
              <Button onClick={() => form.resetFields()} disabled={!canReview}>
                重置
              </Button>
              {!canReview && <Text type="secondary">当前角色为只读用户，无法提交复核意见。</Text>}
            </Space>
          </Form.Item>
        </Form>
      </Card>
    </>
  );
}
