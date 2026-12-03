#Requires -Version 5.1
<#
.SYNOPSIS
    CAD 图纸查重 / 相似零件复用 —— 本地开发辅助脚本（Windows PowerShell 5.1+ / PowerShell 7）

.DESCRIPTION
    1) 检查 Python / Node.js / npm / Docker / Docker Compose 版本；
    2) 首次运行时把 .env.example 复制为 .env（已存在则不动）；
    3) 按参数启动本地后端（uvicorn，默认 SQLite + local 存储）或前端（Vite dev server）。
       完整私有化部署（PostgreSQL + Redis + MinIO + Nginx）请使用 Docker Compose：
       docker compose --env-file .env up -d --build（或 make up）。

.PARAMETER Backend
    仅启动后端：http://127.0.0.1:8000/api/docs（前台运行，Ctrl+C 停止）

.PARAMETER Frontend
    仅启动前端：http://localhost:5173（前台运行，Ctrl+C 停止）

.PARAMETER All
    后端与前端各开一个新的 PowerShell 窗口同时启动（关闭对应窗口即停止服务）

.PARAMETER Install
    启动前自动安装依赖：
      backend : python -m pip install -e "backend[dev]"
      frontend: npm install

.PARAMETER SkipChecks
    跳过版本检查与 .env 初始化

.EXAMPLE
    powershell -File scripts/dev.ps1
    只做环境检查 + 初始化 .env，并打印使用说明。

.EXAMPLE
    powershell -File scripts/dev.ps1 -Backend
    启动本地后端（SQLite + local 存储，无需 Docker）。

.EXAMPLE
    powershell -File scripts/dev.ps1 -All -Install
    安装依赖后，两个新窗口分别启动前后端。
#>
[CmdletBinding()]
param(
    [switch]$Backend,
    [switch]$Frontend,
    [switch]$All,
    [switch]$Install,
    [switch]$SkipChecks
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------------------
# 路径与输出辅助
# ---------------------------------------------------------------------------
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'
$EnvFile = Join-Path $Root '.env'
$EnvExample = Join-Path $Root '.env.example'

function Write-Section([string]$Text) {
    Write-Host ''
    Write-Host "== $Text ==" -ForegroundColor Cyan
}

function Write-Info([string]$Text) { Write-Host "[info]  $Text" -ForegroundColor Gray }
function Write-Ok([string]$Text) { Write-Host "[ok]    $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "[warn]  $Text" -ForegroundColor Yellow }
function Write-Err([string]$Text) { Write-Host "[error] $Text" -ForegroundColor Red }

function Invoke-Capture {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$ArgumentList = @()
    )
    $savedEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $FilePath @ArgumentList 2>&1
        $text = ($out | ForEach-Object { "$_" }) -join "`n"
        return [pscustomobject]@{
            ExitCode = $LASTEXITCODE
            Output   = $text.Trim()
        }
    }
    catch {
        return [pscustomobject]@{
            ExitCode = -1
            Output   = $_.Exception.Message
        }
    }
    finally {
        $ErrorActionPreference = $savedEap
    }
}

function Get-VersionFromText {
    param([string]$Text)
    if ($Text -and $Text -match '(\d+)\.(\d+)(?:\.(\d+))?') {
        $patch = if ($Matches[3]) { $Matches[3] } else { '0' }
        return [version]("$($Matches[1]).$($Matches[2]).$patch")
    }
    return $null
}

function Get-CommandPath {
    param([string[]]$Candidates)
    foreach ($candidate in $Candidates) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    return $null
}

# ---------------------------------------------------------------------------
# 版本检查
# ---------------------------------------------------------------------------
function Invoke-EnvironmentChecks {
    Write-Section '环境检查'
    $failures = New-Object System.Collections.Generic.List[string]
    $needPython = $Backend -or $All -or (-not ($Backend -or $Frontend -or $All))
    $needNode = $Frontend -or $All -or (-not ($Backend -or $Frontend -or $All))

    # ---- Python ----
    $python = Get-CommandPath @('python', 'python3')
    if (-not $python) {
        $msg = '未找到 python（需 3.11+，后端运行必需）'
        if ($needPython) { Write-Err $msg; $failures.Add($msg) } else { Write-Warn $msg }
    }
    else {
        $py = Invoke-Capture -FilePath $python -ArgumentList @('--version')
        $pyVersion = Get-VersionFromText $py.Output
        if ($pyVersion) {
            Write-Host ("[ok]    Python {0}  ({1})" -f $pyVersion, $python) -ForegroundColor Green
            if ($pyVersion -lt [version]'3.11') {
                $msg = "Python 版本过低（$pyVersion），企业版要求 3.11+（建议 3.13）"
                if ($needPython) { Write-Err $msg; $failures.Add($msg) } else { Write-Warn $msg }
            }
        }
        else {
            Write-Warn "无法解析 python 版本：$($py.Output)"
        }
    }

    # ---- Node.js / npm ----
    $node = Get-CommandPath @('node')
    if (-not $node) {
        $msg = '未找到 node（需 20+，前端运行/构建必需）'
        if ($needNode) { Write-Err $msg; $failures.Add($msg) } else { Write-Warn $msg }
    }
    else {
        $nodeResult = Invoke-Capture -FilePath $node -ArgumentList @('--version')
        $nodeVersion = Get-VersionFromText $nodeResult.Output
        if ($nodeVersion) {
            Write-Host ("[ok]    Node.js {0}  ({1})" -f $nodeVersion, $node) -ForegroundColor Green
            if ($nodeVersion -lt [version]'20.0.0') {
                $msg = "Node.js 版本过低（$nodeVersion），建议 20+（CI 使用 22）"
                if ($needNode) { Write-Err $msg; $failures.Add($msg) } else { Write-Warn $msg }
            }
        }
    }

    $npm = Get-CommandPath @('npm.cmd', 'npm')
    if (-not $npm) {
        Write-Warn '未找到 npm（前端依赖安装/启动需要）'
    }
    else {
        $npmResult = Invoke-Capture -FilePath $npm -ArgumentList @('--version')
        Write-Host ("[ok]    npm {0}" -f $npmResult.Output) -ForegroundColor Green
    }

    # ---- Docker / Compose ----
    $docker = Get-CommandPath @('docker')
    if (-not $docker) {
        Write-Warn '未找到 docker（仅本地前后端开发可忽略；完整私有化部署需要 Docker Desktop）'
    }
    else {
        $dockerResult = Invoke-Capture -FilePath $docker -ArgumentList @('--version')
        Write-Host ("[ok]    {0}" -f $dockerResult.Output) -ForegroundColor Green

        $composeResult = Invoke-Capture -FilePath $docker -ArgumentList @('compose', 'version')
        if ($composeResult.ExitCode -eq 0) {
            Write-Host ("[ok]    {0}" -f $composeResult.Output) -ForegroundColor Green
            $composeVersion = Get-VersionFromText $composeResult.Output
            if ($composeVersion -and $composeVersion -lt [version]'2.24.0') {
                Write-Warn 'Docker Compose 版本低于 v2.24（env_file.required 需 v2.24+），建议升级 Docker Desktop'
            }
        }
        else {
            Write-Warn 'docker compose 不可用，请安装/升级 Docker Compose v2.24+'
        }

        # daemon 是否运行（未运行不影响本脚本的本地开发模式）
        $info = Invoke-Capture -FilePath $docker -ArgumentList @('info', '--format', '{{.ServerVersion}}')
        if ($info.ExitCode -eq 0) {
            Write-Ok "Docker daemon 已运行（server $($info.Output)）"
        }
        else {
            Write-Warn 'Docker daemon 未运行：本地前后端开发不受影响；需要完整部署时请先启动 Docker Desktop 再执行 make up / docker compose up'
        }
    }

    return $failures
}

# ---------------------------------------------------------------------------
# .env 初始化
# ---------------------------------------------------------------------------
function Initialize-EnvFile {
    if (Test-Path $EnvFile) {
        Write-Ok ".env 已存在（$EnvFile）"
        return
    }
    if (-not (Test-Path $EnvExample)) {
        Write-Warn '.env.example 不存在，跳过 .env 初始化'
        return
    }
    Copy-Item -Path $EnvExample -Destination $EnvFile
    Write-Warn '已复制 .env.example -> .env，请先按注释修改 SECRET_KEY、数据库/MinIO/管理员密码等 change-me 占位值！'
}

# ---------------------------------------------------------------------------
# 启动后端（本地 uvicorn）
# ---------------------------------------------------------------------------
function Get-PythonPath {
    $venvPython = Join-Path $Root '.venv\Scripts\python.exe'
    if (Test-Path $venvPython) { return $venvPython }
    $venvPythonPosix = Join-Path $Root '.venv/bin/python'
    if (Test-Path $venvPythonPosix) { return $venvPythonPosix }
    return Get-CommandPath @('python', 'python3')
}

function Test-BackendImportable {
    param([string]$PythonPath)
    if (-not $PythonPath) { return $false }
    $probe = Invoke-Capture -FilePath $PythonPath -ArgumentList @(
        '-c', 'import fastapi, uvicorn, sqlalchemy, pydantic_settings'
    )
    return ($probe.ExitCode -eq 0)
}

function Set-LocalBackendEnvironment {
    # 本地直跑默认用 SQLite + local 存储，不依赖 Docker；如已显式设置则尊重已有值。
    if (-not $env:APP_ENV) { $env:APP_ENV = 'development' }
    if (-not $env:DATABASE_URL) { $env:DATABASE_URL = 'sqlite:///./cad_dedup_dev.db' }
    if (-not $env:STORAGE_BACKEND) { $env:STORAGE_BACKEND = 'local' }
    if (-not $env:STORAGE_LOCAL_ROOT) { $env:STORAGE_LOCAL_ROOT = (Join-Path $Root 'data\storage') }
    # 说明：需要连接 Docker 里的 PostgreSQL/MinIO 时，请在运行前显式设置
    #   $env:DATABASE_URL / $env:REDIS_URL / $env:STORAGE_BACKEND / $env:S3_*（见 docs/deployment.md）
}

function Start-LocalBackend {
    param([switch]$InNewWindow)

    if (-not (Test-Path (Join-Path $BackendDir 'app\main.py'))) {
        throw "未找到 backend/app/main.py（后端代码尚未合入），无法启动后端"
    }
    $python = Get-PythonPath
    if (-not $python) { throw '未找到 Python，请安装 Python 3.11+ 后重试' }

    if ($Install) {
        Write-Info '安装后端依赖：python -m pip install -e "backend[dev]"'
        Push-Location $Root
        try {
            & $python -m pip install -e 'backend[dev]'
            if ($LASTEXITCODE -ne 0) { throw '后端依赖安装失败' }
        }
        finally { Pop-Location }
    }
    elseif (-not (Test-BackendImportable -PythonPath $python)) {
        Write-Warn '后端依赖未安装或不完整，可重新运行：powershell -File scripts/dev.ps1 -Backend -Install'
        Write-Warn '或手动执行：python -m pip install -e "backend[dev]"'
    }

    Set-LocalBackendEnvironment
    $uvicornArgs = @('-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000')

    Write-Section '启动后端'
    Write-Info '模式：本地 uvicorn（SQLite 数据库、local 对象存储，工作目录 backend/）'
    Write-Info 'API 文档：http://127.0.0.1:8000/api/docs'
    Write-Info '健康检查：http://127.0.0.1:8000/api/v1/healthz'
    Write-Info '停止：Ctrl+C'

    if ($InNewWindow) {
        Start-InNewWindow -WorkingDirectory $BackendDir `
            -CommandText "& '$python' $($uvicornArgs -join ' ')"
        return
    }

    Push-Location $BackendDir
    try {
        & $python @uvicornArgs
        if ($LASTEXITCODE -ne 0) {
            throw "本地后端进程退出（exit code $LASTEXITCODE），请检查上方报错或先执行 -Install 安装依赖"
        }
    }
    finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# 启动前端（Vite dev server）
# ---------------------------------------------------------------------------
function Get-NpmPath {
    return Get-CommandPath @('npm.cmd', 'npm')
}

function Start-LocalFrontend {
    param([switch]$InNewWindow)

    if (-not (Test-Path (Join-Path $FrontendDir 'package.json'))) {
        throw "未找到 frontend/package.json（前端代码尚未合入），无法启动前端"
    }
    $npm = Get-NpmPath
    if (-not $npm) { throw '未找到 npm，请安装 Node.js 20+ 后重试' }

    $nodeModules = Join-Path $FrontendDir 'node_modules'
    if ($Install -or -not (Test-Path $nodeModules)) {
        Write-Info '安装前端依赖：npm install'
        Push-Location $FrontendDir
        try {
            & $npm install --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) { throw '前端依赖安装失败' }
        }
        finally { Pop-Location }
    }

    Write-Section '启动前端'
    Write-Info '模式：Vite dev server（默认 http://localhost:5173，以终端输出为准）'
    Write-Info '后端需同时运行在 http://127.0.0.1:8000（可另开终端执行 -Backend）'
    Write-Info '停止：Ctrl+C'

    if ($InNewWindow) {
        Start-InNewWindow -WorkingDirectory $FrontendDir -CommandText "& '$npm' run dev"
        return
    }

    Push-Location $FrontendDir
    try {
        & $npm run dev
        if ($LASTEXITCODE -ne 0) {
            throw "前端 dev server 退出（exit code $LASTEXITCODE），请检查上方报错或先执行 -Install 安装依赖"
        }
    }
    finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# 在独立的 PowerShell 窗口中运行命令（-All 模式使用）
# ---------------------------------------------------------------------------
function Start-InNewWindow {
    param(
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$CommandText
    )
    $shellExe = (Get-Process -Id $PID).Path
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($CommandText))
    Start-Process -FilePath $shellExe `
        -WorkingDirectory $WorkingDirectory `
        -ArgumentList @('-NoExit', '-EncodedCommand', $encoded) | Out-Null
}

# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
try {
    Set-Location $Root

    if (-not $SkipChecks) {
        $failures = @(Invoke-EnvironmentChecks)
        Initialize-EnvFile
        if ($failures.Count -gt 0) {
            Write-Err ''
            Write-Err '环境检查未通过，请先解决上面的问题：'
            foreach ($failure in $failures) { Write-Err "  - $failure" }
            exit 1
        }
    }

    if ($All) {
        Write-Section '同时启动前后端（各开一个新窗口）'
        Start-LocalBackend -InNewWindow
        Start-LocalFrontend -InNewWindow
        Write-Ok ''
        Write-Ok '已在新窗口启动：'
        Write-Host '  后端 API 文档  http://127.0.0.1:8000/api/docs'
        Write-Host '  后端健康检查  http://127.0.0.1:8000/api/v1/healthz'
        Write-Host '  前端页面      http://localhost:5173'
        Write-Host ''
        Write-Host '关闭对应 PowerShell 窗口即可停止服务。'
        Write-Host '完整私有化部署（PostgreSQL/Redis/MinIO/Nginx）：docker compose --env-file .env up -d --build'
        exit 0
    }

    if ($Backend) {
        Start-LocalBackend
        exit 0
    }

    if ($Frontend) {
        Start-LocalFrontend
        exit 0
    }

    # 无参数：打印使用说明
    Write-Section '使用说明'
    Write-Host '  powershell -File scripts/dev.ps1 -Backend            仅启动本地后端（uvicorn + SQLite + local 存储）'
    Write-Host '  powershell -File scripts/dev.ps1 -Frontend           仅启动本地前端（Vite dev server）'
    Write-Host '  powershell -File scripts/dev.ps1 -All                前后端各开一个新窗口同时启动'
    Write-Host '  powershell -File scripts/dev.ps1 -All -Install       先安装依赖再同时启动'
    Write-Host '  powershell -File scripts/dev.ps1 -SkipChecks ...     跳过版本检查与 .env 初始化'
    Write-Host ''
    Write-Host '本地开发 URL：'
    Write-Host '  后端 API 文档  http://127.0.0.1:8000/api/docs'
    Write-Host '  前端页面      http://localhost:5173（Vite 默认端口）'
    Write-Host ''
    Write-Host '完整私有化部署（db/redis/minio/api/worker/web）：'
    Write-Host '  1) Copy-Item .env.example .env 并修改密钥/密码'
    Write-Host '  2) docker compose --env-file .env up -d --build'
    Write-Host '  3) 访问 http://localhost:8080（详见 docs/deployment.md）'
}
catch {
    Write-Err $_.Exception.Message
    exit 1
}
