---
name: circuit-schematic
description: Draw and verify analog circuit schematics via Analog Canvas MCP (typed edits, revision guard, render and topology verify) or offline deterministic layout from netlist.json to SVG/PNG with ERC/geometry gates and Virtuoso SKILL export. Use when drawing op-amps, current mirrors, bias circuits, LDOs, or turning netlists/diagrams into verified schematics.
---

# 画原理图

适用场景：用户说"画个电路/画原理图/把这结构画出来/照这张图画/导入到 Analog Canvas 并出图"，或需要把文字或网表描述落成图形并给出校验证据时。

两条通道，按现场条件选：

| 通道 | 何时用 | 能力 | 证据 |
| --- | --- | --- | --- |
| **A. Analog Canvas** | 装了它的 MCP 且浏览器能配对 | 在真实编辑器里放置/布线/标注/出图/仿真 | 编辑器回执 + render + `verify` |
| **B. 离线渲染** | 没 MCP、或只想先出草图 | netlist.json → SVG/PNG | 几何闸门 PASS + 度量报告 |

通道 A 的画法标准同样约束通道 B。**标准不因工具而变。**

从本技能目录解析脚本和示例路径。跨技能调用时，从对应技能目录解析路径。

## 0. 完成 = 三件事，缺一不算完

1. **连通对**：`verify` 的 `topology` 与参考网表相等（通道 A），或几何闸门全 PASS（通道 B）。
2. **紧凑可读**：满足 §4 的栅距与利用率。
3. **像源图**：拿到图之后按 §5 逐条看，不看就不算完成。

只让网表对上是**没做完**。这一条是原项目文档写死的，我照抄，因为它是对的。

## 1. 通道 A：Analog Canvas

> 依据：`cascode-ai/analog-canvas`（AGPL-3.0），源码 + 真机回执双核对。
> 安装与完整链路见 `references/analog-canvas.md` §0–1。

以下顺序来自源环境的 Analog Canvas 实测。先检查当前环境是否配置了相应 MCP。配对时由用户在浏览器授权。

实测通过的顺序（不可颠倒）：

```
open_canvas({})                          # 浏览器点 Allow Agent access
open_canvas({taskRef})                   # authorization:"active", projectRead:"ready"
circuit_place([place-component …])       # 放器件；先不接线，诊断会是 MISSING_PIN_NET
inspect({target:{kind:"pins"}})          # 读真实 gridLanding，别按目录猜
circuit_wire([connect …])                # 一次批量接线
verify({expectedNetlist, details:true})  # 到 topology:"equal"
render / export_file(png) / circuit_view(fit-document)
```

两条只有真跑才会暴露的坑（已写进 `references/analog-canvas.md` §0）：

- **地符号在 Cell 里是 `vss` 端口，不是全局 `0`**——写参考网表用 `vss`。
- **`.subckt` 端口空格分隔、没有括号**——`.subckt dut vss in out`。

`verify` 报 `different` 时先读 `expected`/`actual` 两列：**差异不等于接错**，常常只是名字或 scope。

四条纪律：

- **修订号**：每次写入带当前 `expectedRevision`；收到 stale 就重读重规划，**绝不把旧改动重放到新修订上**。
- **不确定结果**：用**完全相同的** envelope（IDs/修订/载荷）重试；改了载荷才换新 ID。
- **pin 几何**：`at` 是旋转前的偏移、**y 向下**；接线点以 `landing` 为准。不要从图形猜连通性。
- **批量原子**：一次事务失败则一条都不提交。放置与布线分开两次调用。

已从源码核实的硬事实（`references/analog-canvas.md` 有出处）：

| 事实 | 出处 |
| --- | --- |
| `apiVersion: "3.0"`；Circuit 只有 capabilities/snapshot/transact/render 四个操作 | `schema.ts` |
| `transact` 载荷六选一：edits/wireIntent/semanticIntent/structureEdits/command/actions | `schema.ts` 的 `oneTransactionForm` |
| `structureEdits` 必须带 `expectedStructureRevision` | 同上 superRefine |
| `vdd` 不是符号资产，用 `add_power_rail` | `schema.ts` superRefine |
| Cell 接口/符号编辑必须包在 `structureEdits` | 同上 |
| 84 个 `symbolId` 与逐脚坐标 | `agent-authoring-catalog.generated.ts` |
| nmos `D(10,-20) S(10,20)`，pmos 相反；默认变体隐藏 `B`（辅助脚在 `(-4,0)`） | 同上 |
| `ACTION_COMPILE_FAILED` 逐条给 `actionIndex/actionKind/dependsOn` | `schema.ts` |

## 2. 通道 B：离线渲染

```bash
PY=<带 Pillow 的 python>
$PY scripts/schematic.py check  examples/miller_ota.json      # 电气闸门，FAIL 退出码 1
$PY scripts/schematic.py style  examples/miller_ota.json      # Canvas 口径紧凑度
$PY scripts/schematic.py draw   examples/miller_ota.json -o out   # SVG+PNG+报告
$PY scripts/schematic.py skill  examples/miller_ota.json -l lib -c cell -o x.il  # Virtuoso
```

网表契约见 `references/netlist-schema.md`；版式提示见 `references/layout-hints.md`；
Virtuoso 导出见 `references/virtuoso-emit.md`。

**闸门必须自证**：`examples/bad_floating.json` 是故意做坏的，必须 FAIL。改了代码先跑它。

## 3. 电气闸门（通道 B 的 `check`）

| 代号 | 检查 |
| --- | --- |
| E2/E4 | 悬空网络、端口未接 |
| G1 | 器件包围盒重叠 |
| G2 | 走线穿器件 |
| G3 | 非正交走线 |
| G5 / G5' | 不同网络共线重叠 / 同块混入两网（**视觉短路**） |
| G6 | 网络图元断裂 |
| G7 | 引脚或端口未落在本网络走线上 |

G5+G6+G7 合起来才等于"图上的就是网表写的"。单独一条都能被绕过。

## 4. 版图标准（可度量部分）

单位：**设备栅距 = 60 Canvas 单位**，MOS 符号高 40。通道 B 用 `MOS 高 12 单位 = 40` 换算。

| 关系 | 间距 |
| --- | --- |
| 同节点上下叠放 | 60（留 20 的 S–D 线） |
| 同一排左右并排 | 60–80 |
| 差分对两半 | 80–120 |
| 级与级 | 100–140 |
| 端口/网名到其引脚 | 20–40 |
| 地符号 | 端子下 30 |
| 电源轨 | 顶排上 30–40 |

- 利用率 = 器件面积(60×60 每个) ÷ (原点包围盒 + 每轴 80)，目标 **≥36%，往 45% 靠**。
- 细长比 ≤ **3.5:1**。
- 标签要留出**完整文本框**（含下标），与无关线/符号/文字至少 10 单位净空。
- 反馈与长回线走最外器件 **30–40** 之外，不许穿过空图框。

实测（`style` 命令，同口径换算）：

| 电路 | 利用率 | 长宽比 | 纵向间距 | 列间距 |
| --- | --- | --- | --- | --- |
| rc_lpf | 0.578 | 1.95 | — | 75.7 |
| cs_amp | 0.496 | 1.11 | 60.0 | 75.7 |
| miller_ota | 0.447 | 1.02 | 60.0–66.7 | 83.3 / 108.7 |

三项都在原项目给的带内（并排 60–80、级间 100–140、利用率 ≥36%）。
`rc_lpf` 只有两件，利用率天然偏高，别当普适结论。

## 5. 出图复核清单（拿图之后逐条看）

- [ ] 标签框（含下标）没压线，尤其两条电源轨附近
- [ ] 器件不重叠；没有线穿过符号或无关引脚
- [ ] 每个电源符号真的喂到它该喂的网络（**按网表核对，不靠看**）
- [ ] 共享偏置线只有必需的标签和分支
- [ ] 源图的排布一眼能认出来
- [ ] 没有零件被丢在远处，没有线横穿空图
- [ ] 同名端口没在同一侧几格内重复

最多修两轮。还剩冲突就**如实报未解决**，不许说"画完了"。

## 6. 已知边界

1. 通道 A 已装并实测（RC 低通：5 器件、revision 0→2、诊断 8→0、`topology:"equal"`）。
   **但配对授权要人点**，且 MCP 工具只在已加载它的会话里可用。
2. 通道 B 的度量是**同口径换算**，不是 Canvas 实测；它对小电路（<6 件）不具参考性。
3. 通道 B 的布线是通道式的，不做障碍感知全局寻路；密集电路会有跨线（无节点=电气正常）。
4. 符号库是简化 IEC 风格，不是某个 PDK 的真实 symbol。
5. RNL（Canvas 的文本绘图格式）语法我核对过但**没有写发射器**——不写不可验证的产物。
6. 衬底（B 脚）走的 `via` 虚线、电源 Net 成员核对，通道 B 都还没建模；通道 A 里要显式做。
7. **版图不在本 skill 的能力范围内**：需另配已连通的 Virtuoso / PDK / Calibre 环境。协议与验收门见
   `references/analog-layout-loop.md`，未就绪时不要宣称“可以去画版图”。

## 7. 文件

| 文件 | 作用 |
| --- | --- |
| `scripts/schematic.py` | 契约解析 / 布局布线 / 闸门 / SVG+PNG / 度量 / Virtuoso 发射器 |
| `references/analog-canvas.md` | 通道 A 协议（**源码核对版**）：版本、transact 形状、动作清单、符号几何、RNL |
| `references/canvas-catalog.json` | 从生成目录解析的真实 symbolId/引脚/参数（15 个，含截断说明） |
| `references/circuit-image-to-netlist.md` | 图→网表的严格三步协议（Circuit-Think, AAAI-26）：端口→器件→连接 + 门控 |
| `references/virtuoso-realpins.md` | **上机实测**：真实引脚两相法、SKILL 十个语法坑、走线三约束、验收判据 |
| `references/analog-layout-loop.md` | 版图闭环协议与验收门（需外部 Virtuoso / PDK / Calibre 环境） |
| `references/drawing-standard.md` | 画法标准全文要点（栅距、结构、供给、标签、复核） |
| `references/netlist-schema.md` | 通道 B 网表契约与 master/引脚表 |
| `references/layout-hints.md` | 栏/行提示，教科书版式配方 |
| `references/virtuoso-emit.md` | Virtuoso SKILL 映射与前置条件 |
| `examples/` | RC 低通、共源级、两级 Miller OTA、故意坏网表 |
