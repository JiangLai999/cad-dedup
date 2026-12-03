# 企业级架构设计（v2.0，2026-12）

> 目标：从 PoC v0.1 升级为**私有化部署的企业级 2D 图纸查重 / 相似零件复用平台**。
> 定位：企业内部部署（on-prem），面向设计、工艺、报价部门；只推荐、人工确认，不自动合并。

## 1. 技术栈（最终选型）

| 层次 | 选型 | 说明 |
|---|---|---|
| 后端 | Python 3.13 + **FastAPI** + Pydantic v2 + Uvicorn | OpenAPI、异步 IO、类型安全 |
| 数据库 | **PostgreSQL 16**（生产）+ SQLAlchemy 2 + Alembic | 本地测试可用 SQLite（SQLAlchemy 兼容） |
| 缓存/队列 | **Redis 7 + Celery** | 异步导入/报告生成、后续批量任务 |
| 对象存储 | **MinIO（S3 兼容）**；本地开发可切 `local` 驱动 | 图纸原件、缩略图、差异报告 |
| 算法库 | 现有 `cad_dedup` 包（DXF 解析/指纹/匹配/分类） | 迁入 `backend/cad_dedup`，保持独立可测 |
| 前端 | **React 18 + TypeScript + Vite + Ant Design 5 + React Router 6 + TanStack Query + axios** | 企业后台风格 |
| 认证 | JWT（access + refresh）+ **Argon2** 密码哈希 + RBAC | admin / engineer / reviewer / viewer |
| 可观测 | structlog JSON 日志 + Prometheus `/metrics` + `/healthz`、`/readyz` | ELK/Loki 可接入 |
| 部署 | **Docker Compose**（单机私有化）；后续 K8s | Nginx 托管前端并反代 `/api` |
| 测试 | pytest + FastAPI TestClient + GitHub Actions CI | 后端单测 + 前端构建检查 |

> 许可约束：项目 MIT；依赖限定 MIT/BSD/Apache（避免 PyMuPDF、Ultralytics 等 AGPL）。

## 2. 仓库结构（monorepo）

```
cad-dedup/
├── backend/
│   ├── app/                    # FastAPI 应用
│   │   ├── main.py
│   │   ├── core/               # config / db / security / logging
│   │   ├── models.py           # SQLAlchemy 模型
│   │   ├── schemas.py          # Pydantic DTO
│   │   ├── deps.py             # 依赖注入（当前用户、RBAC、DB）
│   │   ├── api/                # auth / drawings / matches / admin / system
│   │   ├── services/           # storage / matching / report / audit / import
│   │   └── workers/            # Celery app + tasks
│   ├── cad_dedup/              # 算法库（从 src/ 迁入，保持独立）
│   ├── alembic/                # 数据库迁移
│   ├── tests/
│   ├── pyproject.toml
│   ├── Dockerfile
│   └── alembic.ini
├── frontend/                   # React + TS + AntD
│   ├── src/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── infra / 根目录
│   ├── docker-compose.yml      # postgres / redis / minio / api / worker / web
│   ├── .env.example
│   ├── Makefile
│   └── .github/workflows/ci.yml
├── docs/                       # 架构、部署、API、数据源、调研报告
├── scripts/                    # 数据获取、合成数据、演示
├── data/                       # 样例/合成数据（第三方数据不入库）
└── README.md / LICENSE
```

## 3. 角色与权限（RBAC）

| 角色 | 权限 |
|---|---|
| admin | 全部；用户管理、阈值配置、审计查询、删除图纸 |
| engineer | 上传/导入图纸、发起检索、查看报告、提交复核 |
| reviewer | 查看检索/报告、提交复核意见 |
| viewer | 只读（图纸库、检索结果） |

## 4. REST API（v1，前缀 `/api/v1`）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /auth/login | 表单 username/password → access/refresh token |
| POST | /auth/refresh | 刷新 access token |
| GET | /auth/me | 当前用户 |
| GET/POST | /users | 用户列表 / 创建（admin） |
| PATCH/DELETE | /users/{id} | 更新/停用（admin） |
| POST | /drawings | multipart 上传 + 元数据；解析、指纹入库 |
| GET | /drawings | 分页 + 关键字/状态过滤 |
| GET/DELETE | /drawings/{id} | 详情 / 软删除 |
| GET | /drawings/{id}/thumbnail | 缩略图（storage 返回） |
| POST | /search | {drawing_id, top_n} → 检索结果（持久化 job+results） |
| GET | /matches/{id} | 单条比对详情 |
| GET | /matches/{id}/report | HTML 差异报告（含叠加高亮图） |
| POST | /matches/{id}/review | 复核决策 reused / rework / rejected + 原因 |
| GET | /matches | 按 drawing_id 查询历史比对 |
| GET/PUT | /settings | 阈值/权重配置（admin 可写） |
| GET | /audit | 审计日志（admin） |
| GET | /healthz /readyz /metrics | 存活/就绪/Prometheus |

统一错误格式：`{"detail": "..."}`；分页返回 `{"items": [...], "total": N, "limit": L, "offset": O}`。

## 5. 数据模型（PostgreSQL）

- `users`：id、username(unique)、email、full_name、hashed_password、role、is_active、created_at
- `drawings`：id、file_no、title、material、thickness、format、storage_key、sha256(unique)、status(pending/parsing/ready/failed)、parse_error、n_views、stats(JSON)、uploader_id、is_deleted、created_at、updated_at
- `view_fingerprints`：id、drawing_id(FK)、view_idx、scale、data(JSON)、created_at
- `match_jobs`：id、query_drawing_id、status、created_by、created_at、finished_at
- `match_results`：id、job_id、candidate_drawing_id、score、class(A/B/C/D)、scale_k、matched_views、view_pairs(JSON)、reason、created_at
- `feedback`：id、match_result_id、label、reason、user_id、created_at
- `audit_logs`：id、actor_id、action、object_type、object_id、payload(JSON)、ip、created_at
- `settings`：key(PK)、value(JSON)、updated_at、updated_by

## 6. 关键环境变量（.env.example 同步维护）

```
APP_ENV=production
SECRET_KEY=change-me
DATABASE_URL=postgresql+psycopg://cad:cad@db:5432/cad
REDIS_URL=redis://redis:6379/0
STORAGE_BACKEND=minio            # local | minio(s3)
STORAGE_LOCAL_ROOT=/data/storage
S3_ENDPOINT=minio:9000
S3_BUCKET=cad-dedup
S3_ACCESS_KEY=...
S3_SECRET_KEY=...
CORS_ORIGINS=http://localhost:8080
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change-me-admin
JWT_ACCESS_MINUTES=30
JWT_REFRESH_DAYS=7
MAX_UPLOAD_MB=200
LOG_LEVEL=INFO
```

## 7. 部署拓扑（Docker Compose）

- `db`：postgres:16-alpine（volume `pgdata`）
- `redis`：redis:7-alpine
- `minio`：minio/minio（9000/9001，volume `miniodata`）
- `api`：backend 镜像，8000，依赖 db/redis/minio，执行 `alembic upgrade head` 后启动 uvicorn
- `worker`：同镜像，`celery -A app.workers.celery_app worker`
- `web`：frontend 镜像（Nginx），8080 → 反代 `/api` 到 api:8000
- 健康检查：db/redis/minio/api/web 均配置 healthcheck

## 8. 里程碑

- **M1（本阶段）**：企业骨架 + 认证/RBAC + 图纸上传/解析入库 + 检索 + 结果/报告 + 复核/审计 + 阈值配置 + Docker Compose + 前端基础页面 + CI
- **M2**：批量导入任务、FAISS 规模化、PDF/扫描件分支、报告 PDF 导出
- **M3**：PDM/PLM 对接、权限细化、审计报表、K8s/高可用

## 9. 安全与合规

- 密码 Argon2；JWT 密钥环境注入；最小角色权限；上传扩展名/大小/解析错误校验
- 审计所有敏感操作（登录、上传、删除、检索、复核、配置变更）
- 私有化部署，图纸不出厂；无 AGPL 依赖；FTO 另行评估
