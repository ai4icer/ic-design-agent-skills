[English](README.md) | 简体中文

# IC 设计 Agent 技能

面向日常使用 AI 编程与科研助手的 IC 设计人员，收录 **11 套通用 Agent 技能**——覆盖数字 RTL 与验证、模拟/混合信号与射频设计、模拟版图 10 阶段闭环签核、Virtuoso/Verilog-A 工作流、原理图绘制与校验、远端 EDA 连通排查以及科研与工具评估。每套技能均为自包含的 `SKILL.md` 操作指南（英文 YAML 前置元数据 + 清晰正文），并附离线校验脚本与隐私扫描门禁。

## 技能列表

### 1. 数字 IC 与验证

| 技能 | 功能 | 适用场景 |
|---|---|---|
| [`skills/ic-design-research`](skills/ic-design-research/SKILL.md) | RTL 审查清单、综合与时序分析（WNS/TNS、约束、关键路径）、EDA 日志排障、PPA 权衡准则 | 审查 Verilog/SystemVerilog 代码、排查综合/时序报告、比较设计方案 |
| [`skills/hdl-verification`](skills/hdl-verification/SKILL.md) | 验证规划、自检式 testbench、SVA 断言、覆盖率、形式验证、基于波形的故障定位 | 编写/调试 testbench、规划覆盖率、追踪仿真失败原因 |

### 2. 模拟、混合信号与射频 IC

| 技能 | 功能 | 适用场景 |
|---|---|---|
| [`skills/analog-ic-research`](skills/analog-ic-research/SKILL.md) | 规格表、gm/ID 选型、噪声与失配、环路稳定性、PVT 角、版图与后仿闭环 | 运放、OTA、LDO、Bandgap、PLL、ADC/DAC 设计分析与评审 |
| [`skills/analog-layout-flow`](skills/analog-layout-flow/SKILL.md) | 工艺无关的模拟/混信号版图 10 阶段门禁闭环：`m` 拆分与关联 Dummy、2D 共质心布局、45° 交叉与互耦 `C_cc` 控制、共面屏蔽、连续保护环/闩锁、EM 单孔审计、Calibre 签核、配对后仿与交付校验脚本 | 规划、实现、审计或复审冻结模拟/混合信号 IC 版图 |
| [`skills/virtuoso-ic-design`](skills/virtuoso-ic-design/SKILL.md) | Cadence Virtuoso SKILL 安全规范、原理图/符号/版图自动化、Spectre/ADE Maestro、DRC/LVS/GDS 与 `virtuoso-bridge` | 编写调试 SKILL 脚本、自动化 Virtuoso 流程与仿真排障 |
| [`skills/verilog-ams-veriloga`](skills/verilog-ams-veriloga/SKILL.md) | Verilog-A / Verilog-AMS discipline/nature、模拟块、贡献语句、噪声、收敛辅助与 Spectre/AMS 接入 | 编写或调试 `.va`/`.vams` 行为模型与混合信号连接规则 |
| [`skills/rf-wakeup-receiver`](skills/rf-wakeup-receiver/SKILL.md) | nW 级无源 1-D/2-D SFED 射频唤醒接收机解析公式与 Spectre 验证模板（基于 *IEEE JSSC* 2026） | 设计或复现超低功耗 OOK 唤醒接收机与 SFED 包络检波器 |

### 3. EDA 原理图与运维

| 技能 | 功能 | 适用场景 |
|---|---|---|
| [`skills/circuit-schematic`](skills/circuit-schematic/SKILL.md) | Analog Canvas MCP 协议 + 离线 `netlist.json` → SVG/PNG 确定性布局、ERC/几何闸门与参数化 Virtuoso SKILL 导出 | 绘制经拓扑校验的电路原理图或生成 Virtuoso 原理图脚本 |
| [`skills/cadence-copilot-operations`](skills/cadence-copilot-operations/SKILL.md) | 远端 EDA 主机 SSH 隧道、Virtuoso Bridge 会话、CIW 端点与 Analog Copilot MCP 连通排查清单 | 接入远端 EDA 主机或排查桥接/MCP 探测失败 |

### 4. 科研与工具评估

| 技能 | 功能 | 适用场景 |
|---|---|---|
| [`skills/ai-paper-research`](skills/ai-paper-research/SKILL.md) | 文献检索与筛选、精读、跨论文对比矩阵、复现规划（arXiv / IEEE / ISSCC / DAC / JSSC） | 调研某一主题、公平比较已发表成果、制定复现计划 |
| [`skills/ic-ai-tool-evaluation`](skills/ic-ai-tool-evaluation/SKILL.md) | 模拟 IC 与 AI 科研工具的证据核验、固定版本安装、入口复验与定期追踪规范 | 评估 GitHub 技能/插件、agent harness 或 MCP 服务 |

## 内置脚本与测试

- [`scripts/eda_log_scan.py`](scripts/eda_log_scan.py) — 零依赖 EDA 日志摘要脚本（错误/警告计数、`Critical Warning` 归类、最差 WNS/TNS `slack_min`、CI 退出码）。
- [`skills/circuit-schematic/scripts/schematic.py`](skills/circuit-schematic/scripts/schematic.py) — 原理图确定性布局、ERC/几何闸门、SVG/PNG 渲染、紧凑度度量与参数化 Virtuoso SKILL 导出（支持通过 `--map` JSON 在本地传入自定义 PDK `pin_offsets` 与 `orient`，仓库内不硬编码商业工艺库数据）。
- [`skills/analog-layout-flow/scripts/verify_review_manifest.py`](skills/analog-layout-flow/scripts/verify_review_manifest.py) — 零依赖版图复审交付校验脚本，自动核验 Calibre PEX 全量 GID（含 `<noref>`）100% 覆盖、`.pex`/`.pxi` 递归依赖 SHA-256 对齐、后仿结果零 `null` 以及报告零禁用过满表述（内置虚构演示包 `skills/analog-layout-flow/examples/diff_amp_demo/`）。
- [`scripts/privacy_audit.py`](scripts/privacy_audit.py) — 零依赖脱敏与密钥扫描器，拦截商业 PDK 名、本机路径、私网 IP 与凭据；个人标识放本地未提交的 `--extra-patterns` 文件（须在被扫目录外），绝不进仓库。

```bash
python3 scripts/eda_log_scan.py <logfile> --json            # EDA 日志摘要
python3 scripts/privacy_audit.py --profile public .         # 公开仓隐私审计
python3 -m unittest discover -s tests -v                    # 运行离线单测
```

## 使用方法

1. 将 `skills/` 下需要的技能文件夹复制到 Agent 的技能目录（如 `~/.agents/skills/`、`~/.claude/skills/` 或 `~/.codex/skills/`），保留原文件夹名。
2. 或在项目指令文件（`AGENTS.md`、`CLAUDE.md` 等）中直接引用对应的 `SKILL.md`。
3. 如需使用日志扫描或隐私审计脚本，可将 `scripts/` 加入 `PATH`。

全部技能已完成脱敏检查，不含商业 PDK 数据、账号凭据或本机私有路径。

## 相关与上游项目

- [`ai4icer/analog-agent-skills`](https://github.com/ai4icer/analog-agent-skills) — 配套确定性 Python/MCP 数值检查器（相位噪声积分、杂散模板、ADPLL FoM）。
- [`wsunskyr/analog-copilot`](https://github.com/wsunskyr/analog-copilot) — Analog Copilot MCP 服务与原生模拟签核技能库。
- [`Arcadia-1`](https://github.com/Arcadia-1) — 开源 AMS 技能系列（`virtuoso-bridge-lite`、`gmoverid-skill`、`veriloga-skills`、`analog-circuit-skills`、`ams-skills`、`analog-agents`）。
- [`LouiShark/powerful-matlab-simulink-skill`](https://github.com/LouiShark/powerful-matlab-simulink-skill) — MIT 协议的 Simulink IC 行为建模技能（此处外链致谢，不重复搬运）。

## 许可证

[MIT](LICENSE)
