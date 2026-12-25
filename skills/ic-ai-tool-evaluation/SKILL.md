---
name: ic-ai-tool-evaluation
description: Evaluate, verify, and update analog IC and AI research engineering tools. Use when assessing GitHub skills or plugins, comparing agent harnesses and MCP servers, auditing installed capabilities, or maintaining recurring tool-watch workflows.
---

# 评估模拟 IC 与 AI 科研工程工具

## 找证据

- 从用户给的原始仓库开始，核对 Releases、提交、文档和依赖。文章作为线索时，找到作者的实际安装源。链接受限且来源无法确认时，请用户提供项目网址或相关段落。
- 对照当前 AI Agent 环境已安装的技能、MCP 注册和仓库版本，找出候选工具新增的实际能力。模拟 IC 优先看 Virtuoso/Spectre/Calibre、Simulink、Verilog-A、gm/ID、PVT、Monte Carlo 和物理验证。AI 工具优先看对文献检索、实验复现、自动化或工程交付有直接收益的 harness、MCP、插件和技能。
- 用具体任务衡量收益。记录可复现的最小样例、适用版本、PDK 或软件依赖、许可证与数据路径。发布页、论文、作者自测和本机复测各自支持不同强度的结论。

## 安装与复验

- 用户已授权安装或更新时，确认安装源、固定源提交或版本，检查目标路径、已有定制和项目依赖。优先使用目标 Agent 平台官方支持的技能安装方式，或直接通过 Git 固定到指定提交/标签。读清共享引用或资源的相对路径，按项目支持的方式保留目录结构。遇到同名技能或本地补丁时，先核对调用路径和行为差异。
- 把安装成功的判断放在实际入口。技能检查 `SKILL.md` 和引用文件，并验证目标 Agent 能发现它。MCP 验证能握手、枚举工具并完成一项只读调用。EDA 的本机小样例与真实 PDK、实机会话的验证各自记录证据，报告已达到的验收范围。
- 交付时给出版本、对用户的具体用途、一个试法、原始来源及实测结果。只有剩余步骤涉及超出已授权的权限或需要选择时，列出具体影响请用户决定。

## 定时追踪

用户要求定时关注时，优先更新已有的同主题定时任务。每轮与上次记录和本机实际安装版本比较。只有能改善工作流的更新、值得试用的新工具、安装结果或需要用户决策的变化才产出报告。初次跟踪建立版本基线。
