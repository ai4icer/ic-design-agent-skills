# 图 → 网表的严格协议（Circuit-Think, AAAI-26）

> 论文：Jiang et al., *Circuit-Think: A Multimodal Reasoning Framework for Automated
> Circuit-to-Netlist Translation with Trajectory-Guided RL*, AAAI-26, 5477–5484.
> DOI `10.1609/aaai.v40i7.37465`。数据集 `7jiangyq/CircuitThink`（Apache-2.0，**仅数据，无代码**）。

## 为什么用它的格式

同一张网表可以对应多种画法，所以"图→网表"是多步约束满足问题。论文的做法是**把推理拆成
端口→器件→连接三段，每段都有可核对的输出**，而不是让模型一次性吐网表。

## 三段输出格式

```
<step1>                          # 端口：名字 + 包围盒
VDD(Port)[[x0,y0,x1,y1]]
GND(Port)[[...],[...]]           # 同名端口可有多处
V2N(Port)[[...]]
</step1>

<step2>                          # 器件：名字 + 类型 + 包围盒
MP1(PMOS)[[x0,y0,x1,y1]]
MN1(NMOS)[[...]]
RS1(Resistor)[[...]]
</step2>

<step3>                          # 节点表：一个节点一行，列出落在它上面的引脚
node1: [VDD, MP1.S, MP2.S]
node2: [MP1.D, MN1.D]
</step3>

<answer>                         # 网表：器件固定引脚顺序
[VDD node1 0]                    # 端口：[名 节点 0]
[GND node3 0]
[MP1 vbp node1 node2 PMOS]       # MOS 固定 G-D-S
[MN1 v2n node2 node3 NMOS]
[RS1 node3 node4 Resistor]       # 二端：[名 n1 n2 类型]
[C1 node2 node5 Capacitor]
</answer>
```

**顺序不可交换**：没有 step1 的端口，step3 的连接就没有落点；没有 step2 的类型，连接推理就是猜。

## 哪些做法被数据证明有效

| 做法 | 数据 |
| --- | --- |
| 严格格式约束（think+port+device+connection+answer） | 73.27% 准确率 / 85.76% 逻辑一致性 |
| 只约束 think+answer | 52.69% / 65.83% |
| 不约束格式 | 39.21% |
| **去掉端口/器件类型标注** | **47%**，且逻辑一致性丢失 |

另两条机制：

- **硬门控**：任一步奖励低于阈值 τ₁（训练中 0.5→0.8），后续步骤**一律不给奖励**。
  含义：上一步没站住，下一步的"正确答案"不算数。
- **多级奖励**：`R = 0.2·R_think + 0.4·R_answer + 0.2·R_logic + 0.2·R_format`。

## 人工/Agent 照抄时的四条操作纪律

1. **先端口，后器件，再连接。** 任何时候想跳到 step3，说明前两步没做够。
2. **器件必须带类型。** "这个符号像 MOS"不算识别；必须是 NMOS/PMOS/传输门/电阻/电容之一。
   类型不确定 = 门控触发 = **不产出连接**，而不是"先猜一个"。
3. **包围盒是证据。** 论文用 YOLO11 做检测得到 bbox；人工识别时 bbox 就是"我看的是这一块"的锚点。
   没给位置就断言连接，等于没有证据。
4. **`?` 不许出现在 answer 里。** 未定的连接只能留在 step3 的草案里并显式标出，
   不能混进最终网表——一经导出就是对下游撒谎。

## 已知边界

- 论文是**训练一个模型**；这里借的是**推理格式与门控规则**，不是它的权重。
- 数据集只有 75 条公开样本（论文报告 3,100 对，公开的是子集），不能用来训练，只能用来对格式。
- 手绘图比数据集更难：线宽不均、无网格、符号不规范。bbox 只能目测，误差需在报告里说明。

## 与画图流程的接法

```
识别（本协议）→ 网表 → 结构 SPICE（expectedNetlist）
   → Analog Canvas: place → wire → verify(expectedNetlist) → topology:"equal"
```

识别这一步的产物必须能直接转成结构 SPICE，否则说明 step3 还没闭合。
