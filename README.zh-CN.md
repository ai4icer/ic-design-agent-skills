[English](README.md) | 简体中文

# IC 设计 Agent 技能

为日常使用 AI 编程/研究助手的 IC 设计人员打造的三套 Agent 技能。每套技能都是一份独立完整的 `SKILL.md` 操作指南（YAML 前置元数据 + Markdown），将实际工作方法融入其中——优先检查什么、要求提供哪些证据，以及应避免哪些错误——让 Agent 成为严谨的设计/验证/研究伙伴，而非通用聊天机器人。

## 技能列表

| 技能 | 功能 | 适用场景 |
|---|---|---|
| [`skills/ic-design-research`](skills/ic-design-research/SKILL.md) | RTL 审查清单、综合与时序分析（WNS/TNS、约束、关键路径）、EDA 日志排障、PPA 权衡准则 | 审查 Verilog/SystemVerilog 代码、排查综合/时序报告中的问题、比较设计方案 |
| [`skills/hdl-verification`](skills/hdl-verification/SKILL.md) | 验证规划、自检式 testbench、SVA 断言、覆盖率、形式验证、基于波形的故障定位 | 编写/调试 testbench、规划覆盖率、追踪仿真失败原因 |
| [`skills/ai-paper-research`](skills/ai-paper-research/SKILL.md) | 文献检索与筛选、精读、跨论文对比矩阵、复现规划（arXiv / IEEE / ISSCC / DAC / JSSC） | 调研某一主题、公平比较已发表的研究成果、制定复现计划 |

另附 [`scripts/eda_log_scan.py`](scripts/eda_log_scan.py)——一个零依赖的 Python 辅助脚本，可在阅读原始日志之前生成 EDA 日志摘要（错误/警告计数、带行号的时序裕量及违例相关行）。

```bash
python3 scripts/eda_log_scan.py <logfile> [max_lines_per_section]
```

## 支持哪些 Agent

这些技能遵循 Claude Code、Codex 及其他支持技能的 Agent 所采用的通用 `SKILL.md` 规范（前置元数据包含 `name` + `description`，正文采用 Markdown）。正文仅包含工作方法，因此也可以直接粘贴到任何助手的系统指令或项目指令中使用。

## 使用方法

1. 将技能文件夹复制到 Agent 的技能目录中（例如 `~/.claude/skills/`、`.codex/skills/` 或你所用框架中的对应目录），保留原文件夹名称。
2. 或者，在项目指令文件（`AGENTS.md`、`CLAUDE.md` 等）中引用 `SKILL.md`。
3. 如果使用 ic-design-research 技能中的日志排障步骤，请将 `scripts/eda_log_scan.py` 放在 `PATH` 环境变量所包含的某个目录下。

技能正文使用中文（作者的工作语言）编写，前置元数据使用英文；如果你更习惯使用英文，可以直接将检查清单机器翻译成英文。

## 中文简介

面向 IC 设计研究者的三套 AI agent 技能：IC 设计研究（RTL 审查、综合/时序分析、EDA 日志排障、PPA 对比）、HDL 验证（验证计划、自检 testbench、断言/覆盖率/形式验证、波形定位）、AI 与论文研究（检索筛选、精读对比、复现计划）。每套都是一个可直接放入 agent skills 目录的 `SKILL.md`，另附零依赖的 EDA 日志扫描脚本。

## 许可证

[MIT](LICENSE)