# data/ 目录说明

```
data/
├── samples/                 # 真实 OSS 样例 DXF（脚本下载，本地测试用）
│   ├── haiha_iso/           #   haiha-ux/cad-sample-tests：安装板/阶梯轴承（无 license）
│   ├── agentcad/            #   Jane-o-O-o-O/Agent-CAD（MIT）：板件 + 编辑前后对照
│   └── librecad/            #   LibreCAD（GPL-2.0）：纯标注样例（用于标注剥离测试）
├── external/                # 公开数据集子集（Hugging Face，评测本地用，不再分发）
│   └── hf_engineering_drawings/  # jcrzd/engineering-drawings 的 16 张 Part10_* 子集
└── synthetic/               # 由 scripts/make_synthetic_drawings.py 生成
    ├── A_orig.dxf / A_annot.dxf / A_notch.dxf
    ├── A_scale125.dxf / A_scale080.dxf
    ├── B_orig.dxf / B_scale110.dxf
    └── labels.json / labels.csv   # 12 对期望关系（A/B/D + 真实 k）
```

## 再生 / 下载

```powershell
# 从 GitHub / HuggingFace 重新下载样例与参考代码（约 10MB，已存在则跳过）
python scripts\fetch_oss.py

# 重新生成合成多视图图纸与标签
python scripts\make_synthetic_drawings.py
```

## 数据边界

- `data/samples/` 与 `data/external/` 内为第三方数据，许可证见
  [docs/data-sources.md](../docs/data-sources.md) 与 `references/MANIFEST.json`。
  未声明 license 的数据/仓库仅本地研究使用，不随产品分发。
- `data/synthetic/` 由本项目脚本生成，可自由使用。
- 真实企业图纸属于涉密数据，禁止上传公网；私有化部署时数据不出厂。
