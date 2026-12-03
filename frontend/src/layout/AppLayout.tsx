import { useMemo, useState } from 'react';
import { App as AntdApp, Avatar, Button, Layout, Menu, Space } from 'antd';
import type { MenuProps } from 'antd';
import {
  AuditOutlined,
  DashboardOutlined,
  DeploymentUnitOutlined,
  FileTextOutlined,
  LogoutOutlined,
  SearchOutlined,
  SettingOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { RoleTag } from '../components/TagBadges';

const { Header, Sider, Content, Footer } = Layout;

type MenuItem = Required<MenuProps>['items'][number];

const BASE_MENU_ITEMS: MenuItem[] = [
  { key: '/', icon: <DashboardOutlined />, label: '工作台' },
  { key: '/drawings', icon: <FileTextOutlined />, label: '图纸库' },
  { key: '/search', icon: <SearchOutlined />, label: '检索' },
];

const ADMIN_MENU_ITEMS: MenuItem[] = [
  { key: '/settings', icon: <SettingOutlined />, label: '设置' },
  { key: '/audit', icon: <AuditOutlined />, label: '审计' },
  { key: '/users', icon: <TeamOutlined />, label: '用户' },
];

const PAGE_TITLES: Record<string, string> = {
  '/': '工作台',
  '/drawings': '图纸库',
  '/search': '图纸检索',
  '/settings': '系统设置',
  '/audit': '审计日志',
  '/users': '用户管理',
};

const NAV_PATHS = Object.keys(PAGE_TITLES);

function resolvePageTitle(pathname: string): string {
  if (pathname.startsWith('/drawings/')) return '图纸详情';
  if (pathname.startsWith('/matches/')) return '比对报告';
  return PAGE_TITLES[pathname] ?? 'CAD 图纸查重';
}

function resolveSelectedKeys(pathname: string): string[] {
  if (pathname === '/') return ['/'];
  const matched = NAV_PATHS.filter((path) => path !== '/').find((path) => pathname.startsWith(path));
  if (matched) return [matched];
  if (pathname.startsWith('/matches/')) return ['/search'];
  return [];
}

export default function AppLayout() {
  const { user, isAdmin, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { modal } = AntdApp.useApp();
  const [collapsed, setCollapsed] = useState(false);

  const menuItems = useMemo<MenuItem[]>(
    () => (isAdmin ? [...BASE_MENU_ITEMS, { type: 'divider' } as MenuItem, ...ADMIN_MENU_ITEMS] : BASE_MENU_ITEMS),
    [isAdmin],
  );

  const selectedKeys = useMemo(() => resolveSelectedKeys(location.pathname), [location.pathname]);
  const pageTitle = resolvePageTitle(location.pathname);

  const handleLogout = () => {
    modal.confirm({
      title: '确认退出登录？',
      content: '退出后需要重新登录才能继续使用系统。',
      okText: '退出',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => {
        signOut();
        navigate('/login', { replace: true });
      },
    });
  };

  return (
    <Layout className="app-layout">
      <Sider
        className="app-sider"
        theme="dark"
        width={224}
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        breakpoint="lg"
      >
        <div className="app-logo">
          <DeploymentUnitOutlined />
          {!collapsed && <span>CAD 图纸查重</span>}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={selectedKeys}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout className="app-main">
        <Header className="app-header">
          <span className="app-header-title">{pageTitle}</span>
          <Space size={12}>
            <Avatar size="small" icon={<UserOutlined />} />
            <span className="app-header-name">{user?.full_name || user?.username || '未登录'}</span>
            {user && <RoleTag role={user.role} />}
            <Button type="text" danger icon={<LogoutOutlined />} onClick={handleLogout}>
              退出
            </Button>
          </Space>
        </Header>
        <Content className="app-content">
          <Outlet />
        </Content>
        <Footer className="app-footer">CAD 图纸查重与相似零件复用平台 · 企业内部私有化部署</Footer>
      </Layout>
    </Layout>
  );
}
