---
name: ic-design-research
description: IC design research support — RTL review, synthesis/timing analysis, EDA log triage, and PPA trade-offs. Use for Verilog/SystemVerilog design, constraints, and EDA report debugging.
---

# IC Design Research

## 先确认设计上下文

- 先确认工艺节点、目标频率、电压与功耗预算、工具链和库版本，缺失且会改变结论时再问用户。
- 区分数字、模拟、数模混合与射频问题，不用数字流程的结论套模拟电路。
- 把用户给的 RTL、约束、日志和报告当作事实来源，引用具体文件、模块名和行号定位问题。
- 标注哪些结论来自实测报告，哪些只是估算，不把综合前估算说成签核结果。

## RTL 与综合分析

- 审查 RTL 时先看时钟与复位、跨时钟域、位宽与符号扩展、阻塞与非阻塞赋值、锁存器推断和不可综合写法。
- 给出修改时保留原接口和时序语义，说明改动对面积、时序和功耗的预期影响。
- 分析综合结果时同时看面积、WNS、TNS、关键路径、时钟偏斜和未约束路径，不只看单个 slack 数字。
- 检查 SDC 或 XDC 约束是否覆盖时钟定义、输入输出延迟、false path 和 multicycle path，并指出过度约束的风险。
- 区分逻辑深度、布线拥塞、时钟网络和库单元驱动能力造成的时序问题，再给修复顺序。

## EDA 日志与报告排障

- 先运行本仓库的 `scripts/eda_log_scan.py <log文件>` 汇总 error、warning 和 slack 相关行，再读原文上下文。
- 按首次出现的根因排序问题，不被后续连锁报错带偏。
- 对 Vivado、Quartus、Design Compiler、Innovus、PrimeTime 和 Calibre 等工具，先确认版本再给命令，因为命令和报告格式随版本变化。
- 开源工具链可参考 OSS CAD Suite（Yosys、Verilator、Icarus Verilog、GTKWave、SymbiYosys、cocotb、nextpnr）：把它解压到任意目录、将 `bin/` 加入 PATH 后直接调用；注意该套件不含 ngspice，不承诺模拟仿真。
- 需要安装开源 EDA 工具时先说明体积和用途，得到用户同意后再装，并把工具装在用户工作区可持久保留的位置。

## PPA 与方案对比

- 对比方案时用同一工艺、同一约束和同一负载口径，列出面积、频率、功耗、延迟和吞吐的取舍。
- 功耗分析区分动态功耗、漏电功耗和时钟网络功耗，并说明活动因子假设。
- 给研究结论时附可复现的命令、输入文件和报告路径，让用户能独立重跑。

## Alternatives for better results

- 关键路径修复先试流水线、重定时和逻辑重构，再考虑换库单元或放宽约束，并量化每一步的收益。
- 面积或功耗超标时先找占比最高的模块做帕累托分析，不平均优化所有模块。
