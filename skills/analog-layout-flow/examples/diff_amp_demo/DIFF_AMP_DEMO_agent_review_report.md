# DIFF_AMP_DEMO — Agent Layout Review Report (Synthetic Example)

> 本报告为虚构演示样例，用于展示 `analog-layout-flow` Stage 9 标准报告格式与 `verify_review_manifest.py` 自动校验。

## 1. 冻结基线与递归依赖 SHA-256

| 产物类型 | 文件名 | SHA-256 |
|---|---|---|
| GDS | `DIFF_AMP_DEMO.gds` | `1111111111111111111111111111111111111111111111111111111111111111` |
| Source CDL | `DIFF_AMP_DEMO.cdl` | `2222222222222222222222222222222222222222222222222222222222222222` |
| PEX Netlist | `DIFF_AMP_DEMO.pex.netlist` | `3333333333333333333333333333333333333333333333333333333333333333` |
| PEX `.pex` | `DIFF_AMP_DEMO.pex.netlist.pex` | `4444444444444444444444444444444444444444444444444444444444444444` |
| PEX `.pxi` | `DIFF_AMP_DEMO.pex.netlist.DIFF_AMP_DEMO.pxi` | `5555555555555555555555555555555555555555555555555555555555555555` |

## 2. 衬底隔离与未执行门禁披露

- 本示例模块使用常规单 P-Sub 保护环与 LVS 虚拟分割层，未使用深 N 阱（DNW），常规 RCC 提取未包含 3D 衬底体电阻耦合路径。
- 尚未执行的可选门禁：`Cmin/Cmax` 角 PEX 提取、Monte Carlo 局部失配统计。

## 3. 配对前仿 vs PEX RCC 后仿汇总（标准 9 列交付表）

| 工况 | 指标 | 前仿 | 后仿 | 差值 | 限值 | 裕量 | 结论 | 证据路径 |
|---|---|---:|---:|---:|---:|---:|---|---|
| `tt / 27°C` | DC Gain (dB) | 42.1 | 41.8 | -0.3 | `>= 40.0` | +1.8 dB | PASS | `postsim/tt_27C/ac.log` |
| `tt / 27°C` | UGBW (MHz) | 185.0 | 168.5 | -16.5 | `PENDING_SPEC` | N/A | PENDING_SPEC | `postsim/tt_27C/ac.log` |
| `tt / 27°C` | Phase Margin (deg) | 64.2 | 61.9 | -2.3 | `>= 60.0` | +1.9 deg | PASS | `postsim/tt_27C/stb.log` |
