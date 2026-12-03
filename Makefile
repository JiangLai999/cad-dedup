# =============================================================================
# CAD 图纸查重 / 相似零件复用 —— 开发与部署快捷命令
# -----------------------------------------------------------------------------
# 运行环境：Linux / macOS / WSL / Windows Git Bash（需 GNU make + Docker Compose v2.24+）
#   Windows 未安装 make 时：直接使用 docker compose 命令，或运行 scripts/dev.ps1。
#
# 常用流程：
#   make up        # 构建并启动整套服务（db/redis/minio/api/worker/web）
#   make ps        # 查看容器状态
#   make logs      # 跟踪日志（make logs SERVICE=api 只看后端）
#   make down      # 停止并移除容器（保留数据卷 pgdata/miniodata）
# =============================================================================

SHELL := /bin/sh

COMPOSE_FILE := docker-compose.yml
ENV_FILE := .env
COMPOSE := docker compose --env-file $(ENV_FILE) -f $(COMPOSE_FILE)

# 后端测试优先使用项目根 .venv（Windows 为 Scripts/，Linux/macOS 为 bin/），否则用系统 python3
VENV_PY := $(firstword $(wildcard .venv/bin/python .venv/Scripts/python.exe))
PYTHON ?= $(if $(VENV_PY),$(VENV_PY),python3)

.DEFAULT_GOAL := help
.PHONY: help check-env config up down logs ps build restart test-backend build-frontend seed

# -----------------------------------------------------------------------------
# 帮助（默认目标）
# -----------------------------------------------------------------------------
help: ## 显示本帮助
	@echo "CAD 图纸查重 —— 常用命令"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sed 's/:.*## /|/' | awk -F'|' '{printf "  %-18s %s\n", $$1, $$2}'
	@echo ""
	@echo "示例：make config  make up  make logs SERVICE=api  make test-backend"
	@echo "完整私有化部署说明见 docs/deployment.md"

# -----------------------------------------------------------------------------
# 环境检查 / 配置校验
# -----------------------------------------------------------------------------
check-env: ## 检查 .env 是否存在（缺失时提示复制 .env.example）
	@test -f $(ENV_FILE) || ( \
		echo ""; \
		echo "错误：缺少 $(ENV_FILE)"; \
		echo "请先执行：cp .env.example .env"; \
		echo "（PowerShell：Copy-Item .env.example .env）"; \
		echo "然后按注释修改 SECRET_KEY、数据库/MinIO/管理员密码等所有 change-me 占位值。"; \
		echo ""; \
		exit 1 )

config: ## 校验 docker-compose.yml 语法与环境变量解析（不启动服务）
	@if [ -f $(ENV_FILE) ]; then \
		$(COMPOSE) config >/dev/null && echo "OK: docker-compose.yml 配置有效（使用 $(ENV_FILE)）"; \
	else \
		echo "提示：未找到 $(ENV_FILE)，改用 .env.example 做语法校验"; \
		docker compose --env-file .env.example -f $(COMPOSE_FILE) config >/dev/null && echo "OK: docker-compose.yml 配置有效（使用 .env.example）"; \
	fi

# -----------------------------------------------------------------------------
# 服务生命周期
# -----------------------------------------------------------------------------
up: check-env ## 构建镜像并后台启动全部服务
	$(COMPOSE) up -d --build
	@echo ""
	@echo "启动完成："
	@echo "  前端页面   http://localhost:8080"
	@echo "  API 文档   http://127.0.0.1:8000/api/docs"
	@echo "  MinIO 控制台 http://127.0.0.1:9001"
	@echo "  查看状态   docker compose --env-file .env ps"
	@echo "  跟踪日志   make logs"

down: check-env ## 停止并移除容器（保留 pgdata / miniodata 数据卷）
	$(COMPOSE) down

logs: check-env ## 跟踪日志（make logs SERVICE=api 可只看某个服务）
	$(COMPOSE) logs -f --tail=200 $(SERVICE)

ps: check-env ## 查看各服务状态与健康检查结果
	$(COMPOSE) ps

build: check-env ## 重新构建所有镜像
	$(COMPOSE) build

restart: check-env ## 重启所有服务（不重新构建）
	$(COMPOSE) restart

# -----------------------------------------------------------------------------
# 测试与构建
# -----------------------------------------------------------------------------
test-backend: ## 本地运行后端 pytest（需先 pip install -e "backend[dev]"）
	cd backend && "$(PYTHON)" -m pytest tests -q

build-frontend: ## 本地构建前端生产包（frontend/dist，需 Node.js 20+）
	cd frontend && (npm ci --no-audit --no-fund || npm install --no-audit --no-fund) && npm run build

# -----------------------------------------------------------------------------
# 数据初始化
# -----------------------------------------------------------------------------
seed: check-env ## 初始化默认管理员（依赖 api 已启动；用户已存在时幂等跳过）
	$(COMPOSE) exec -T api python -c "from app.seed import seed_admin; seed_admin()"
	@echo "提示：ADMIN_USERNAME / ADMIN_PASSWORD 仅在首次创建时生效；已有用户不会被覆盖。"
