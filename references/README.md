# references/ 参考项目说明

本目录存放从 GitHub 下载的**参考实现**，仅用于学习结构/算法思路，**不直接复制进产品代码**。
每个文件的来源 URL、大小、sha256、许可证备注记录在 `MANIFEST.json`。

## 目录

| 目录 | 上游 | 许可证 | 参考价值 |
|---|---|---|---|
| `drawing-checker/` | [Hiram31/Drawing-Checker](https://github.com/Hiram31/Drawing-Checker) | 未声明 | YOLO 视图检测 + CLIP 视图匹配 + 多模态 LLM 差异报告；重点看 pipeline 结构、视图匹配逻辑与 README 中列出的限制 |
| `tanim409/` | [tanim409/ai-assisted-engineering-drawing-comparison-system](https://github.com/tanim409/ai-assisted-engineering-drawing-comparison-system) | 未声明 | 全栈图纸对比系统结构：对比引擎、页匹配、对齐、差异、分类、PDF 处理、API 路由 |
| `blueprint2cad/` | [alexvalgui/blueprint2cad](https://github.com/alexvalgui/blueprint2cad) | 未声明 | 多视图工程图渲染（HLR）、特征提取、VLM 基准评测；视角是检索瓶颈的结论来源 |
| `cad-drawing-to-model/` | [Anson2251/cad-drawing-to-model-skill](https://github.com/Anson2251/cad-drawing-to-model-skill) | MIT | 多视图 DXF 读图/渲染/导出工具与 skill 组织方式 |
| `mechanical-cad-skills/` | [capwitf/mechanical-cad-skills](https://github.com/capwitf/mechanical-cad-skills) | MIT | 机械 CAD 审核、区域对比、参考匹配类 skill 的结构与检查项 |
| `cad-drawing-audit/` | [oliver104207-cmyk/cad-drawing-audit](https://github.com/oliver104207-cmyk/cad-drawing-audit) | MIT | DWG/DXF 图纸审计工作流与已知失败模式（对本项目“真实图纸脏数据”很有参考价值） |

## 使用边界

1. 未声明 license 的仓库：仅作本地研究/对照，不复制代码、不随产品分发；商用前需联系作者或替换实现。
2. MIT 仓库：可参考使用，但复制代码时需保留版权声明与许可证文本。
3. 本目录不参与构建，也不被 `src/` 引用。

## 重新下载

```powershell
python scripts\fetch_oss.py --only ref
```
