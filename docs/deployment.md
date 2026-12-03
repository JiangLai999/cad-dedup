# 私有化部署指南（Docker Compose）

> 适用版本：企业版 v2.0（M1，2026-12）
> 架构与选型以 [enterprise-design.md](./enterprise-design.md) 为准；本文覆盖**单机 Docker Compose 私有化部署**的完整操作。
> 定位：企业内部部署（设计 / 工艺 / 报价部门），图纸不出厂；系统只推荐相似件，由人工确认，不自动合并。

---

## 1. 部署架构

`docker compose` 在**单台宿主机**上编排 7 个容器（1 个一次性初始化任务）：

| 服务 | 镜像 | 宿主机端口 | 作用 | 数据卷 |
|---|---|---|---|---|
| `db` | `postgres:16-alpine` | 不发布 | 业务数据库（用户/图纸/比对/审计） | `pgdata` |
| `redis` | `redis:7-alpine` | 不发布 | Celery broker / 缓存 | 无（重启丢队列，任务可重跑） |
| `minio` | `minio/minio:latest` | `9000`（S3 API）、`127.0.0.1:9001`（控制台） | 图纸原件 / 缩略图 / 差异报告对象存储 | `miniodata` |
| `minio-init` | `minio/mc:latest` | 无 | 一次性：等待 MinIO 就绪并创建 bucket（幂等） | 无 |
| `api` | 本地构建 `backend/Dockerfile` | `127.0.0.1:8000`（仅本机） | FastAPI，启动先 `alembic upgrade head` | 无 |
| `worker` | 同 `api` 镜像 | 无 | Celery 异步任务（解析/批量比对/报告） | 无 |
| `web` | 本地构建 `frontend/Dockerfile` | `8080` | Nginx 静态站点，反代 `/api` 到 `api:8000` | 无 |

启动顺序由 `depends_on: condition: service_healthy` 保证：

```
db / redis / minio (healthy)
        └── minio-init（建 bucket）────────┐
                                          ▼
                                api（迁移 + uvicorn，healthz 通过）──► web（8080）
                                worker（Celery，与 api 同镜像）
```

对外只需暴露 **8080**（生产建议再套一层 HTTPS 网关）。`9000`/`8000`/`9001` 便于本机调试，生产可改为仅容器网络或经堡垒机访问。

---

## 2. 前置条件

| 项目 | 要求 |
|---|---|
| 操作系统 | Linux（推荐 Ubuntu 22.04+/Rocky 9+）、Windows 10/11 + WSL2、macOS 13+ |
| CPU / 内存 | 最低 2C/4GB；推荐 **4C/8GB+**（DXF 解析与 Celery 并发吃内存） |
| 磁盘 | 系统 + 镜像 ≥ 20GB，数据盘按图纸量预留（对象存储单独增长） |
| Docker | Docker Engine 24+ / Docker Desktop 4.30+ |
| Docker Compose | **v2.24+**（`docker compose version`；使用到了 `env_file.required` 语法） |
| 网络 | 内网部署；首次构建需要能访问 Docker Hub / PyPI / npm 源；完全离线时需自建镜像与包镜像仓库 |
| 端口 | `8080`（前端）、`9000`/`9001`（MinIO）、`127.0.0.1:8000`（API 调试）未被占用 |
| 权限 | 可运行 Docker 的账号（Linux 需 `docker` 组；Windows 需 Docker Desktop 已启动） |

> 校验 Docker 环境：
>
> ```powershell
> docker --version
> docker compose version     # 需要 v2.24+
> docker info                # 能返回 Server Version 说明 daemon 已启动
> ```

---

## 3. 快速开始

全部命令在仓库根目录 `cad-dedup/` 下执行。

### 3.1 准备环境变量文件

```powershell
# PowerShell
Copy-Item .env.example .env
# bash / WSL
cp .env.example .env
```

> `.env` 含明文密钥，**严禁提交 Git**；仓库根 `.gitignore` 已忽略 `.env` / `.env.*`（保留 `.env.example`），请勿使用 `git add -f` 强行加入；备份目录 `backups/` 仍建议放到仓库外或加入忽略列表，避免图纸/数据库导出物被提交。

### 3.2 生成并修改密钥 / 密码（**必做**）

`sed`/文本编辑器打开 `.env`，逐项替换 `change-me-*` 占位值：

```powershell
# 生成 SECRET_KEY（任选其一）
python -c "import secrets; print(secrets.token_urlsafe(48))"
# 生成数据库/MinIO/管理员随机密码
python -c "import secrets; print(secrets.token_urlsafe(24))"
```

必改项与联动关系：

| 变量 | 说明 | 联动 |
|---|---|---|
| `SECRET_KEY` | JWT 签名密钥，≥32 字节随机串 | 修改后旧 token 全部失效 |
| `POSTGRES_PASSWORD` | 数据库用户密码（建议 URL 安全字符，特殊字符需百分号编码） | **必须同步修改 `DATABASE_URL` 中的密码** |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | MinIO 服务端 root 凭据（user≥3 字符，password≥8 字符） | **必须与 `S3_ACCESS_KEY` / `S3_SECRET_KEY` 保持一致** |
| `ADMIN_PASSWORD` | 初始管理员密码 | 首次启动创建后不再被覆盖，登录后立即改密 |
| `CORS_ORIGINS` | 允许的前端来源 | 生产按实际访问域名/端口修改 |
| `STORAGE_BACKEND` | 生产固定 `minio` | 仅本机开发可改 `local` |

修改完成后做一次配置校验（不启动容器）：

```powershell
docker compose --env-file .env config > $null; if ($LASTEXITCODE -eq 0) { "compose config OK" }
# 或使用 Makefile：make config
```

### 3.3 构建并启动

```powershell
docker compose --env-file .env up -d --build
```

首次启动会：构建 backend/frontend 镜像 → 启动 db/redis/minio → `minio-init` 创建 bucket → api 执行 Alembic 迁移并启动 uvicorn → 健康后启动 web。

### 3.4 检查状态

```powershell
docker compose --env-file .env ps           # 所有服务应为 running/healthy
docker compose --env-file .env logs -f api worker
```

预期：`db`、`redis`、`minio`、`api`、`web` 的 `STATUS` 列显示 `healthy`；`minio-init` 显示 `Exited (0)`（一次性任务正常退出）。

### 3.5 访问系统

| 入口 | 地址 |
|---|---|
| 前端页面 | <http://localhost:8080> |
| 初始管理员 | `.env` 中的 `ADMIN_USERNAME` / `ADMIN_PASSWORD`（默认 `admin` / `change-me-admin`，**首次登录必须改密**） |
| OpenAPI 文档 | <http://127.0.0.1:8000/api/docs>（仅本机） |
| 健康检查 | <http://127.0.0.1:8000/api/v1/healthz>、`/readyz` |
| Prometheus 指标 | <http://127.0.0.1:8000/metrics> |
| MinIO 控制台 | <http://127.0.0.1:9001>（`MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`） |

> 管理员由后端在 api 启动时按 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 自动创建（仅当用户表为空）；也可手动触发：
>
> ```powershell
> docker compose --env-file .env exec -T api python -c "from app.seed import seed_admin; seed_admin()"
> # 或 make seed
> ```

---

## 4. 端口说明

| 端口 | 绑定 | 是否必须 | 说明 |
|---|---|---|---|
| 8080 | `0.0.0.0` | **是** | 前端 Web 入口；生产只对内网开放，公网访问请经 HTTPS 网关 |
| 9000 | `0.0.0.0` | 调试/迁移用 | MinIO S3 API；生产可改为 `127.0.0.1:9000:9000` 或删除映射，仅容器内经 `minio:9000` 访问 |
| 9001 | `127.0.0.1` | 调试用 | MinIO Web 控制台，默认仅本机可访问 |
| 8000 | `127.0.0.1` | 调试用 | FastAPI 直连端口（OpenAPI/健康检查）；正式流量统一走 `web:8080` 的 `/api` 反代 |
| 5432 / 6379 | 不发布 | — | PostgreSQL / Redis 只在 compose 默认网络内可达，最安全 |

修改端口：编辑 `docker-compose.yml` 中对应 `ports:` 映射后 `docker compose up -d`。

---

## 5. 数据持久化与备份 / 恢复

有状态数据只有两个命名卷（`docker volume ls` 可看到 `cad-dedup_pgdata`、`cad-dedup_miniodata`）：

- `pgdata`：PostgreSQL 业务数据（用户、图纸元数据、比对结果、审计日志）
- `miniodata`：MinIO 对象（图纸原件、缩略图、报告）

> `docker compose down` 不会删除数据卷；**只有 `docker compose down -v` 会删除**，生产环境禁止随手加 `-v`。

### 5.1 备份

```powershell
# 1) 数据库逻辑备份（推荐每日/升级前）
$ts = Get-Date -Format "yyyyMMdd-HHmmss"
New-Item -ItemType Directory -Force backups | Out-Null
# 注意：不要用 PowerShell 的 ">" 重定向二进制 dump（会按文本编码损坏文件）；
# 先在容器内生成，再用 docker compose cp 复制到宿主机。
docker compose --env-file .env exec -T db pg_dump -U cad -d cad -Fc -f /tmp/cad-db.dump
docker compose --env-file .env cp db:/tmp/cad-db.dump "backups\cad-db-$ts.dump"
docker compose --env-file .env exec -T db rm -f /tmp/cad-db.dump

# 2) MinIO 对象备份（用 mc 镜像挂载到同一网络做 mirror）
docker compose --env-file .env run --rm --no-deps --entrypoint /bin/sh `
  -v "${PWD}\backups:/backup" minio-init -c `
  'mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" && mc mirror --overwrite local/cad-dedup /backup/minio'
```

说明：

- 数据库用户名/库名默认 `cad/cad`，与 `.env` 的 `POSTGRES_USER` / `POSTGRES_DB` 保持一致；
- MinIO 备份也可直接对 `miniodata` 卷做冷备（停机后 `tar` 卷目录），或接入企业备份系统；
- `backups/` 含图纸与数据库内容，**不要提交 Git**；建议备份文件异地保存并加密，且**定期演练恢复**。

### 5.2 恢复

```powershell
# 1) 恢复数据库（先停 api/worker，避免写入）
docker compose --env-file .env stop api worker
docker compose --env-file .env cp "backups\cad-db-20260101-120000.dump" db:/tmp/cad-db-restore.dump
docker compose --env-file .env exec -T db pg_restore -U cad -d cad --clean --if-exists /tmp/cad-db-restore.dump
docker compose --env-file .env exec -T db rm -f /tmp/cad-db-restore.dump

# 2) 恢复 MinIO 对象
docker compose --env-file .env run --rm --no-deps --entrypoint /bin/sh `
  -v "${PWD}\backups:/backup" minio-init -c `
  'mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" && mc mirror --overwrite /backup/minio local/cad-dedup'

# 3) 重新启动
docker compose --env-file .env start api worker
```

### 5.3 完全迁移到另一台服务器

1. 新机安装 Docker + 部署同一版本代码与 `.env`（保持相同密钥/密码）；
2. `docker compose up -d` 完成首次初始化；
3. 按 5.2 恢复数据库与 MinIO 对象；
4. `docker compose restart api worker`，验证健康检查与页面。

---

## 6. 升级

```powershell
# 0) 务必先备份（见第 5 节）
# 1) 拉取新版本代码 / 镜像
git pull            # 或解压新发布包
# 2) 重新构建并滚动重启
docker compose --env-file .env build --pull
docker compose --env-file .env up -d
# 3) 观察迁移与健康状态
docker compose --env-file .env logs -f api worker
docker compose --env-file .env ps
```

- 数据库迁移由 `api` 容器启动命令 `alembic upgrade head` 自动执行，升级前必须先备份；
- 若 `.env.example` 新增变量，请同步补充到现有 `.env`（`docker compose config` 可帮助发现缺失）；
- 回滚：`git checkout <上一个发布 tag>` → `docker compose up -d --build`；若新版迁移不可逆，需同时恢复数据库备份；
- 建议维护「发布窗口 + 备份 + 验证清单」，生产升级前在测试环境演练。

---

## 7. 日志与故障排查

### 7.1 常用命令

```powershell
docker compose --env-file .env ps                       # 状态 + 健康检查
docker compose --env-file .env logs -f --tail=200 api   # 后端日志
docker compose --env-file .env logs -f worker           # Celery 日志
docker compose --env-file .env logs minio-init          # 初始化任务日志
docker compose --env-file .env exec api alembic current # 当前迁移版本
docker compose --env-file .env exec api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/healthz').status)"
docker stats                                            # 资源占用
```

日志已配置 `json-file` 轮转（单文件 20MB × 5），避免占满磁盘。

### 7.2 常见问题

| 现象 | 可能原因 | 处理 |
|---|---|---|
| `failed to connect to the docker API ... dockerDesktopLinuxEngine` | Docker Desktop / daemon 未启动 | Windows 启动 Docker Desktop；Linux `sudo systemctl start docker` |
| `docker compose config` 报 YAML 语法错误 | 本地编辑导致缩进/制表符混用、中文全角字符 | 用 UTF-8 编辑器检查缩进（只用空格）；`docker compose config` 会指出行号 |
| api 一直 `starting` / 不健康 | ①`DATABASE_URL` 密码与 `POSTGRES_PASSWORD` 不一致 ②迁移失败（含 `backend/alembic/versions/` 尚无迁移脚本、无法建表）③依赖包/镜像构建失败 | `logs api` 看迁移报错；核对 `.env` 联动；`exec db psql -U cad -c "\dt"` 检查表是否创建；确认后端已提供初始 Alembic 迁移 |
| `minio-init` 反复失败 | `MINIO_ROOT_USER/PASSWORD` 与 S3 凭据不一致、bucket 创建失败 | `logs minio-init`；核对两处凭据；修复后 `docker compose up -d minio-init` 重跑（幂等） |
| minio 容器不健康 | 拉到了不含 `mc`/`curl` 的旧镜像，或 9000 端口异常 | 拉取最新镜像；必要时把 healthcheck 改为 `curl -f http://127.0.0.1:9000/minio/health/live`（旧镜像自带 curl） |
| `docker compose pull` 拉取 MinIO 镜像失败 | 镜像仓库访问受限 / 上游镜像仓库调整 | 配置 Docker 镜像代理；或把 compose 中 `minio/minio:latest` 替换为 `quay.io/minio/minio:latest`（`minio/mc` 同理改为 `quay.io/minio/mc`）；离线环境提前 `docker save` 导入镜像 |
| web 容器启动但 8080 打不开 | 端口占用 / nginx 反代目标错误 | `netstat -ano | findstr :8080`（Windows）或 `ss -lntp`；查看 `logs web` |
| 页面能开但接口 502 | api 未 healthy / nginx 反代地址不是 `api:8000` | `logs web`、`logs api`；确认 frontend nginx.conf 中 `proxy_pass http://api:8000` |
| 上传大文件失败 | 超过 `MAX_UPLOAD_MB` 或 nginx `client_max_body_size` 限制 | 调整 `.env` 与 nginx.conf 后重启 web |
| Windows 上 make 报错 | 未安装 GNU make / 在 cmd 而非 Git Bash | 用 `scripts/dev.ps1` 或 Docker Compose 原生命令；或装 Git Bash/WSL 后使用 make |
| 磁盘快速写满 | 日志/备份/对象数据累积 | 检查 `docker system df`；清理旧备份；确认日志轮转生效；`docker image prune` 清理无标签旧镜像（勿动卷） |

### 7.3 重置环境（**危险：会丢数据**）

```powershell
# 仅重建容器（保留数据卷）
docker compose --env-file .env down
docker compose --env-file .env up -d --build

# 彻底清空（含数据库与对象存储）—— 仅在确认备份/测试环境后执行
# docker compose --env-file .env down -v
# docker volume rm cad-dedup_pgdata cad-dedup_miniodata
```

---

## 8. Windows + Docker Desktop 注意事项

1. **daemon 必须先启动**：Windows 上 Docker 使用命名管道 `npipe:////./pipe/dockerDesktopLinuxEngine`，Docker Desktop 未运行时所有 `docker` 命令都会失败（包括 `docker compose build`）。
2. **WSL2 后端**：确认 Docker Desktop 设置为 WSL2 backend；在「Settings → Resources」给足 CPU/内存/磁盘（建议 ≥6GB 内存给 WSL2）。可在 `%UserProfile%\.wslconfig` 限制：
   ```ini
   [wsl2]
   memory=8GB
   processors=4
   ```
3. **项目位置**：不要把项目放在 OneDrive/网络盘同步目录中构建（文件锁与 I/O 慢）；建议放到本地磁盘（如 `C:\cad-dedup`）。
4. **PowerShell 命令**：目录复制用 `Copy-Item .env.example .env`；环境变量临时设置用 `$env:DATABASE_URL="..."`。
5. **`make` 不是 Windows 内置**：安装 Git Bash / MSYS2 / WSL 后使用 GNU make，或直接使用 `docker compose` 命令与 `scripts/dev.ps1`。
6. **`.env` 编码**：保存为 UTF-8（无 BOM 亦可），避免记事本保存成 ANSI 导致中文/特殊字符变量异常；换行使用 LF/CRLF 均可，但 `Makefile` 必须使用 **TAB** 缩进（若 git 在 Windows 上自动转换，可对 Makefile 设置 `git config core.autocrlf false` 或 `.gitattributes`）。
7. **防火墙**：Docker 端口映射默认监听所有网卡。若宿主机有多网卡/公网 IP，请在 Windows 防火墙或云安全组中仅放行内网对 `8080` 的访问，并避免暴露 `9000`/`9001`/`8000`。
8. **文件共享/路径**：Windows 路径大小写不敏感、路径长度限制（260 字符）；项目路径过深可能影响构建，建议短路径。
9. **时间与时区**：容器 `TZ` 由 `.env` 的 `TZ` 控制（默认 `Asia/Shanghai`）；审计日志/报告时间依赖宿主机时钟，确保 NTP 同步。

---

## 9. 安全建议（生产必读）

1. **改掉全部默认值**：`SECRET_KEY`、`POSTGRES_PASSWORD`、`MINIO_ROOT_*`、`ADMIN_PASSWORD` 使用强随机值；`ADMIN_PASSWORD` 首次登录后立即修改。
2. **最小暴露面**：生产只对内网开放 `8080`；删除或改为 `127.0.0.1` 绑定 `9000/9001/8000`；数据库/Redis 不发布端口。
3. **HTTPS 与反代**：建议在 `web` 前再部署一层 Nginx/企业网关做 TLS 终止，统一 `X-Forwarded-*`；uvicorn 已启用 `--proxy-headers`。
4. **MinIO bucket 保持私有**：默认不匿名开放（`minio-init` 未执行 `mc anonymous set download`）；如因特殊演示需要临时公开，用后立即收回并审计。
5. **`.env` 与密钥管理**：`.env` 不得提交 Git、不得出现在构建上下文；生产可用 Docker secrets / 配置中心注入，定期轮换 `SECRET_KEY`（会使已签发 token 失效）。
6. **账号与权限**：按 admin / engineer / reviewer / viewer 最小权限分配；停用离职账号；定期审计 `audit_logs`。
7. **上传与数据**：`MAX_UPLOAD_MB` 限制单文件大小；仅允许受控扩展名（DXF 等），解析失败要可见；客户图纸数据不出厂，备份加密并限制访问。
8. **备份安全**：备份文件包含图纸与账号哈希，视同敏感数据加密存储、异地保存、定期恢复演练。
9. **漏洞与依赖**：定期 `docker compose build --pull` 更新基础镜像；关注依赖 CVE；生产镜像尽量固定 tag（如 `postgres:16.5-alpine`）保证可复现。
10. **主机加固**：限制 Docker socket 访问权限；不要把 `docker.sock` 挂进容器；宿主机单独账号、开启审计。

---

## 10. 许可证与第三方数据说明

- **本项目代码与文档**采用 MIT License（详见根目录 `LICENSE`），Copyright © 2026 MengQi Shi / JiangLai999。
- **服务端依赖许可**（部署时需知悉，非法律意见）：
  - PostgreSQL 16（PostgreSQL License）；
  - Redis 7：7.2 及更早为 BSD-3，**7.4+ 改为 RSALv2/SSPLv1**；企业内部私有化自用一般可接受，若需严格 OSI 许可可评估 Valkey 等替代；
  - MinIO 服务端为 **AGPLv3**：本方案把它作为**独立容器服务、未修改源码**，项目代码通过 S3 协议与其交互；企业内部自用可接受，对外分发镜像/修改 MinIO 时需遵守其许可（可评估 Garage、Ceph RGW 等 S3 兼容替代）；
  - FastAPI / SQLAlchemy / Pydantic / Celery / React / Ant Design / Vite / Nginx 等为 MIT/BSD/Apache-2.0 类许可。
- **数据与样例**：`data/samples/`、`data/external/`、`references/` 下的第三方样例/参考代码**不随仓库分发**（见 `docs/data-sources.md`、`references/MANIFEST.json`），商用前逐一确认原始许可；**客户图纸及其派生数据属于客户资产**，仅可在授权环境内处理。
- **专利/FTO**：相似件检索相关专利风险（如 MISUMI CN120196776A 的图像向量路线）需在商用前另行做 FTO 评估。
- 项目许可为 MIT，但**第三方数据与参考项目不在 MIT 覆盖范围内**。

---

## 附录 A：Makefile 速查（需 GNU make）

```powershell
make help             # 查看所有目标
make config           # 校验 compose 配置
make up / down        # 启动 / 停止（保留数据卷）
make ps / logs        # 状态 / 日志（make logs SERVICE=api）
make build / restart  # 重建 / 重启
make test-backend     # 后端 pytest（需先 pip install -e "backend[dev]"）
make build-frontend   # 前端生产构建（需 Node 20+）
make seed             # 初始化默认管理员（幂等）
```

## 附录 B：环境变量清单（与 `.env.example` 一致）

| 变量 | 必填 | 说明 |
|---|---|---|
| `APP_ENV` | 是 | `production` / `development` |
| `SECRET_KEY` | 是 | JWT 签名密钥（**必改**） |
| `DATABASE_URL` | 是 | 后端数据库连接串（容器内） |
| `REDIS_URL` | 是 | Redis 连接串 |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | 是 | compose 数据库服务凭据（密码与 `DATABASE_URL` 联动） |
| `STORAGE_BACKEND` | 是 | `minio`（生产）/ `local`（开发） |
| `STORAGE_LOCAL_ROOT` | 否 | local 驱动存储目录 |
| `S3_ENDPOINT` / `S3_BUCKET` / `S3_ACCESS_KEY` / `S3_SECRET_KEY` | 是 | MinIO/S3 访问配置（凭据与 `MINIO_ROOT_*` 联动） |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | 是 | MinIO 服务端 root 凭据（供 minio / minio-init 使用） |
| `CORS_ORIGINS` | 是 | 允许的前端来源，逗号分隔 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 是 | 初始管理员（**必改密码**） |
| `JWT_ACCESS_MINUTES` / `JWT_REFRESH_DAYS` | 否 | token 有效期 |
| `MAX_UPLOAD_MB` | 否 | 单文件上传上限 |
| `LOG_LEVEL` | 否 | 日志级别 |
| `TZ` | 否 | 容器时区，默认 `Asia/Shanghai` |

## 附录 C：本地开发（不使用完整 Docker Compose）

仅需前后端调试时：

```powershell
# 环境检查 + 初始化 .env（首次）
pwsh -File scripts/dev.ps1            # Windows PowerShell 5.1 可用 powershell -File
# 启动后端（默认 SQLite + local 存储，无需 Docker）
pwsh -File scripts/dev.ps1 -Backend
# 启动前端（Vite，默认 http://localhost:5173）
pwsh -File scripts/dev.ps1 -Frontend
# 同时启动（各开一个窗口）
pwsh -File scripts/dev.ps1 -All -Install
```

本地后端默认 `APP_ENV=development`、`DATABASE_URL=sqlite:///./cad_dedup_dev.db`、`STORAGE_BACKEND=local`；需要连接 Docker 中的 PostgreSQL/MinIO 时，先启动对应服务并显式设置 `$env:DATABASE_URL` / `$env:S3_*` 等再运行。
