# CAD 图纸查重 / 相似零件复用 PoC

面向“同件判定”的 2D 图纸几何指纹检索系统。第一阶段（本仓库当前状态）实现
**DXF 优先**的完整链路：

```
DXF → 去标注 → 视图切分 → 归一化(PCA/缩放) → 纸面栅格 + Hu矩 + 拓扑 + 孔位指纹
    → 视图匈牙利匹配 → 综合相似度 S → 尺度估计 k → A/B/C/D 分类 + 复用建议
```

判定口径遵循前期调研结论（见
[可行性调研报告（2026-12）](docs/feasibility-survey-2026-12.md)）：
这不是“几何全等自动判等”，而是**带容差的业务等价判定 + 人工确认**；LLM 不参与几何判定。

## 当前状态（PoC v0.1）

- ✅ DXF 解析：modelspace/paperspace、块展开（INSERT 递归）、`$INSUNITS` 单位换算（mm）
- ✅ 标注剥离：DIM/TEXT/LEADER/HATCH/图框/中心线/隐藏线等按图层+实体类型过滤
- ✅ 视图切分：端点空间哈希 + 连通域 + 孔/折弯线归属 + 碎块过滤
- ✅ 归一化：质心平移、PCA 主轴旋转、包围盒对角线缩放（**尺度不变**，等比相似件天然可匹配）
- ✅ 指纹：96×96 栅格占用网格、7 个 Hu 矩、shapely 多边形化得到的闭合环拓扑、圆孔布局
- ✅ 匹配：视图级匈牙利匹配 + 按面积加权融合 + 尺度比 k 估计与一致性校验
- ✅ 分类：A 同件同尺寸 / B 等比相似件（输出 k）/ C 非等比相似件 / D 不同件
- ✅ 合成多视图数据生成器 + 12 对带标签评测（类别+比例 12/12，k 误差 0.00%）
- ✅ 真实 OSS DXF 样例解析（多视图板件、轴承、带尺寸标注图、编辑前后图对）
- ⏳ 待做：矢量 PDF / 扫描件分支、真实企业图纸阈值校准、镜像件、OCR 尺寸校验、Web/API

## 快速开始

要求 Python ≥ 3.11（本机验证用 3.13.15）。

```powershell
# 1) 虚拟环境 + 依赖
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # 或直接用 .venv\Scripts\python.exe
python -m pip install -r requirements.txt

# 2) 让 `python -m cad_dedup...` 找到 src（等价于 pip install -e . 的轻量替代）
python scripts\dev_env.py

# 3) 拉取开源样例数据与参考项目（可选，约 10MB；已下载会跳过）
python scripts\fetch_oss.py

# 4) 生成合成多视图图纸与标签
python scripts\make_synthetic_drawings.py

# 5) 测试与演示
python -m pytest tests -q -p no:cacheprovider
python scripts\run_demo.py
#   → outputs/demo_results.json, outputs/demo_summary.md

# 6) CLI
python -m cad_dedup.cli inspect data/synthetic
python -m cad_dedup.cli search data/synthetic/A_orig.dxf --index-dir data/synthetic --top 5
```

> 若在受控沙箱里 `python -m venv .venv` 因权限问题失败（ensurepip 临时目录被 ACL 拒绝），
> 按 [docs/environment.md](docs/environment.md) 的步骤用 `--without-pip` + sitecustomize 方式创建；
> 普通本机终端一般不需要。

## 合成数据评测结果（当前）

查询集中每个图纸去重后检索，与 12 对人工定义标签比较：

| 期望类别 | 场景 | 结果 |
|---|---|---|
| A | 标注/视图不同但几何尺寸相同；加微小缺口（可忽略） | A ✅ |
| B | 等比缩放 k=1.25 / 1.1 / 0.909 / 0.8（双向） | B ✅，k 误差 0.00% |
| D | 真正的不同零件（L 形支架 vs 板件） | D ✅ |

类别+比例正确率 **12/12 = 100%**（合成数据，阈值尚未在真实图纸上校准）。
完整明细见 `outputs/demo_summary.md`。

## 项目结构

```
cad-dedup/
├── src/cad_dedup/                # 主程序包
│   ├── ingest/dxf_loader.py      # DXF 解析 / 单位 / 图层分类 / 标注剥离
│   ├── geometry/views.py         # 连通域视图切分
│   ├── geometry/normalize.py     # 质心 / PCA / 尺度归一化
│   ├── fingerprint/descriptors.py# 栅格、Hu 矩、拓扑、孔位指纹
│   ├── match/engine.py           # 视图匹配、融合打分、k 估计、A/B/C/D 分类
│   ├── pipeline.py               # 端到端 pipeline / 目录建索引
│   └── cli.py                    # inspect / search 命令行
├── scripts/
│   ├── fetch_oss.py              # 从 GitHub / HuggingFace 拉取开放样例数据与参考代码
│   ├── make_synthetic_drawings.py# 生成带标签的合成多视图 DXF
│   ├── run_demo.py               # 检索演示 + 标签评测
│   └── dev_env.py                # 在 venv 中注册 src 路径（替代 pip install -e）
├── data/                         # 样例/合成/公开数据（见 data/README.md）
├── references/                   # 开源参考项目（只读参考，见 references/README.md）
├── docs/                         # 架构、数据来源、环境说明
├── tests/                        # pytest（10 项，合成数据全绿）
└── outputs/                      # 演示输出（JSON + Markdown）
```

## 判定分类（业务口径）

| 类别 | 条件 | 输出/复用方式 |
|---|---|---|
| **A 同件同尺寸** | S ≥ 0.93 且 \|k−1\| ≤ 2% | 可直接复用（人工确认） |
| **B 等比相似件** | S ≥ 0.93 且各视图 k 一致（偏差 ≤5%） | 输出 k；按 1/k 缩放候选图改图复用；复核板厚/孔径/折弯半径等标准要素 |
| **C 非等比相似件** | 0.80 ≤ S < 0.93，或 k 不一致 | 输出差异清单，改图复用 |
| **D 不同件** | S < 0.80 | 不复用 |

k 定义为 **候选图尺寸 / 查询图尺寸**（k>1 表示候选图更大）。阈值集中在
`src/cad_dedup/config.py`，均为初始值，需用真实图纸 + 人工标注集校准。

## 数据来源与许可

- 合成图纸：`scripts/make_synthetic_drawings.py` 自动生成，无版权问题。
- 真实 OSS 样例：从 GitHub / HuggingFace 下载，明细与许可见
  [docs/data-sources.md](docs/data-sources.md) 与 `references/MANIFEST.json`。
- **无 license 的仓库仅作本地研究与对照使用，不复制进产品代码**；`references/` 下的代码
  仅供参考，商用前需逐一确认许可。
- 本仓库自身的**代码与文档**采用 [MIT License](LICENSE)（Copyright © 2026 MengQi Shi /
  JiangLai999）；上述第三方数据与参考项目**不在 MIT 覆盖范围内**，各自遵循其原始许可。

## 文档

- [docs/architecture.md](docs/architecture.md)：pipeline、指纹与打分公式、阈值、限制与路线图
- [docs/data-sources.md](docs/data-sources.md)：开源数据/参考项目清单、许可证、用途
- [docs/environment.md](docs/environment.md)：本机环境搭建记录（含沙箱 workaround）
- [docs/research/](docs/research/README.md)：前期两份 PDF 调研报告（技术调研 + 开发研究）
- [data/README.md](data/README.md)：数据目录说明
- [references/README.md](references/README.md)：参考项目说明与使用边界

## 已知限制

1. 视图切分对“图框/表格线画在几何图层”的图纸会产生伪视图（已加薄条过滤，仍需按客户规范预处理）。
2. PCA 主轴存在 180° 歧义（已用 4 个 90° 旋转取最大相似度兜底）；**镜像件尚未单独处理**。
3. 忽略 HIDDEN/CENTER 图层，部分图纸会损失信息；可按项目配置打开。
4. 阈值只在合成数据上调过，真实图纸必须重新校准（见 `CAD图纸查重可行性调研-2026-12.md` §5）。
5. PDF/扫描件分支未实现；OCR 尺寸校验（用于区分“图纸比例”与“零件比例”）未实现。
6. “等比相似件”的工程可复用性仍需人工复核板厚、标准孔、螺纹、折弯半径等不随比例缩放的要素。

## 下一步建议

1. 用 20–50 张真实图纸（DXF/PDF）跑通并校准阈值；建立 ≥500 对 same-size / proportional /
   similar / different 标注集。
2. 增加矢量 PDF 解析与扫描件栅格分支（参考蓝图 `docs/architecture.md`）。
3. 差异高亮/可解释报告、人工复核工作流与审计日志（MVP）。
4. 专利 FTO 检查（如 MISUMI CN120196776A 的图像向量路线），确定差异化实现与许可策略。
