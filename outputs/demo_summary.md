# CAD 图纸查重 PoC — 演示结果

- 索引图纸数：13
- 标注对：12，类别+比例正确：12（100.0%）
- 等比估计误差：mean=0.00%, max=0.00%

## 评测明细

| query | candidate | 期望 | 预测 | score | k_预测 | 通过 |
|---|---|---|---|---|---|---|
| A_orig | A_annot | A | A | 0.96 | 1.0 | ✅ |
| A_orig | A_notch | A | A | 0.9994 | 1.0 | ✅ |
| A_orig | A_scale125 | B | B | 1.0 | 1.25 | ✅ |
| A_orig | A_scale080 | B | B | 0.96 | 0.8 | ✅ |
| A_scale125 | A_annot | B | B | 0.96 | 0.8 | ✅ |
| A_scale080 | A_notch | B | B | 0.9593 | 1.25 | ✅ |
| A_scale125 | A_notch | B | B | 0.9994 | 0.8 | ✅ |
| B_orig | B_scale110 | B | B | 1.0 | 1.1 | ✅ |
| B_scale110 | B_orig | B | B | 1.0 | 0.9091 | ✅ |
| A_orig | B_orig | D | D | 0.6095 | — | ✅ |
| A_orig | B_scale110 | D | D | 0.6094 | — | ✅ |
| B_scale110 | A_notch | D | D | 0.6073 | — | ✅ |

## Top-3 检索示例

### query: A_orig

1. `A_scale125` — score=1.000, class=B k=1.250
2. `A_notch` — score=0.999, class=A k=1.000
3. `A_annot` — score=0.960, class=A k=1.000

### query: A_scale080

1. `A_annot` — score=1.000, class=B k=1.250
2. `A_orig` — score=0.960, class=B k=1.250
3. `A_scale125` — score=0.960, class=B k=1.562

### query: A_scale125

1. `A_orig` — score=1.000, class=B k=0.800
2. `A_notch` — score=0.999, class=B k=0.800
3. `A_annot` — score=0.960, class=B k=0.800

### query: B_orig

1. `B_scale110` — score=1.000, class=B k=1.100
2. `drawing_baseline` — score=0.695, class=D
3. `drawing_edited` — score=0.695, class=D

### query: B_scale110

1. `B_orig` — score=1.000, class=B k=0.909
2. `drawing_baseline` — score=0.695, class=D
3. `drawing_edited` — score=0.695, class=D
