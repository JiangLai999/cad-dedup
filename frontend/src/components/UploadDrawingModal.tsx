import { useEffect } from 'react';
import { App as AntdApp, Col, Form, Input, InputNumber, Modal, Row, Upload } from 'antd';
import { InboxOutlined } from '@ant-design/icons';
import { useMutation } from '@tanstack/react-query';
import type { UploadFile } from 'antd/es/upload/interface';
import { createDrawing } from '../api/drawings';
import { getErrorMessage } from '../utils/error';
import type { Drawing } from '../types';

interface UploadFormValues {
  file: UploadFile[];
  file_no?: string;
  title?: string;
  material?: string;
  thickness?: number | null;
}

interface UploadDrawingModalProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (drawing: Drawing) => void;
}

function normalizeFileList(event: UploadFile[] | { fileList: UploadFile[] }): UploadFile[] {
  return Array.isArray(event) ? event : event.fileList;
}

/** 上传 DXF 图纸：multipart 字段 file / file_no / title / material / thickness。 */
export default function UploadDrawingModal({ open, onClose, onUploaded }: UploadDrawingModalProps) {
  const [form] = Form.useForm<UploadFormValues>();
  const { message } = AntdApp.useApp();

  const mutation = useMutation({
    mutationFn: createDrawing,
    onSuccess: (drawing) => {
      message.success('图纸上传成功，已进入解析队列');
      form.resetFields();
      onUploaded(drawing);
    },
    onError: (error) => {
      message.error(getErrorMessage(error, '图纸上传失败'));
    },
  });

  useEffect(() => {
    if (!open) form.resetFields();
  }, [form, open]);

  const handleFinish = (values: UploadFormValues) => {
    const selected = values.file?.[0];
    const rawFile = selected?.originFileObj;
    if (!rawFile) {
      message.error('未能读取所选文件，请重新选择');
      return;
    }
    mutation.mutate({
      file: rawFile,
      file_no: values.file_no?.trim() || undefined,
      title: values.title?.trim() || undefined,
      material: values.material?.trim() || undefined,
      thickness: values.thickness ?? undefined,
    });
  };

  return (
    <Modal
      title="上传图纸"
      open={open}
      width={680}
      okText="上传"
      cancelText="取消"
      confirmLoading={mutation.isPending}
      maskClosable={!mutation.isPending}
      onOk={() => form.submit()}
      onCancel={onClose}
    >
      <Form<UploadFormValues> form={form} layout="vertical" onFinish={handleFinish} requiredMark="optional">
        <Form.Item
          name="file"
          label="DXF 文件"
          valuePropName="fileList"
          getValueFromEvent={normalizeFileList}
          rules={[{ required: true, message: '请选择要上传的 DXF 文件' }]}
        >
          <Upload.Dragger
            accept=".dxf"
            maxCount={1}
            beforeUpload={(file) => {
              const isDxf = file.name.toLowerCase().endsWith('.dxf');
              if (!isDxf) message.error('仅支持 .dxf 格式的图纸文件');
              return isDxf ? false : Upload.LIST_IGNORE;
            }}
          >
            <p className="ant-upload-drag-icon">
              <InboxOutlined />
            </p>
            <p className="ant-upload-text">点击或拖拽 DXF 文件到此处</p>
            <p className="ant-upload-hint">单个文件，大小不超过 200 MB</p>
          </Upload.Dragger>
        </Form.Item>
        <Row gutter={16}>
          <Col span={12}>
            <Form.Item name="file_no" label="图号">
              <Input placeholder="如：JX-2024-001" maxLength={64} allowClear />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item name="title" label="标题">
              <Input placeholder="如：支架板金件" maxLength={128} allowClear />
            </Form.Item>
          </Col>
        </Row>
        <Row gutter={16}>
          <Col span={12}>
            <Form.Item name="material" label="材料">
              <Input placeholder="如：Q235 / SUS304" maxLength={64} allowClear />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item name="thickness" label="厚度">
              <InputNumber min={0} max={1000} precision={2} addonAfter="mm" style={{ width: '100%' }} placeholder="如：3.0" />
            </Form.Item>
          </Col>
        </Row>
      </Form>
    </Modal>
  );
}
