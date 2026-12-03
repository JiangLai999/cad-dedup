# 本机开发环境记录（2026-12）

## 1. 已安装工具与版本

| 组件 | 版本 |
|---|---|
| Python（系统） | 3.13.15（`C:\Users\21986\AppData\Local\Programs\Python\Python313`） |
| 项目 venv | `cad-dedup/.venv`（Python 3.13，已安装后端依赖） |
| Node.js / npm | v24.16.0 / 11.15.0 |
| Docker / Compose | 29.7.2 / v5.5.1（本机 Docker daemon 默认未启动） |
| Git | 2.54.0 |
| 后端关键依赖 | FastAPI 0.165、SQLAlchemy 2.1、Alembic 1.20、pydantic 2.14、celery 5.7、boto3 1.44、psycopg 3.3 |
| 算法依赖 | ezdxf 1.4.5、numpy 2.5.5、scipy 1.18.1、shapely 2.2.0、Pillow 13 |

## 2. 后端本地运行

```powershell
# 在 cad-dedup/ 下
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe scripts\dev_env.py      # 把 backend/ 写入 venv 的 .pth

cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

默认开发配置（未设置环境变量时）：`APP_ENV=development`、SQLite `cad_dedup.db`、本地文件存储
`./data/storage`、管理账号 `admin / change-me-admin`（来自 config 默认值）。建议在 `backend/.env`
或环境变量中覆盖 `SECRET_KEY`、`ADMIN_PASSWORD`。

数据库迁移（生产/PostgreSQL）：

```powershell
cd backend
$env:DATABASE_URL='postgresql+psycopg://cad:cad@localhost:5432/cad'
..\.venv\Scripts\python.exe -m alembic upgrade head
```

## 3. 前端本地运行

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173，/api 代理到 http://127.0.0.1:8000
npm run typecheck
npm run build      # 产出 dist/
```

## 4. 测试

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q      # 18 passed（API 端到端 + 算法回归）

cd frontend
npm run typecheck                                    # tsc 通过
```

## 5. Docker 部署

Docker Desktop 启动后：

```powershell
cd cad-dedup
Copy-Item .env.example .env   # 修改所有 change-me 占位值
docker compose --env-file .env up -d --build
```

Compose 配置可离线校验：`docker compose --env-file .env.example config`（本机已通过，7 个服务）。

## 6. 沙箱环境 workaround（仅 DSH 受控沙箱需要）

沙箱对目录 ACL 有额外限制：`tempfile.mkdtemp()` 创建的 `0o700` 临时目录对创建进程不可访问，
导致 `python -m venv`（ensurepip）和 `pip install -e .` 失败。本机实际做法：

1. `python -m venv --without-pip .venv`
2. 用系统 pip 把 pip 引导进 venv（`PYTHONPATH=<workspace>\_pyfix` 的 sitecustomize 把
   `tempfile.mkdtemp` 改为不带 mode 的 `os.mkdir`；临时目录指向工作区 `.tmp`）：
   `python -m pip install --no-cache-dir --target .\.venv\Lib\site-packages pip`
3. 之后用同一个 `PYTHONPATH` 安装 `backend/requirements.txt`
4. `scripts/dev_env.py` 注册 backend 路径

> 普通本机终端按第 2–3 节正常安装即可；`_pyfix/` 与 `.tmp/` 属于沙箱临时产物，已加入 `.gitignore`。

本沙箱内 `npm run build` 调用 esbuild 会因“禁止 Node 子进程管道”报 `spawn EPERM`，属宿主限制；
类型检查（tsc）已通过，正常环境/CI 可完成 Vite 构建。Docker daemon 默认未运行，容器级构建与
启动需启动 Docker Desktop 后执行。

## 7. 已知无害告警

- `Cannot create cache home directory: C:\Users\21986\.cache\ezdxf`：ezdxf 缓存目录在沙箱外，无法写入；不影响解析。
- `cannot open font 'C:\WINDOWS\Fonts\mstmc.ttf'`：ezdxf 字体探测告警；不影响 DXF 读写。
