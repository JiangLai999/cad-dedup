import { useEffect, useState } from 'react';
import { Alert, App as AntdApp, Button, Card, Col, Row, Skeleton, Space, Typography } from 'antd';
import { ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { getSettings, updateSettings } from '../api/settings';
import QueryError from '../components/QueryError';
import { getErrorMessage } from '../utils/error';
import type { AppSettings } from '../types';

const { Text, Title } = Typography;

interface ParsedThresholds {
  value?: Record<string, number>;
  error?: string;
}

interface ParsedWeights {
  value?: AppSettings['weights'];
  error?: string;
}

function parseThresholds(text: string): ParsedThresholds {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { error: '阈值 JSON 格式不正确，请检查语法' };
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    return { error: '阈值必须是一个 JSON 对象，例如 {"class_a_min_score": 0.9}' };
  }
  const result: Record<string, number> = {};
  for (const [key, value] of Object.entries(parsed as Record<string, unknown>)) {
    if (typeof value !== 'number' || Number.isNaN(value)) {
      return { error: `阈值 "${key}" 必须是数字` };
    }
    if (value < 0 || value > 1) {
      return { error: `阈值 "${key}" 必须在 [0, 1] 范围内` };
    }
    result[key] = value;
  }
  return { value: result };
}

function parseWeights(text: string): ParsedWeights {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { error: '权重 JSON 格式不正确，请检查语法' };
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    return { error: '权重必须是一个 JSON 对象，包含 view / drawing 两个分组' };
  }
  const record = parsed as Record<string, unknown>;
  const result: AppSettings['weights'] = { view: {}, drawing: {} };
  for (const scope of ['view', 'drawing'] as const) {
    const scopeValue = record[scope];
    if (typeof scopeValue !== 'object' || scopeValue === null || Array.isArray(scopeValue)) {
      return { error: `权重 "${scope}" 必须是一个 JSON 对象` };
    }
    for (const [key, value] of Object.entries(scopeValue as Record<string, unknown>)) {
      if (typeof value !== 'number' || Number.isNaN(value)) {
        return { error: `权重 "${scope}.${key}" 必须是数字` };
      }
      if (value < 0) {
        return { error: `权重 "${scope}.${key}" 必须为非负数` };
      }
      result[scope][key] = value;
    }
  }
  return { value: result };
}

export default function SettingsPage() {
  const { message } = AntdApp.useApp();
  const queryClient = useQueryClient();
  const [thresholdText, setThresholdText] = useState('');
  const [weightText, setWeightText] = useState('');
  const [jsonError, setJsonError] = useState<string | null>(null);

  const settingsQuery = useQuery({ queryKey: ['settings'], queryFn: getSettings });

  useEffect(() => {
    if (settingsQuery.data) {
      setThresholdText(JSON.stringify(settingsQuery.data.thresholds ?? {}, null, 2));
      setWeightText(JSON.stringify(settingsQuery.data.weights ?? {}, null, 2));
    }
  }, [settingsQuery.data]);

  const mutation = useMutation({
    mutationFn: (payload: AppSettings) => updateSettings(payload),
    onSuccess: (data) => {
      message.success('设置已保存');
      setThresholdText(JSON.stringify(data.thresholds ?? {}, null, 2));
      setWeightText(JSON.stringify(data.weights ?? {}, null, 2));
      queryClient.setQueryData(['settings'], data);
    },
    onError: (error) => {
      message.error(getErrorMessage(error, '保存设置失败'));
    },
  });

  const handleSave = () => {
    const thresholds = parseThresholds(thresholdText);
    if (thresholds.error) {
      setJsonError(thresholds.error);
      return;
    }
    const weights = parseWeights(weightText);
    if (weights.error) {
      setJsonError(weights.error);
      return;
    }
    setJsonError(null);
    mutation.mutate({ thresholds: thresholds.value ?? {}, weights: weights.value ?? { view: {}, drawing: {} } });
  };

  const handleReload = async () => {
    setJsonError(null);
    const result = await settingsQuery.refetch();
    if (result.data) {
      setThresholdText(JSON.stringify(result.data.thresholds ?? {}, null, 2));
      setWeightText(JSON.stringify(result.data.weights ?? {}, null, 2));
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            系统设置
          </Title>
          <Text type="secondary">配置匹配算法阈值与权重，保存后对新发起的检索生效</Text>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => void handleReload()}>
            重新加载
          </Button>
          <Button
            type="primary"
            icon={<SaveOutlined />}
            loading={mutation.isPending}
            onClick={handleSave}
            disabled={settingsQuery.isPending || Boolean(settingsQuery.error)}
          >
            保存设置
          </Button>
        </Space>
      </div>

      <Alert
        type="info"
        showIcon
        className="page-card"
        message="JSON 配置说明"
        description="thresholds 为相似度分类阈值（取值 0~1，如 class_a_min_score / class_c_min_score / class_b_max_scale_dev / scale_unity_tol）；weights 为匹配权重，按 view（视图级）与 drawing（整图级）两个分组配置，取值非负。"
      />

      {jsonError && <Alert type="error" showIcon className="page-card" message={jsonError} />}

      {settingsQuery.error ? (
        <QueryError error={settingsQuery.error} onRetry={() => void handleReload()} />
      ) : settingsQuery.isPending ? (
        <Card>
          <Skeleton active paragraph={{ rows: 10 }} />
        </Card>
      ) : (
        <Row gutter={[16, 16]}>
          <Col xs={24} xl={12}>
            <Card title="相似度阈值（thresholds）">
              <textarea
                className="json-editor"
                spellCheck={false}
                value={thresholdText}
                onChange={(event) => setThresholdText(event.target.value)}
                rows={16}
                aria-label="相似度阈值 JSON"
              />
            </Card>
          </Col>
          <Col xs={24} xl={12}>
            <Card title="匹配权重（weights）">
              <textarea
                className="json-editor"
                spellCheck={false}
                value={weightText}
                onChange={(event) => setWeightText(event.target.value)}
                rows={16}
                aria-label="匹配权重 JSON"
              />
            </Card>
          </Col>
        </Row>
      )}
    </>
  );
}
