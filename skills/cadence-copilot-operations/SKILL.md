---
name: cadence-copilot-operations
description: Troubleshoot and verify connectivity across AI agent clients, Analog Copilot MCP, SSH tunnels, and Cadence Virtuoso Bridge. Use when connecting to a remote EDA host, diagnosing host-vs-agent reachability gaps, selecting the target CIW session, or re-verifying upgraded bridges.
---

# 验证 Analog Copilot 与 Virtuoso 的连接

从实际执行 MCP 的 Linux 环境验证连接。先阅读站点的本地连接说明（`<site-vm-doc>`）并核对当前配置的 SSH 别名（`<ssh-alias>`）、转发任务和 Bridge 环境文件（`<site-env-file>`）。优先沿用已有 SSH 别名和私网通道。

1. **验证 SSH。** 用 `<ssh-alias>` 运行只读的 `hostname`，确认返回的是目标主机。宿主机能访问虚拟机 NAT 子网而 Agent 环境不可达时，单独测试 Agent 环境到同一目标的路径。两条路径的结果有差异时，先确认私网转发及其监听地址，再检查客户机认证。
2. **确认预期的 Virtuoso 会话。** 读取目标服务的 Bridge 环境，再运行 `virtuoso-bridge sessions`。同账户有多个 CIW 时，按用户指定的项目目录及会话身份匹配，使用 `start --port PORT` 选中对应会话。用于选择会话的端口或目录要与 MCP 可见的配置和保存状态匹配。需要在用户的 GUI 会话中加载 Bridge 时，从站点说明取实际的 CIW 加载命令。
3. **验证 Bridge。** 在已选会话上用 `getVersion(t)` 做只读探测。记录版本和会话 PID 或实例标识。临时测试使用独立工作目录和时限，结束时关闭本次启动的会话并释放它的隧道。
4. **从注册到 Agent 客户端的 MCP 验证。** 先读 `eda_state_card`，再调用 `eda_preflight`，参数为 `{"domain":"analog","scope":"smoke","probe_virtuoso":true}`。核对 `probe_status` 为 `complete` 且 `virtuoso_endpoint` 与预期会话一致。仅路径或内存检查通过时继续定位到 CIW 的连接。正式设计验证另取实际的库、cell、view、PDK 和对应运行证据。

## Bridge 已通而 MCP 探测失败

- 对照服务与终端实际使用的 SSH 别名、Bridge 环境、配置路径和实例选择状态。SSH 转发启动后，等本地监听和已认证的 Bridge 握手成功再发查询。
- 子进程缺少依赖时，核对它实际运行的解释器和 `sys.prefix`。解析虚拟环境中 Python 的符号链接可能落到系统解释器。远端 Python 来自 EDA 包装脚本时，确认它能完整接收多行参数，并在站点配置中显式适配。
- 若 Maestro 保护误判只读的符号存在性探测，保留保护规则，按已验证的方式拆分探测。出现超时或不确定的写操作时，先查原请求状态和目标会话，再决定如何恢复。
