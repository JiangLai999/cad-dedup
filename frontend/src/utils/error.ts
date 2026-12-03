import axios from 'axios';

interface ApiErrorDetail {
  msg?: string;
  message?: string;
}

interface ApiErrorBody {
  detail?: string | ApiErrorDetail[];
}

/** 从 axios / 通用 Error 中提取可展示的中文错误信息。 */
export function getErrorMessage(error: unknown, fallback = '请求失败，请稍后重试'): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail
        .map((item) => item.msg ?? item.message)
        .filter((message): message is string => Boolean(message));
      if (messages.length > 0) return messages.join('；');
    }
    const status = error.response?.status;
    if (status === 401) return '登录状态已失效，请重新登录';
    if (status === 403) return '没有权限执行该操作';
    if (status === 404) return '请求的资源不存在';
    if (status === 413) return '文件过大，超出服务端上传限制';
    if (status === 422) return '提交的数据格式不正确，请检查后重试';
    if (status === 500) return '服务端内部错误，请稍后重试';
    if (status) return `请求失败（HTTP ${status}）`;
    if (error.code === 'ECONNABORTED') return '请求超时，请稍后重试';
    if (error.message) return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}
