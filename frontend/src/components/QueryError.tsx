import { Alert, Button } from 'antd';
import { getErrorMessage } from '../utils/error';

interface QueryErrorProps {
  error: unknown;
  title?: string;
  onRetry?: () => void;
}

/** 统一的请求错误提示（可带重试按钮）。 */
export default function QueryError({ error, title = '数据加载失败', onRetry }: QueryErrorProps) {
  return (
    <Alert
      type="error"
      showIcon
      message={title}
      description={getErrorMessage(error)}
      action={
        onRetry ? (
          <Button size="small" onClick={onRetry}>
            重试
          </Button>
        ) : undefined
      }
    />
  );
}
