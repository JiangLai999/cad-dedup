# CAD 图纸查重 / 相似零件复用平台

企业级私有化部署的 2D 图纸查重系统：输入一张机械零件图纸，从历史图纸库中检索“可视为同一零件、可复用”的图纸，输出相似度、A/B/C/D 判定、等比系数 k、差异高亮报告，并由人工复核确认。

- **判定口径**：带容差的业务等价判定，不是几何全等；忽略标注/公差/标题栏，容忍视图数量/摆放差异、微小折弯/缺口差异；支持“等比例相似件”（输出比例 k）。系统只推荐，不自动合并。
- **技术路线**：DXF 矢量化 + 标注剥离 + 视图切分 + 尺度不变几何指纹 + 多视图匈牙利匹配 + 确定性分类；LLM 不参与几何判定。
- **许可**：MIT（代码与文档）；第三方样例数据/参考项目不在 MIT 覆盖范围。

## 功能

| 模块 | 能力 |
|---|---|
| 图纸接入 | DXF 上传/解析、块展开、单位换算、sha256 去重、批量库管理 |
| 标注剥离 | 按图层 + 实体类型剔除尺寸/文字/图框/中心线/隐藏线，仅保留几何 |
| 视图理解 | 连通域视图切分、孔/折弯线归属、伪视图过滤、视图独立归一化（PCA + 尺度不变） |
| 相似判定 | 栅格占用、Hu 矩、拓扑环、孔位布局多视图匹配；A 同件同尺寸 / B 等比相似件（k）/ C 非等比相似件 / D 不同件 |
| 检索与报告 | Top-N 检索、视图配对、HTML 差异报告（叠加高亮、base64 内嵌、可打印） |
| 复核闭环 | 复用 / 改图复用 / 不复用 + 原因，反馈入库、完整审计日志 |
| 平台能力 | JWT 登录（Argon2）、RBAC（admin/engineer/reviewer/viewer）、阈值/权重配置、Prometheus 指标、健康检查 |
| 部署 | Docker Compose 私有化（PostgreSQL + Redis + MinIO + API + Worker + Nginx Web） |

## 技术栈

- **后端**：Python 3.13 · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL 16（本地测试 SQLite）
- **异步**：Redis 7 + Celery（批量任务扩展位）
- **存储**：MinIO（S3 兼容）或本地文件系统
- **算法**：ezdxf · numpy · scipy · shapely · Pillow（独立包 `backend/cad_dedup`，可脱离平台单测）
- **前端**：React 18 · TypeScript · Vite · Ant Design 5 · React Router 6 · TanStack Query · axios
- **可观测**：structlog JSON 日志 · Prometheus `/metrics` · `/healthz` `/readyz`
- **部署**：Docker Compose + Nginx；GitHub Actions CI

## 仓库结构

```
cad-dedup/
├── backend/
│   ├── app/                 # FastAPI 应用（auth/drawings/matches/admin/system）
│   │   ├── core/            # config / db / security / logging / metrics
│   │   ├── api/             # REST API v1
│   │   ├── services/        # 导入、匹配、报告、存储、审计、阈值
│   │   ├── workers/         # Celery app / tasks
│   │   ├── models.py        # SQLAlchemy 模型
│   │   └── schemas.py       # Pydantic DTO
│   ├── cad_dedup/           # 算法库（DXF→视图→指纹→匹配→A/B/C/D）
│   ├── alembic/             # 数据库迁移
│   ├── tests/               # pytest（18 项：API 端到端 + 算法）
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                # React + TS + Ant Design 企业后台
│   ├── src/pages/           # 登录/工作台/图纸库/检索/报告/设置/审计/用户
│   ├── Dockerfile
│   └── nginx.conf
├── docker-compose.yml       # db/redis/minio/minio-init/api/worker/web
├── .env.example
├── Makefile
├── scripts/                 # 数据获取、合成图纸、演示、dev_env、dev.ps1
├── data/                    # 合成数据（第三方样例不入库）
├── docs/                    # 架构/部署/设计/数据源/环境/调研报告
├── .github/workflows/ci.yml
└── README.md / LICENSE
```

## 快速开始（Docker 私有化部署）

前置条件：Docker Desktop（Compose ≥ 2.24）。

```powershell
cd cad-dedup
Copy-Item .env.example .env
# 编辑 .env：至少修改 SECRET_KEY、POSTGRES_PASSWORD、MINIO_ROOT_USER/PASSWORD、
#            S3_ACCESS_KEY/S3_SECRET_KEY（与 MinIO root 联动）、ADMIN_PASSWORD
docker compose --env-file .env up -d --build
```

访问：

- Web 控制台：<http://localhost:8080>
- API 文档（Swagger）：<http://localhost:8000/api/docs>
- MinIO 控制台：<http://127.0.0.1:9001>

默认管理员来自 `.env` 的 `ADMIN_USERNAME` / `ADMIN_PASSWORD`（首次启动自动创建，**部署后请立即修改**）。
后端容器启动时自动执行 `alembic upgrade head`。

常用运维命令（见 `Makefile` / `docs/deployment.md`）：

```powershell
make up         # docker compose up -d --build
make ps         # 查看服务状态
make logs       # 跟随日志
make down       # 停止
make test-backend   # 本地运行后端测试
```

## 本地开发（不启动容器）

```powershell
# 后端
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe scripts\dev_env.py     # 注册 backend 路径（替代 pip install -e .）
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
# 默认 APP_ENV=development + SQLite + local 存储；管理账号见 ADMIN_USERNAME/ADMIN_PASSWORD

# 前端（另开终端）
cd frontend
npm install
npm run dev        # http://localhost:5173，/api 代理到 8000
```

环境变量见 `.env.example`（开发可只设 `SECRET_KEY`、`ADMIN_PASSWORD`，数据库自动 fallback SQLite）。
受限沙箱中的 venv/npm 安装 workaround 见 [docs/environment.md](docs/environment.md)。

## 测试与质量

```powershell
# 后端（API 端到端 + 算法回归，共 18 项）
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q

# 前端类型检查/构建
cd frontend
npm run typecheck
npm run build
```

CI：`.github/workflows/ci.yml`（backend pytest / frontend build / compose config 三个 job）。

## API 概要（前缀 `/api/v1`，完整见 `/api/docs`）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/auth/login` | 表单登录，返回 access + refresh token |
| GET | `/auth/me` | 当前用户 |
| POST | `/drawings` | 上传 DXF（multipart）+ 元数据，解析入库 |
| GET | `/drawings`、`/drawings/{id}`、`/drawings/{id}/thumbnail` | 图纸库/详情/缩略图 |
| POST | `/search` | 以一张图纸检索 Top-N |
| GET | `/matches`、`/matches/{id}` | 历史比对/详情 |
| GET | `/matches/{id}/report` | HTML 差异报告（叠加高亮） |
| POST | `/matches/{id}/review` | 人工复核（reused / rework / rejected） |
| GET/PUT | `/settings` | 阈值/权重配置（写权限 admin） |
| GET | `/audit` | 审计日志（admin） |
| GET | `/users`、POST/PATCH/DELETE | 用户与权限（admin） |
| GET | `/healthz` `/readyz` `/metrics` | 健康检查与 Prometheus |

## 文档

- [docs/enterprise-design.md](docs/enterprise-design.md) — 企业级架构/选型/数据模型/API 契约
- [docs/deployment.md](docs/deployment.md) — 私有化部署、备份恢复、排障、安全
- [docs/architecture.md](docs/architecture.md) — 算法流程、指纹与打分公式、阈值与限制
- [docs/api.md](docs/api.md) — API 速查（如未单独维护，以 `/api/docs` 为准）
- [docs/data-sources.md](docs/data-sources.md) — 开源数据/参考项目清单与许可
- [docs/environment.md](docs/environment.md) — 本机开发环境记录
- [docs/research/](docs/research/README.md) — 前期两份 PDF 调研报告
- [docs/feasibility-survey-2026-12.md](docs/feasibility-survey-2026-12.md) — 可行性调研文字版

## 当前状态与路线图

**M1（已交付）**：企业骨架 + JWT/RBAC + DXF 上传解析入库 + 检索/分类 + HTML 差异报告 + 人工复核 + 审计 + 阈值配置 + Docker Compose + React 管理端 + CI。

**M2（下一步）**：批量导入任务、FAISS 规模化、PDF/扫描件分支（pdfplumber/pypdfium2）、报告 PDF 导出、大库性能测试。

**M3**：PDM/PLM 对接、细粒度权限与多组织、审计报表、K8s/高可用、真实图纸 ≥500 对标定与指标验收。

## 数据与许可

- 项目代码与文档：MIT（见 [LICENSE](LICENSE)）。
- 第三方样例数据（`data/samples/`、`data/external/`、`references/`）**未入库**，可通过
  `python scripts/fetch_oss.py` 重新获取；各来源许可见 `docs/data-sources.md` 与
  `references/MANIFEST.json`。无 license 数据仅本地研究使用，不随产品分发。
- 部署依赖注意：MinIO 服务端为 AGPLv3（独立容器、内网自用）、Redis 新版本为 RSALv2/SSPLv1，
  商业分发前请评估；应用代码依赖均为 MIT/BSD/Apache。专利 FTO 需另行评估（如 MISUMI CN120196776A）。
- 企业真实图纸属涉密数据，请勿上传公网；私有化部署保证数据不出厂。

## 联系与贡献

欢迎提交 issue/PR。开发前请阅读 `docs/enterprise-design.md` 与 `docs/deployment.md`；
安全相关问题请勿公开披露敏感信息。
