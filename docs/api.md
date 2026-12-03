# API 速查（v1）

- Base URL：`/api/v1`
- 交互式文档：`/api/docs`（Swagger UI）、`/api/openapi.json`
- 认证：`Authorization: Bearer <access_token>`（登录接口除外）
- 错误格式：`{"detail": "..."}`，权限不足 403、未认证 401、参数 422
- 分页：`{items, total, limit, offset}`

## 认证

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/auth/login` | `application/x-www-form-urlencoded`：`username`、`password` → `{access_token, refresh_token, token_type}` |
| POST | `/auth/refresh` | `{"refresh_token": "..."}` → 新 token 对 |
| GET | `/auth/me` | 当前用户与角色 |

```powershell
$tok = (Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/auth/login `
  -Body @{username='admin'; password='change-me-admin'}).access_token
$h = @{ Authorization = "Bearer $tok" }
Invoke-RestMethod -Uri http://localhost:8000/api/v1/auth/me -Headers $h
```

## 图纸

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/drawings` | admin/engineer | multipart：`file`（DXF）、`file_no`、`title`、`material`、`thickness`；返回 201（新）或 200（sha256 已存在） |
| GET | `/drawings?q=&status=&limit=&offset=` | 所有 | 图纸列表 |
| GET | `/drawings/{id}` | 所有 | 详情（含视图指纹摘要） |
| GET | `/drawings/{id}/thumbnail` | 所有 | PNG 缩略图 |
| DELETE | `/drawings/{id}` | admin/engineer | 软删除 |

## 检索与比对

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/search` | 所有 | `{"drawing_id": 1, "top_n": 10}` → `{job_id, query_drawing_id, status, results[]}` |
| GET | `/matches?drawing_id=&limit=&offset=` | 所有 | 历史比对记录 |
| GET | `/matches/{id}` | 所有 | 比对详情（含 view_pairs） |
| GET | `/matches/{id}/report` | 所有 | HTML 差异报告（可浏览器直接打印） |
| POST | `/matches/{id}/review` | admin/engineer/reviewer | `{"decision": "reused|rework|rejected", "reason": "..."}` |
| POST | `/matches/{id}/feedback` | 所有 | `{"label": "same|similar|different", "reason": "..."}` |

结果字段：`score`、`class`（A/B/C/D）、`scale_k`（候选/查询尺寸比，仅 A/B 有值）、`matched_views`、`reason`。

## 配置 / 用户 / 审计

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| GET | `/settings` | 所有 | 读取阈值与权重 |
| PUT | `/settings` | admin | 更新并立即生效（写入算法配置） |
| GET | `/users`；POST `/users`；PATCH/DELETE `/users/{id}` | admin | 用户管理（DELETE 为停用） |
| GET | `/audit?limit=&offset=` | admin | 审计日志（登录/上传/删除/检索/复核/配置变更） |

设置示例：

```json
{
  "thresholds": {
    "class_a_min_score": 0.93,
    "class_c_min_score": 0.80,
    "class_b_max_scale_dev": 0.05,
    "scale_unity_tol": 0.02
  },
  "weights": {
    "view": {"grid": 0.40, "hu": 0.20, "topology": 0.20, "holes": 0.20},
    "drawing": {"mean": 0.65, "max": 0.15, "coverage": 0.20}
  }
}
```

## 系统

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/healthz` | 存活 |
| GET | `/readyz` | 就绪（含 DB 检查） |
| GET | `/metrics` | Prometheus 指标（根路径 `/metrics` 同样可用） |
