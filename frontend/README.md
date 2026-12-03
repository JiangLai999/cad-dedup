# CAD 图纸查重与零件复用平台 · 前端

企业内部私有化部署的 CAD 2D 图纸查重 / 相似零件复用平台前端，基于 **React 18 + TypeScript + Vite + Ant Design 5**，对接后端 FastAPI 服务（`/api/v1`）。

## 技术栈

| 类别 | 选型 |
|---|---|
| 框架 | React 18 + TypeScript 5 |
| 构建 | Vite 5 |
| UI | Ant Design 5（`zh_CN` locale）+ @ant-design/icons |
| 路由 | React Router 6（history 模式） |
| 数据层 | TanStack Query v5 + axios |
| 日期 | dayjs（中文本地化） |

## 目录结构

```
frontend/
├── src/
│   ├── api/                 # axios 实例与各资源 API 封装
│   ├── auth/                # 登录态、路由守卫、token 存取
│   ├── components/          # 通用组件（状态 Tag、上传弹窗、错误提示）
│   ├── layout/              # AppLayout（Sider 菜单 + Header + Content）
│   ├── pages/               # 各业务页面
│   ├── styles/              # 全局样式
│   ├── utils/               # 格式化、错误提取
│   ├── types.ts             # 与后端 API 对应的类型
│   ├── router.tsx           # 路由表
│   ├── App.tsx              # Provider 组合
│   └── main.tsx             # 应用入口
├── index.html
├── nginx.conf               # 生产 Nginx 配置（SPA fallback + /api 反代）
├── Dockerfile               # 多阶段构建：node:22-alpine -> nginx:alpine
└── vite.config.ts
```

## 环境要求

- Node.js ≥ 18（本项目在 Node 24 下验证）
- npm ≥ 9
- 后端服务默认监听 `http://127.0.0.1:8000`

## 本地开发

```bash
cd cad-dedup/frontend
npm install
npm run dev        # http://localhost:5173
```

开发服务器会把 `/api` 代理到 `http://127.0.0.1:8000`（见 `vite.config.ts`），无需处理 CORS。启动后端后使用管理员账号登录即可。

## 构建与类型检查

```bash
npm run build      # tsc 类型检查 + vite build，产物在 dist/
npm run preview    # 本地预览 dist
npm run typecheck  # 仅类型检查
```

## 环境变量

前端**不依赖任何运行时 / 构建期环境变量**：

- API 前缀固定为 `/api/v1`，开发环境由 `vite.config.ts` 代理 `/api` → `http://127.0.0.1:8000`，生产环境由 `nginx.conf` 反代 `/api/` → `http://api:8000`。
- 如需调整后端地址，请修改上述两处代理配置（保持前端同源请求，避免 CORS 与 token 头问题）。
- 后端自身的环境变量（数据库、JWT、存储等）见 `docs/enterprise-design.md` 第 6 节，后端容器通过 `.env` 注入，与前端无关。

## 生产部署（Docker / Nginx）

```bash
cd cad-dedup/frontend
docker build -t cad-dedup-frontend .
docker run -p 8080:80 --network <compose_network> cad-dedup-frontend
```

- `nginx.conf` 中 `/api/` 反向代理到 `http://api:8000`，需容器网络内存在名为 `api` 的后端服务（与 `docker-compose.yml` 约定一致）。
- `client_max_body_size 200m`，对应 `MAX_UPLOAD_MB=200`。
- SPA history 路由由 `try_files $uri $uri/ /index.html` 兜底，刷新子路由不会 404。

## 页面与权限

| 页面 | 路由 | 角色 |
|---|---|---|
| 登录 | `/login` | 匿名 |
| 工作台 | `/` | 全部登录用户 |
| 图纸库（上传 / 详情 / 删除） | `/drawings`、`/drawings/:id` | 上传 / 删除：admin、engineer |
| 检索 | `/search` | 全部登录用户 |
| 比对报告与人工复核 | `/matches/:id` | 复核提交：admin、engineer、reviewer（viewer 只读） |
| 设置（阈值 / 权重） | `/settings` | admin |
| 审计 | `/audit` | admin |
| 用户管理 | `/users` | admin |

> 前端菜单与按钮按角色隐藏，最终权限以后端 RBAC 校验为准。

## 与后端的接口约定

- 登录：`POST /api/v1/auth/login`，`application/x-www-form-urlencoded`（`username`、`password`），返回 `access_token` / `refresh_token` / `token_type`，token 保存在 localStorage。
- 认证：所有请求自动携带 `Authorization: Bearer <access_token>`；返回 401 时清除 token 并跳转 `/login?redirect=...`。
- 统一分页：`{ items, total, limit, offset }`；统一错误：`{ detail }`。
- 差异报告：`GET /api/v1/matches/{id}/report` 返回 HTML 文本。由于 iframe 无法携带 Authorization 头，前端先用 axios（`responseType: 'text'`）取回 HTML，再通过 `iframe srcDoc` 渲染（报告中的叠加图为 base64 内联，无需额外鉴权资源）。
- 设置：`GET/PUT /api/v1/settings` 返回 `{ thresholds, weights }`。`thresholds` 为 0~1 的分类阈值；`weights` 为嵌套结构 `{ view: {...}, drawing: {...} }`，设置页按 JSON 文本编辑并在前端做结构校验。
- 审计：`GET /api/v1/audit` 仅返回 `actor_id`，前端结合 `GET /api/v1/users` 将操作者映射为姓名/用户名展示。

## 已知限制

1. 未实现 access token 到期前的**静默刷新**（refresh_token 已保存，`/auth/refresh` 预留），token 失效后统一回到登录页。
2. 工作台的「视图总数」基于 `/drawings?limit=200` 返回的最近图纸累加统计，超过 200 张时以提示说明（后端暂无全局视图数接口）。
3. `GET /api/v1/matches/{id}` 暂不返回历史复核结论，报告页无法回显之前的复核记录（提交后可再次提交覆盖，审计日志中有完整记录）。
4. 检索页的「查询图纸」为远程搜索（调用 `/drawings?q=&limit=50`），单次最多展示 50 条匹配项；如需选择更早图纸，请通过图号/标题关键字缩小范围。
5. 报告 iframe 使用 `sandbox="allow-same-origin"`（不放开脚本执行），若后端报告改用依赖 JS 的交互内容，需要调整该属性。
6. 审计日志的操作者姓名依赖用户列表接口；若用户已被删除（当前后端仅停用、不会物理删除）仍可正常显示。
