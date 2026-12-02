# 本机开发环境记录（2026-12-02）

本文件记录该 PoC 在这台 Windows 机器上的实际搭建过程，便于复现。
普通终端一般不需要“沙箱 workaround”；该 workaround 仅用于 DSH 受控沙箱环境。

## 版本

| 组件 | 版本 |
|---|---|
| 操作系统 | Windows（C: 盘，工作目录在 Desktop） |
| Python（系统） | 3.13.15（`C:\Users\21986\AppData\Local\Programs\Python\Python313`） |
| Python（uv 备用） | 3.12.14 |
| venv | `cad-dedup\.venv`（Python 3.13，项目内） |
| ezdxf | 1.4.5 |
| numpy | 2.5.5 |
| scipy | 1.18.1 |
| shapely | 2.2.0 |
| Pillow | 13.0.0 |
| pytest | 9.2.0 |

## 正常安装（推荐）

```powershell
cd cad-dedup
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\dev_env.py
```

`scripts/dev_env.py` 会向 venv 的 site-packages 写入 `cad_dedup_src.pth`，指向 `src/`，
这样无需 `pip install -e .` 即可 `python -m cad_dedup.cli ...`。

## DSH 沙箱中的 workaround（本机实际使用）

沙箱对目录 ACL 有额外限制：`tempfile.mkdtemp()` 创建的 `0o700` 临时目录对创建进程不可访问，
导致 `python -m venv`（ensurepip）和 `pip install -e .` 失败。绕过方式（在项目目录
`cad-dedup` 下执行；`_pyfix/` 与 `.tmp/` 位于其上一级工作区根目录）：

1. 创建不装 pip 的 venv：

   ```powershell
   python -m venv --without-pip .venv
   ```

2. 用系统 pip 把 pip 引导进 venv（需要可写临时目录；这里借 `..\_pyfix\sitecustomize.py`
   把 `tempfile.mkdtemp` 改为不带 mode 的 `os.mkdir`）：

   ```powershell
   $env:PYTHONPATH = "..\_pyfix"
   $env:TEMP = "..\.tmp"; $env:TMP = $env:TEMP
   python -m pip install --no-cache-dir --target .\.venv\Lib\site-packages pip
   ```

3. 之后安装依赖时同样带上 `PYTHONPATH=..\_pyfix`：

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --no-cache-dir ezdxf shapely scipy pytest Pillow
   ```

4. 注册 src 路径：

   ```powershell
   .\.venv\Scripts\python.exe scripts\dev_env.py
   ```

> 说明：`_pyfix/` 与 `.tmp/` 只是本机临时 workaround，不属于项目代码，已加入 `.gitignore`。
> 退出沙箱后可按正常方式重建 venv。

## 已知无害告警

- `Cannot create cache home directory: 'C:\Users\21986\.cache\ezdxf'`：ezdxf 缓存目录在沙箱外，
  无法写入；不影响解析。
- `cannot open font 'C:\WINDOWS\Fonts\mstmc.ttf'`：ezdxf 字体探测告警；不影响 DXF 读写。

## 常用命令

```powershell
# 测试
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider

# 生成合成数据 + 演示
.\.venv\Scripts\python.exe scripts\make_synthetic_drawings.py
.\.venv\Scripts\python.exe scripts\run_demo.py

# CLI
.\.venv\Scripts\python.exe -m cad_dedup.cli inspect data\synthetic
.\.venv\Scripts\python.exe -m cad_dedup.cli search data\synthetic\A_orig.dxf --index-dir data\synthetic --top 5
```
