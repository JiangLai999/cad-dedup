import { useState } from 'react';
import { App as AntdApp, Alert, Button, Card, Form, Input, Typography } from 'antd';
import { LockOutlined, SafetyCertificateOutlined, UserOutlined } from '@ant-design/icons';
import { Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { login } from '../api/auth';
import { useAuth } from '../auth/AuthContext';
import { getErrorMessage } from '../utils/error';

const { Text, Title } = Typography;

interface LoginFormValues {
  username: string;
  password: string;
}

function resolveRedirectTarget(state: unknown, redirectParam: string | null): string {
  const fromState =
    typeof state === 'object' && state !== null && 'from' in state ? (state as { from?: unknown }).from : undefined;
  for (const candidate of [fromState, redirectParam]) {
    if (typeof candidate === 'string' && candidate.startsWith('/') && !candidate.startsWith('//') && !candidate.startsWith('/login')) {
      return candidate;
    }
  }
  return '/';
}

export default function LoginPage() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { message } = AntdApp.useApp();
  const [submitting, setSubmitting] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const redirectTarget = resolveRedirectTarget(location.state, searchParams.get('redirect'));

  if (user) {
    return <Navigate to={redirectTarget} replace />;
  }

  const handleFinish = async (values: LoginFormValues) => {
    setSubmitting(true);
    setLoginError(null);
    try {
      const tokens = await login(values.username.trim(), values.password);
      await signIn(tokens);
      message.success('登录成功');
      navigate(redirectTarget, { replace: true });
    } catch (error) {
      const text = getErrorMessage(error, '登录失败，请检查用户名和密码');
      setLoginError(text);
      message.error(text);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-page">
      <Card className="login-card">
        <Title level={3} className="login-title">
          CAD 图纸查重与零件复用平台
        </Title>
        <Text className="login-subtitle">企业版 · 相似图纸检索与零件复用</Text>

        {loginError && <Alert type="error" showIcon message={loginError} style={{ marginBottom: 16 }} />}

        <Form<LoginFormValues> name="login" size="large" autoComplete="on" onFinish={handleFinish}>
          <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input prefix={<UserOutlined />} placeholder="用户名" autoComplete="username" allowClear />
          </Form.Item>
          <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password prefix={<LockOutlined />} placeholder="密码" autoComplete="current-password" />
          </Form.Item>
          <Form.Item style={{ marginBottom: 8 }}>
            <Button type="primary" htmlType="submit" block loading={submitting}>
              登录
            </Button>
          </Form.Item>
        </Form>

        <Text className="login-footer">
          <SafetyCertificateOutlined /> 企业内部私有化部署，图纸数据不出厂
        </Text>
      </Card>
    </div>
  );
}
