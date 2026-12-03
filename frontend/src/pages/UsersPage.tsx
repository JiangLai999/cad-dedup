import { useState } from 'react';
import { App as AntdApp, Button, Form, Input, Modal, Select, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { PlusOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { createUser, listUsers } from '../api/users';
import QueryError from '../components/QueryError';
import { RoleTag } from '../components/TagBadges';
import { ROLE_LABELS, formatDateTime } from '../utils/format';
import { getErrorMessage } from '../utils/error';
import type { AppUser, Role, UserCreatePayload } from '../types';

const { Text, Title } = Typography;

const ROLE_OPTIONS = (Object.keys(ROLE_LABELS) as Role[]).map((role) => ({
  value: role,
  label: ROLE_LABELS[role],
}));

const columns: ColumnsType<AppUser> = [
  { title: 'ID', dataIndex: 'id', width: 80 },
  { title: '用户名', dataIndex: 'username', width: 180 },
  {
    title: '姓名',
    dataIndex: 'full_name',
    width: 180,
    render: (value: string | null) => value || '—',
  },
  { title: '角色', dataIndex: 'role', width: 130, render: (role: Role) => <RoleTag role={role} /> },
  {
    title: '状态',
    dataIndex: 'is_active',
    width: 100,
    render: (value: boolean | undefined) =>
      value === false ? <Tag color="error">已停用</Tag> : <Tag color="success">启用</Tag>,
  },
  { title: '邮箱', dataIndex: 'email', width: 220, render: (value: string | null) => value || '—' },
  {
    title: '创建时间',
    dataIndex: 'created_at',
    width: 170,
    render: (value: string | null | undefined) => formatDateTime(value),
  },
];

export default function UsersPage() {
  const { message } = AntdApp.useApp();
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm<UserCreatePayload>();

  const usersQuery = useQuery({ queryKey: ['users'], queryFn: listUsers });

  const createMutation = useMutation({
    mutationFn: (payload: UserCreatePayload) => createUser(payload),
    onSuccess: () => {
      message.success('用户创建成功');
      setCreateOpen(false);
      form.resetFields();
      void queryClient.invalidateQueries({ queryKey: ['users'] });
    },
    onError: (error) => {
      message.error(getErrorMessage(error, '创建用户失败'));
    },
  });

  return (
    <>
      <div className="page-header">
        <div>
          <Title level={4} className="page-header-title">
            用户管理
          </Title>
          <Text type="secondary">管理系统账号与角色权限（admin / engineer / reviewer / viewer）</Text>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
          新建用户
        </Button>
      </div>

      {usersQuery.error ? (
        <QueryError error={usersQuery.error} onRetry={() => void usersQuery.refetch()} />
      ) : (
        <Table<AppUser>
          rowKey="id"
          size="middle"
          columns={columns}
          dataSource={usersQuery.data?.items ?? []}
          loading={usersQuery.isPending}
          scroll={{ x: 1000 }}
          pagination={{ pageSize: 20, showSizeChanger: false, showTotal: (total) => `共 ${total} 个用户` }}
        />
      )}

      <Modal
        title="新建用户"
        open={createOpen}
        width={560}
        okText="创建"
        cancelText="取消"
        confirmLoading={createMutation.isPending}
        onOk={() => form.submit()}
        onCancel={() => setCreateOpen(false)}
        afterClose={() => form.resetFields()}
      >
        <Form<UserCreatePayload>
          form={form}
          layout="vertical"
          initialValues={{ role: 'engineer' }}
          onFinish={(values) => createMutation.mutate(values)}
        >
          <Form.Item
            name="username"
            label="用户名"
            rules={[
              { required: true, message: '请输入用户名' },
              { min: 3, message: '用户名至少 3 个字符' },
              { pattern: /^[a-zA-Z0-9_.-]+$/, message: '用户名仅支持字母、数字、下划线、点和中划线' },
            ]}
          >
            <Input placeholder="登录用户名，如 zhangsan" maxLength={64} allowClear />
          </Form.Item>
          <Form.Item name="full_name" label="姓名" rules={[{ required: true, message: '请输入姓名' }]}>
            <Input placeholder="真实姓名，如 张三" maxLength={64} allowClear />
          </Form.Item>
          <Form.Item
            name="password"
            label="初始密码"
            rules={[
              { required: true, message: '请输入初始密码' },
              { min: 6, message: '密码至少 6 个字符' },
            ]}
          >
            <Input.Password placeholder="至少 6 个字符" maxLength={128} />
          </Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true, message: '请选择角色' }]}>
            <Select options={ROLE_OPTIONS} placeholder="请选择角色" />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
