import type { ReactNode } from 'react';
import { Button, Result, Spin } from 'antd';
import { useNavigate } from 'react-router-dom';
import { useAuth } from './AuthContext';

/** 管理员路由守卫：仅 admin 可访问设置 / 审计 / 用户管理。 */
export default function RequireAdmin({ children }: { children: ReactNode }) {
  const { isAdmin, initializing } = useAuth();
  const navigate = useNavigate();

  if (initializing) {
    return (
      <div className="center-loading">
        <Spin size="large" />
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <Result
        status="403"
        title="403"
        subTitle="抱歉，该页面仅管理员可访问。"
        extra={
          <Button type="primary" onClick={() => navigate('/')}>
            返回工作台
          </Button>
        }
      />
    );
  }

  return <>{children}</>;
}
