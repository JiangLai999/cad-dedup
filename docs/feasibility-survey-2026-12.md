# CAD 图纸查重智能体可行性调研（2026-12 复核）

> 调研对象：以二维机械零件图纸为输入，判定"几何形状一样、标注尺寸不一样、视图不一样、折弯/缺口不一样"但可视为同一零件、可复用的图纸检索与推荐系统。
> 调研日期：2026-12-02；方法：学术论文 / 专利 / 商业产品 / 数据集 / 开源项目 / 国内落地案例公开检索。
> 配套材料：本地已读的两份报告《CAD 图纸查重与相似零件复用-调研报告.pdf》《CAD 图纸查重智能体-开发研究报告.pdf》（全文见 [调研报告-文本.txt](调研报告-文本.txt)、[开发研究报告-文本.txt](开发研究报告-文本.txt)）。
> 2026-12-02 补充：用户确认"标注尺寸不一样"可能指**等比例相似件**（整体按比例 k 缩放），相应判定口径、技术要点与评测类别见 §1.1 与 §5。

---

## 0. 结论（先看这里）

**能做，可行性高；但要把目标定义为"带容差的业务等价判定 + 人工确认"，而不是"几何全等自动判等"。**

1. **技术无根本障碍**：DXF 解析、标注剥离、轮廓提取、形状描述子、拓扑比对、多视图匹配、向量检索都是成熟技术；工程化组合即可，不需要从零发明算法。
2. **用户的四类差异恰好是"可工程化忽略/容忍"的差异**：标注剥离、视图切分+配对、折弯缺口按尺寸阈值过滤、比例/镜像归一化——每一类都有论文、专利或商业产品先例。
3. **真正的难点在数据与验收**：需要企业真实图纸 + "同件/相似/不同件"人工标注集（建议 ≥500 对），否则无法证明 85% 还是 60% 的准确率；阈值必须按企业标准校准。
4. **LLM/多模态大模型不能做判等**：2026 年新基准显示 VLM 判"同一零件"只有 52%–67% 准确率；纯视觉嵌入检索也受视角制约（10k 库 Recall@1 仅 43%–65%）。判定必须用确定性几何算法，LLM 只做解释与交互。
5. **投入可控**：PoC 3–4 周（1 名全栈、2–4 vCPU/8GB、无 GPU）；MVP 2–3 个月；百万级图纸可离线建库 + 增量更新。
6. **商业需求已被验证**：国际（3Dfindit、EXALEAD OnePart）、日本（MISUMI meviy Finder、CADDi Drawer、高志インテック）、国内（工控智脑、中望CAD 相似图形查找）均有产品/落地；但"以 2D 存量图纸为主 + 中文国标 + 钣金折弯容差 + 报价/工艺复用 + 轻量私有化"仍是空档。

---

## 1. 需求拆解：四类"不一样"逐条判定

| 差异类型 | 技术处理 | 可行性 | 关键点 / 风险 |
|---|---|---|---|
| **几何形状一样** | 归一化后轮廓/拓扑直接比对 | ★★★★★ | 前提是矢量来源（DXF/矢量 PDF）；扫描件降级 |
| **标注尺寸不一样** | 按图层名 + 实体类型剥离标注层（DIM/TEXT/LEADER/HATCH/图框），只保留几何图元；标题栏仅用于过滤和人工复核 | ★★★★★（若仅为标注/公差/粗糙度/GD&T 不同） | 若"尺寸数值本身不同"（如 10mm vs 12mm），则属"相似件"而非同件：需保留绝对尺寸、孔径、板厚校验，不能只做尺度归一化，否则会把"缩放件"误判为同件 |
| **视图不一样** | 矢量：连通域切分视图；栅格：YOLO 检测视图框；每视图独立归一化（比例/旋转/平移）后做二分图匈牙利匹配，未匹配视图轻罚 | ★★★★☆（矢量高；扫描件中） | 视图重叠、局部视图、剖视图、视图缺失；这是整个系统最需要工程打磨的模块 |
| **折弯/缺口不一样** | 轮廓 Douglas-Peucker 简化（ε≈包围盒对角线 0.2%–0.5%）+ 最小特征阈值过滤（小于对角线 1%–2% 或 2 倍板厚的缺口/倒角/小凸台忽略）；折弯线作弱特征（权重 ≤0.1），不因数量不同一票否决 | ★★★★☆ | 阈值必须按零件族/客户可配置；被忽略的特征要在差异报告中显式列出"不影响复用，但需确认" |
| **比例/方向/镜像** | 包围盒归一化、PCA 主轴对齐；镜像件单独计算"镜像相似度"并标注"左右对称" | ★★★★★ | 镜像不能与同向相似度混用，否则误判复用方向 |

**输出定义**：相似度分数 + 差异高亮图 + 复用建议 + 忽略项说明；**系统只推荐，不自动合并；最终由人确认并写审计日志。** 这条既是质量红线，也是可验收前提。

### 1.1 按"等比例相似件"修正后的判定口径（2026-12-02）

若"标注尺寸不一样"实际指零件整体按比例 k 缩放（形状一致、尺寸成比例），这是所有相似类型中**最容易判定**的一类：现有路线里的包围盒归一化 + Hu 矩 + 椭圆傅里叶 + 转向函数本身就是尺度不变的，等比缩放件在归一化后几乎完全重合，检索命中率会很高。需要新增的是"尺度估计 + 一致性校验 + 复用建议"三件事：

| 类别 | 判定条件 | 输出 | 复用方式 |
|---|---|---|---|
| **A 同件同尺寸** | 归一化相似度 ≈ 1 且尺度比 k ≈ 1（如 \|k−1\|≤2%，按精度要求定） | 可直接复用候选 | 直接复用原图/原工艺 |
| **B 等比相似件** | 归一化相似度 ≈ 1，且多组测量得到的 k 一致（偏差 ≤3%） | 相似度 + 比例 k + 需复核项清单 | 按 k 缩放改图复用（参数化/缩放式复用） |
| **C 非等比相似件** | 归一化相似度中等（0.75–0.90），或各测量 k 不一致 | 差异清单（哪些特征不按比例） | 改图复用（局部修改） |
| **D 不同件** | 低于阈值（<0.60） | — | 不复用 |

技术要点：
1. **尺度估计**：k 用多组独立测量估计（包围盒对角线、孔间距、轮廓段长、圆半径、折弯线间距等），取中位数并检查一致性；k 一致 → B 类，否则 → C 类。
2. **绝对尺寸校验不可省**：检索阶段用尺度不变特征召回；终判必须回到真实尺寸（按图纸单位/标注/标题栏比例归一），否则"同件"与"等比件"无法区分，也防不住"打印比例 1:2 被误当成 k=2 的相似件"。
3. **"等比"≠"直接可缩放"**：板厚、孔径、折弯半径、标准件（螺纹/轴承/键槽）、公差等级、表面处理、材料规格通常**不随比例缩放**。钣金常见"平面轮廓等比、板厚保持不变"，严格说不是三维等比；系统应在建议里列明"需复核标准要素"，不能自动出图。
4. **业务价值**：等比相似件 = 系列化/参数化零件族的典型形态，识别后可做"模板化复用 + 参数化改型"，比非等比相似件的改图成本更低。

---

## 2. 证据盘点（2026-12 检索）

### 2.1 学术

- **Drawing-Checker（CIRP Design 2026）**：YOLO 视图检测 + CLIP 视图检索 + 多模态 LLM 差异推理，500 个定制测试用例，定位"两张图找差异"而非"判同件"；开源研究原型，README 明确列出局限（视图漏检、LLM 幻觉、跨图布局假设），且未含训练数据与评测代码。→ 可作视图检测/差异高亮的参考实现，不能直接当产品。
  - 论文：https://www.sciencedirect.com/science/article/pii/S2212827126008085 · DOI: 10.1016/j.procir.2026.05.235
  - 代码：https://github.com/Hiram31/Drawing-Checker
- **CLIP 报价检索（IEEE 2025）**：把历史图纸图像用轻量 CLIP 编码进向量库做相似图纸召回，用于报价辅助；人工检索原需至少 2 天。→ 图像级召回可作粗筛，但对视图/比例/标注差异不鲁棒。
  - https://ieeexplore.ieee.org/document/11550027
- **Blueprint2CAD（WACV 2027，2026-11）**：29,925 个 Zero-to-CAD 模型生成的 BlueCAD-30K（含 6 个视角的干净/带标注图纸），冻结编码器在 10,000 模型库中检索：已知视角 Recall@1 最高 65%，未知视角仅 43%；6 个零样本 VLM 判"同一零件"仅 52%–67%。结论：**视角（视图）是瓶颈，纯视觉/大模型判定不可靠**，必须做视图归一化 + 确定性几何比对。
  - https://arxiv.org/abs/2611.02433
- **2D 图纸结构化（Machines, 2026-07）**：7 个专用 YOLO 模型检测正交视图（100%）、几何特征（100%）、尺寸组（99.8%）、尺寸线（99.1%）、文字（93.6%）。→ 栅格图纸的视图检测/标注剥离在受控数据上已可用。
  - https://doi.org/10.3390/machines14070781
- **Springer 2026 综述（Vision foundation models for engineering document intelligence）**：系统盘点图纸理解任务，指出工程图纸理解的数据量远小于工业质检（最大的公开机械图纸标注集不足 500 张）。→ 公开"同件/不同件"标注集仍稀缺，第一阶段必须自建评测集。
  - https://link.springer.com/article/10.1007/s10462-026-11622-6
- **DXF 去重预注册研究（Zenodo 2026-10）**：几何 key 规范化对 DXF 存储级去重收益很小（真实 47 张图纸仅 1.31% 字节为位姿不变匹配候选），是负结果。→ 提醒：**文件级精确去重 ≠ 相似件检索**；目标应放在"检索 + 推荐"而非"字节级合并"。
  - https://zenodo.org/records/23078389
- **钣金折弯相似检索**：Misaki & Aomura 提出基于弯曲工序相似性的钣金件检索（2000/2003，两阶段方法）；专利 US20060106757A1 用折弯模型 + 零件拓扑做相似件搜索。→ "折弯差异可容忍"在 20 年前就有方法学支撑。
  - https://scholar.google.com.mx/citations?view_op=view_citation&hl=en&user=G1qhVBIAAAAJ&citation_for_view=G1qhVBIAAAAJ:KlAtU1dfN6UC

### 2.2 专利（说明赛道已热，需做 FTO）

- **CN120196776A（MISUMI 中国，2025-06 公开）**：去除工程图标注、按视图切子图组、用图像模型生成向量、目标图与候选图混合检索得相似度。→ 与"图像路线 + 视图子图 + 向量检索"高度重叠，做图像路线时要评估规避。
  - https://eureka.patsnap.com/patent/CN120196776A
- **CN121074913A（太原理工大学，2025-12 公开）**：YOLO 检测零件各视角/整体标注框 + OCR 文本特征 + Faiss 多模态检索。
  - https://eureka.patsnap.com/patent/CN121074913A
- **US20060106757A1**：基于折弯模型（bend model）与拓扑特征的相似零件搜索。
  - https://patentimages.storage.googleapis.com/04/c6/bf/6d4a3c269723fa/US20060106757A1.pdf

### 2.3 商业产品 / 落地案例

| 产品/案例 | 能力与信号 |
|---|---|
| **3Dfindit / PARTsolutions（ENTERPRISE）** | 按 3D 模型、手绘草图、照片、图像、属性检索；集成 PLM 与 1000+ 供应商件库，自动查重。https://partsolutions.com/enterprise/ |
| **达索 EXALEAD OnePart** | 企业级"找零件并复用"，覆盖 2D/3D 设计，支持并排/语义/形状对比。https://www.3ds.com/fileadmin/PRODUCTS-SERVICES/EXALEAD/PDF/exalead_onepart_solutionbrief_en.pdf |
| **中望CAD 2026** | 内置【智能-匹配-相似图形查找】，跨文件查找相似图形并插入复用。https://confluence.zwcad.com/pages/viewpage.action?pageId=251724057 |
| **MISUMI meviy Finder** | 2024-08 上线、2025-11-10 起正式提供；AI 解析图纸 + 关键词 + 类似图纸检索的免费图纸搜索系统。https://jp.meviy.misumi-ec.com/info/ja/news/media/53218/ |
| **CADDi Drawer（ヤンマー导入）** | 自动读取尺寸/文字/符号结构化，基于 2D 形状特征判断 3D 相似性并检索类似图纸。https://monoist.itmedia.co.jp/mn/articles/2412/20/news051.html |
| **高志インテック AI 类似图纸检索** | 本地部署/打包软件，按形状检索类似图纸；昭和精工导入后称图纸搜索工时/人工费削减约 4 成（厂商口径）。https://monoist.itmedia.co.jp/mn/articles/2604/14/news011.html |
| **工控智脑（广州工控）** | 22 万张核心零部件图纸校验：约 7% 完全重复、30% 高度相似，数小时完成比对并自动生成相似性报告；对接 SRM/MES，电梯企业落地。https://m.21jingji.com/article/20260903/herald/197054070afe5298c3f2500316b96352_zaker.html |

### 2.4 可用数据集（2026 年明显补强，但仍缺"同件"标注）

- **OmniMech**（2026-08）：251,000+ 张全标注（尺寸/公差）正交视图图纸 + 原生 CAD 模型、多视角渲染、STEP/B-rep；面向 VLM 生成 CAD 的百万级基准；论文称"将发布数据"。https://arxiv.org/abs/2608.05539
- **BlueCAD-30K**（Blueprint2CAD 数据层）：29,925 个模型的六视角图纸/渲染，CC BY 4.0，代码开源。https://github.com/alexvalgui/blueprint2cad
- **MechAtlas**：49,662 组"PDF 图纸 + PNG + STEP + CadQuery"配对样本（真实工业图纸，人工创建，gated，CC BY 4.0）。https://huggingface.co/datasets/XUXU666/MechAtlas
- **jcrzd/engineering-drawings**：1K–10K 张工程图图像（Hugging Face）。https://huggingface.co/datasets/jcrzd/engineering-drawings
- 3D 侧成熟：ABC、Fusion 360 Gallery、DeepCAD、MFCAD、ESB。

→ 这些数据可直接用来做"同件不同图"的合成评测对：同一 CAD 模型 → 不同视图组合/不同标注/不同比例/加折弯缺口扰动；再叠加企业真实图纸做人工标注。

### 2.5 开源/基础库

- 解析：ezdxf（DXF）、pythonocc-core / Open3D（3D）、pdfplumber + poppler（PDF 文本层）、planlens（PDF/DXF 确定性几何提取）。
- 比对：shapely（多边形/闭合修复）、scipy/numpy、OpenCV。
- 检索：FAISS（HNSW/IVF）。
- 参考实现：Drawing-Checker（研究原型，无 license，不能直接商用复制）、tanim409/ai-assisted-engineering-drawing-comparison-system（全栈对比系统参考）。
- 许可证注意：PyMuPDF（AGPL）、Ultralytics YOLOv8（AGPL）、ODA File Converter（专有，免费版有限制）→ 商业闭源需替代或采购授权。

---

## 3. 推荐技术路线（PoC 版）

```
接入层：DXF 优先 → DWG 转 DXF（ODA）→ 矢量 PDF → 扫描件（降级，图像路线）
解析层：flatten INSERT/BLOCK → 按图层/实体类型剥离标注与图框 → 单位兜底 mm → 端点合并（容差 0.01mm）
视图层：连通域切分（矢量）/ YOLO 视图检测（栅格）→ 过滤碎块/表格 → 每视图独立生成子图
归一化：质心平移 → PCA 主轴对齐 → 包围盒对角线缩放 → 镜像判定 → 等弧长重采样 ≤512 点
简化层：Douglas-Peucker（ε≈0.2%–0.5% 对角线）+ 小特征过滤（<1%–2% 对角线或 2×板厚）+ 闭合修复
指纹层：拓扑签名（轮廓数/孔数/孔径分布/槽数/折弯线数，权重 0.35）
        + 形状描述子（Hu 矩 + 椭圆傅里叶 + 转向函数，权重 0.35）
        + 孔位点集（RANSAC + ICP 配准，权重 0.30）
检索层：FAISS 粗排 Top-50 → 多视图匈牙利匹配 + 几何精校验 → 融合分数 0.55·mean + 0.25·max + 0.20·coverage
输出层：相似度 + 差异高亮 + 忽略项清单 + 复用建议；人工确认；audit_log；feedback 驱动阈值季度校准
Agent  ：LLM 只做工具编排、差异解释、图纸问答；禁止直接判等、禁止改分、禁止绕过人工确认
```

**关键参数建议**：阈值 0.90/0.75/0.60；误报率红线 FPR≤2%；单张 DXF 解析+指纹 100–500ms；单查 P95≤1.5s（不含报告渲染）；百万级用 HNSW（M=32, efConstruction=200）；千张导入 ≤10 分钟（4 核）。

**补充工程判断（本报告新增）**：
1. 检索阶段可用尺度归一化提高召回，但"同件同尺寸"终判必须校验绝对尺寸（外轮廓长宽、孔径、板厚）；"等比相似件"则要显式估计并输出比例 k，两者用不同判定分支（见 §1.1）。
2. 图纸将比例（1:1/1:2/2:1）只影响纸面长度，不代表零件尺度差异；必须用标注尺寸或标题栏比例把纸面长度换算为真实尺寸后再计算 k。
3. 对钣金件，若一张图画展开图、另一张画成形图，应先统一到展开态（按折弯线展开）再比对；这是"折弯差异"里最容易被低估的场景，建议二期增强。
4. 等比缩放会破坏标准要素（板厚、标准孔径、螺纹、轴承配合等），系统只给"按 k 缩放改图"建议并列出复核项，最终由工艺/设计人工确认。

---

## 4. 风险与对策

| 风险 | 等级 | 对策 |
|---|---|---|
| 拿不到真实图纸（涉密） | 高 | 先用公开数据集 + 合成"同件不同图"对做 PoC；签 NDA 后本地私有化部署，数据不出厂 |
| 验收口径不清（准不准扯皮） | 高 | 先定义标注规范与指标（Recall@10、同件召回、FPR≤2%），PoC 阶段固化并写进验收 |
| 误判导致错误复用 | 高 | 只推荐不自动合并；高相似也必须人工确认；全链路审计；质量红线 FPR |
| 图层规范混乱/标注无法剥离 | 中 | 图层名 + 实体类型 + 栅格文字检测三级兜底；建立图纸规范评估清单 |
| 视图切分/扫描件质量差 | 中 | 矢量优先；扫描件质量检测 + 自动拒识 + 人工队列；对扫描件单独设阈值 |
| 专利 FTO（如 CN120196776A） | 中 | 商业化前做 FTO 检索；图像向量路线注意规避；核心用确定性几何指纹可降低重叠 |
| DWG 授权 / AGPL 依赖 | 中 | 优先要求 DXF；PyMuPDF/YOLO 商业闭源场景替换为 pdfplumber/poppler、RT-DETR 等宽松许可方案 |
| 2D 通用检索产品竞争（中望内置） | 中 | 差异化：批量图纸库治理 + 折弯容差 + 报价/工艺复用 + 私有化 + 差异报告，而非单文件查找 |

---

## 5. PoC 计划与验收

| 阶段 | 周期 | 交付 | 验收 |
|---|---|---|---|
| W1 解析与标注剥离 | 1 周 | DXF/PDF 解析、图层分类、去标注、单位处理；10–20 张样例可视化 | 样例视图切分正确率 ≥90% |
| W2 视图+归一化+指纹 | 1 周 | 视图切分、PCA/镜像归一化、DP 简化、Hu/EFD/转向函数、孔位提取 | 构造的"同件不同图"对进 Top-3 |
| W3 检索与报告 | 1 周 | FAISS 建库、粗排+精校验、分数融合、差异高亮报告、简单 Web/CLI | Recall@10≥90%（小样本） |
| W4 评测与校准 | 0.5–1 周 | 500 对标注集、指标报告、阈值校准、失败案例分析 | 同件召回≥85%、FPR≤5% |

- **评测集**：企业真实图纸（NDA）+ 公开数据/自身 DXF 合成扰动对（等比缩放改标注、换视图组合、加折弯/缺口、镜像）+ 人工四类标注（same-size / proportional / similar / different；等比对记录真实 k），双人独立标注 + 第三人仲裁（kappa≥0.8）。等比对可用 DXF 简单缩放生成，标注成本低。
- **指标**：Recall@K、Precision@K、同尺寸同件召回率、等比相似件召回率、尺度估计误差（|k̂−k|/k ≤3%）、FPR（红线 2%）、人工复核耗时下降（目标 ≥50%）。
- **资源**：PoC 单人全栈 3–4 周；MVP 8–16 vCPU/32GB；YOLO/CLIP 推理可选 T4。

---

## 6. 结论与建议

1. **值得做，且现在做比 2025 年更容易**：2026 年新增了 OmniMech、BlueCAD-30K、MechAtlas 等图纸-CAD 配对数据，评测集建设成本下降；同时 Blueprint2CAD 等基准证明"纯视觉/大模型判同件"不可靠，确定性几何路线反而更稳。
2. **建议切入场景**：报价复用（最快见 ROI）→ 设计借用 → 工艺/工时复用 → 物料统型。
3. **产品形态**：私有化部署 + "检索/复核/差异报告/审计"工作台；只推荐、不自动合并；LLM 只解释。
4. **先做两件事再谈准确率**：① 收集 20–50 张真实图纸样例（DXF/PDF，含同件不同图画法）；② 用 4 周 PoC 跑通"去标注 → 视图匹配 → 指纹检索 → 差异报告"，用 500 对标注集校准阈值。
5. **竞争定位**：避开 3Dfindit/EXALEAD 的 3D 正面战场，打"2D 存量 + 中文国标 + 钣金折弯容差 + 报价/工艺复用 + 轻量私有化 + 可解释差异报告"。
6. **等比相似件场景比通用相似件更容易落地**：形状匹配本身尺度不变，PoC 阶段即可用合成等比对验证；产品定位可从"图纸查重"扩展到"零件族识别 + 参数化复用建议"。同时注意标准要素不随比例缩放，系统只做建议、不做自动出图。

---

## 7. 参考资料

1. Drawing-Checker, Procedia CIRP 142:127–132, 2026. https://www.sciencedirect.com/science/article/pii/S2212827126008085
2. Hiram31/Drawing-Checker 代码库. https://github.com/Hiram31/Drawing-Checker
3. CLIP-based drawing similarity search, IEEE, 2025. https://ieeexplore.ieee.org/document/11550027
4. Blueprint2CAD / BlueCAD-30K, WACV 2027, arXiv:2611.02433. https://arxiv.org/abs/2611.02433
5. OmniMech, arXiv:2608.05539. https://arxiv.org/abs/2608.05539
6. Deep Learning-Based Automation for Converting 2D Engineering Drawings into 3D Solid Models, Machines 14(7):781, 2026. https://doi.org/10.3390/machines14070781
7. Vision foundation models for engineering document intelligence and manufacturing inspection: a survey, 2026. https://link.springer.com/article/10.1007/s10462-026-11622-6
8. Exact Family Patching versus Geometry-Key Canonicalization for Deduplicating DXF Drawings, Zenodo, 2026. https://zenodo.org/records/23078389
9. 专利 CN120196776A（MISUMI 中国）. https://eureka.patsnap.com/patent/CN120196776A
10. 专利 CN121074913A（太原理工大学）. https://eureka.patsnap.com/patent/CN121074913A
11. 专利 US20060106757A1（折弯模型 + 拓扑相似件搜索）. https://patentimages.storage.googleapis.com/04/c6/bf/6d4a3c269723fa/US20060106757A1.pdf
12. Misaki & Aomura, Searching sheet metal parts based on bending process similarity, 2003. https://scholar.google.com.mx/citations?view_op=view_citation&hl=en&user=G1qhVBIAAAAJ&citation_for_view=G1qhVBIAAAAJ:KlAtU1dfN6UC
13. ENTERPRISE 3Dfindit. https://partsolutions.com/enterprise/
14. EXALEAD OnePart solution brief. https://www.3ds.com/fileadmin/PRODUCTS-SERVICES/EXALEAD/PDF/exalead_onepart_solutionbrief_en.pdf
15. 中望CAD 相似图形查找. https://confluence.zwcad.com/pages/viewpage.action?pageId=251724057
16. MISUMI meviy Finder 正式提供. https://jp.meviy.misumi-ec.com/info/ja/news/media/53218/
17. CADDi Drawer 导入案例（ヤンマーHD）. https://monoist.itmedia.co.jp/mn/articles/2412/20/news051.html
18. 高志インテック AI 类似图纸检索（昭和精工案例）. https://monoist.itmedia.co.jp/mn/articles/2604/14/news011.html
19. 工控智脑 22 万张图纸查重报道. https://m.21jingji.com/article/20260903/herald/197054070afe5298c3f2500316b96352_zaker.html
20. MechAtlas 数据集. https://huggingface.co/datasets/XUXU666/MechAtlas
21. jcrzd/engineering-drawings 数据集. https://huggingface.co/datasets/jcrzd/engineering-drawings
22. BlueCAD-30K 代码仓库. https://github.com/alexvalgui/blueprint2cad

---

## 8. PoC 落地进展（2026-12-02）

按"所有项目在本机实现、缺的数据与结构从 GitHub/开源站点获取"的要求，已在
[cad-dedup/](cad-dedup/README.md) 完成可运行的 PoC v0.1：

- **代码**：DXF 解析/单位换算/标注剥离、连通域视图切分、PCA+尺度归一化、
  栅格占用+Hu 矩+拓扑环+孔位指纹、视图匈牙利匹配+面积加权融合、尺度 k 估计、A/B/C/D 分类、
  CLI（inspect/search）与 pytest（10 项全绿）。
- **数据**：从 GitHub/Hugging Face 下载真实 DXF 样例 6 个（安装板、阶梯轴承、Agent-CAD 板件、
  LibreCAD 标注样例等）与参考项目 6 个；另用 ezdxf 生成 7 张合成多视图图纸 + 12 对标签。
  来源与许可见 [cad-dedup/docs/data-sources.md](cad-dedup/docs/data-sources.md) 与
  [cad-dedup/references/MANIFEST.json](cad-dedup/references/MANIFEST.json)。
- **评测**：合成集 12 对标签（A 同件/微小缺口、B 等比 k=0.8–1.25 双向、D 不同零件）
  类别+比例 **12/12 正确，k 估计误差 0.00%**；真实图纸样例可解析（含英寸单位图）。
- **验证**：`python -m pytest tests -q` → 10 passed；`python scripts/run_demo.py` →
  `outputs/demo_summary.md`。
- **新增发现**：
  1. 等比相似件确实最容易判（归一化后几乎重合），合成数据 k 误差为 0；
  2. 真实图纸的主要脏数据是"图框/表格线画在几何层"形成伪视图，需按客户规范预处理；
  3. Hugging Face 的 `jcrzd/engineering-drawings` 子集恰好是"同几何、仅标题栏/标注不同"的
     成套图纸，可用于后续验证"忽略标注"的鲁棒性；其标题栏 SCALE 是绘制比例文本，不能当 k。
- **待做**：矢量 PDF/扫描件分支、镜像件、真实图纸阈值校准、差异高亮报告与 Web 复核台；
  商用前需做专利 FTO（如 MISUMI CN120196776A）与 AGPL 依赖替换评估。

运行方式与限制详见 [cad-dedup/README.md](cad-dedup/README.md) 与
[cad-dedup/docs/architecture.md](cad-dedup/docs/architecture.md)。
