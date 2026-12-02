# 开源数据与参考项目清单

> 本文件记录 PoC 从 GitHub / Hugging Face 获取的数据与代码、许可证状态和使用边界。
> 所有下载动作由 [scripts/fetch_oss.py](../scripts/fetch_oss.py) 完成，逐文件大小/sha256/许可
> 记录在 [references/MANIFEST.json](../references/MANIFEST.json)。
> 无 license 的项目**仅作本地研究/对照**，不复制进产品代码；商用前需逐一确认许可。

## 1. 真实样例图纸（DXF）

| 仓库 | 许可证 | 下载文件 | 用途 |
|---|---|---|---|
| [haiha-ux/cad-sample-tests](https://github.com/haiha-ux/cad-sample-tests) | 未声明（仅本地测试） | `data/samples/haiha_iso/CST-A-001_mounting_plate.dxf`（ISO 安装板，含主视图+侧视图+图框表格）、`CST-C-001_step_bearing.dxf`（阶梯轴承，英制单位） | 真实多视图 DXF 解析/单位换算/标注剥离冒烟测试 |
| [Jane-o-O-o-O/Agent-CAD](https://github.com/Jane-o-O-o-O/Agent-CAD) | MIT | `data/samples/agentcad/mounting-plate-8.dxf`、`drawing_baseline.dxf`、`drawing_edited.dxf` | 真实零件图 + “同一图纸编辑前后”对照（本系统给出 C 相似件，符合预期） |
| [librecad/LibreCAD](https://github.com/librecad/LibreCAD) | GPL-2.0（本地测试） | `data/samples/librecad/dim_sample.dxf`（20 个 DIMENSION 实体） | 验证“标注全部剥离后仍可出指纹” |

> 观察：真实图纸常把图框/表格线画在 `OUTLINE`/`VISIBLE` 几何层，视图切分会产生伪视图；
> PoC 增加了“细长、无孔、≤6 段”的伪视图过滤，但仍建议按客户图层规范做预处理。

## 2. 公开图纸图像数据集（Hugging Face）

[jcrzd/engineering-drawings](https://huggingface.co/datasets/jcrzd/engineering-drawings)
（约 1.07GB，1K–10K 张 JPG，dataset card **未声明 license**）

本仓库只下载了 `Part10_*` 的 16 张子集到 `data/external/hf_engineering_drawings/`（评测本地用，不再分发）。

**重要发现**：该数据集的 `Part10_D01_* / M01_* / S01_* / T01_* / DB01_* / PERFECT_*`
是**同一零件、同一组视图、像素级几乎相同的图纸**，仅标题栏/标注不同，例如：

| 文件 | 标题 | 材料 | 比例 | 表面粗糙度 | 公差 |
|---|---|---|---|---|---|
| Part10_PERFECT_1 | PUMP SHAFT SUPPORT | ALLOY STEEL 4140 | 1:50 | 3.2 | ±0.05 |
| Part10_D01_1 | VALVE BODY HOUSING | CAST IRON GREY | 1:1000 | 9.6 | ±0.2 |
| Part10_M01_1 | BEARING BRACKET - LEFT | STEEL | 1:5 | 100.0 | ±0.025 |

也就是说，它天然适合用来验证“**几何/视图完全相同、只有标注与标题栏不同**时应判 A（同件）”
这一条；同时提醒：标题栏里的 `SCALE` 是**绘制比例文本**，不能当作零件尺寸比例 k 使用。
后续 PDF/扫描件分支可用它做“标注鲁棒性”评测。

## 3. 公开数据集（后续评测/训练）

| 数据集 | 内容 | 可用性 | 用途 |
|---|---|---|---|
| OmniMech ([arXiv:2608.05539](https://arxiv.org/abs/2608.05539)) | 251k+ 带尺寸/公差的正交视图 + CAD/STEP/B-rep/多视角渲染 | 论文称将发布 | 未来大规模评测/训练 |
| BlueCAD-30K ([Blueprint2CAD](https://arxiv.org/abs/2611.02433), [代码](https://github.com/alexvalgui/blueprint2cad)) | 29,925 个 Zero-to-CAD 模型 × 6 视角干净/标注图纸 | CC BY 4.0（数据层），代码仓库无 license | 多视图/视角评测；“视角是瓶颈”结论来源 |
| MechAtlas ([HF](https://huggingface.co/datasets/XUXU666/MechAtlas)) | 49,662 组 PDF 图纸 + PNG + STEP + CadQuery | gated（需申请），CC BY 4.0 | 图纸-CAD 配对，后期 3D 增强 |
| ABC / Fusion360 Gallery / DeepCAD / MFCAD / ESB | 3D B-rep / CAD 序列 | 公开 | 二期 3D 相似检索 |

## 4. 参考实现（只读参考，不复制）

| 项目 | 许可证 | 参考点 |
|---|---|---|
| [Hiram31/Drawing-Checker](https://github.com/Hiram31/Drawing-Checker) | 未声明 | YOLO 视图检测 + CLIP 视图匹配 + 多模态 LLM 差异报告的研究原型及其限制（视图漏检、LLM 幻觉）；`references/drawing-checker/` |
| [tanim409/ai-assisted-engineering-drawing-comparison-system](https://github.com/tanim409/ai-assisted-engineering-drawing-comparison-system) | 未声明 | 全栈图纸对比系统结构：`backend/services/{comparison_engine,page_matcher,align,diff,classify,pdf_pages}.py`；`references/tanim409/` |
| [alexvalgui/blueprint2cad](https://github.com/alexvalgui/blueprint2cad) | 未声明 | 多视图渲染/特征提取/基准评测代码（HLR 渲染、viewpoint breakdown）；`references/blueprint2cad/` |
| [Anson2251/cad-drawing-to-model-skill](https://github.com/Anson2251/cad-drawing-to-model-skill) | MIT | 多视图 DWG/DXF/图片 → 3D 的 skill 结构、DXF 渲染/导出脚本；`references/cad-drawing-to-model/` |
| [capwitf/mechanical-cad-skills](https://github.com/capwitf/mechanical-cad-skills) | MIT | 机械 CAD 检查/区域对比/参考匹配的 skill 组织方式；`references/mechanical-cad-skills/` |
| [oliver104207-cmyk/cad-drawing-audit](https://github.com/oliver104207-cmyk/cad-drawing-audit) | MIT | DWG/DXF 图纸审计流程与已知失败模式；`references/cad-drawing-audit/` |

## 5. 算法与标准参考

- Hu 矩（7 个不变矩）：经典形状描述子，旋转/尺度/平移不变。
- 椭圆傅里叶描述子（EFD）、转向函数：轮廓级形状描述（后续增强）。
- Douglas-Peucker 轮廓简化、shapely 闭合修复：吸收折弯/缺口差异。
- 匈牙利算法（`scipy.optimize.linear_sum_assignment`）：多视图配对。
- 图纸标题栏比例与标注尺寸的换算：见 `docs/architecture.md` §4。

## 6. 使用边界

1. 无 license 的仓库（Drawing-Checker、tanim409、blueprint2cad、haiha-ux、jcrzd 数据集）：
   仅本地研究/评测，不再分发，不进入产品。
2. LibreCAD 样例为 GPL-2.0，仅本地测试。
3. 商用前需完成：依赖许可证审计（PyMuPDF AGPL、Ultralytics YOLO AGPL 等替换）、
   专利 FTO（如 MISUMI CN120196776A、太原理工 CN121074913A）。
4. 所有下载 URL、大小、sha256 以 `references/MANIFEST.json` 为准，可重复执行
   `python scripts/fetch_oss.py` 校验/补齐。
