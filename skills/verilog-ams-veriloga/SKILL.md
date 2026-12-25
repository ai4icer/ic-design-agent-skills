---
name: verilog-ams-veriloga
description: Verilog-A and Verilog-AMS behavioral modeling workflow covering discipline/nature declarations, analog blocks, contributions, parameters, noise, convergence aids, and Spectre/AMS simulation setup. Use when authoring or debugging .va/.vams models (R/C/diode/MOS/OTA/PLL/noise sources) or mixed-signal connectrules.
---

# Verilog-A / Verilog-AMS 建模

适用场景：用户要写 Verilog-A/Verilog-AMS 模型、行为级模拟电路、噪声源、混合信号连接规则，或调试模型不收敛/精度问题时。

## 第一原则：模型是电路语义，不是公式堆叠

- 每个 `<+` 贡献项都要能对应 KCL/KVL；先写最小可收敛模型，再加噪声、失配、高阶效应。
- 仿真数字必须来自实际仿真器；没有仿真器就明确标注“未编译/未仿真”，不得编造波形。
- 每次交付记录：仿真器与版本、模型文件、testbench、分析类型、corner/温度。

## 最小骨架

```verilog
`include "disciplines.vams"
`include "constants.vams"

module resistor(p, n);
  inout p, n;
  electrical p, n;
  parameter real R = 1k from (0:inf);

  analog begin
    I(p, n) <+ V(p, n) / R;
  end
endmodule
```

## 语言要点

- **discipline/nature**：`electrical`、`V()`、`I()`；自定义 discipline 时先定义 nature 的 access 函数。
- **contribution**：`<+` 是贡献，不是赋值；同一支路避免同时强加 `V()` 和 `I()`。
- **analog operator**：`ddt()`、`idt()`、`laplace_nd()`、`laplace_zp()`、`transition()`、`slew()`、`absdelay()`、`last_crossing()`、`cross()`、`timer()`。
- **参数**：`parameter real R = 1k from (0:inf) exclude 0;`；参数范围要防奇异点。
- **analog function**：`analog function real f; input x; real x; ... endfunction`，用于复用非线性函数。
- **噪声**：`white_noise(power, "name")`、`flicker_noise(power, exponent, "name")`；作为电流/电压贡献叠加。
- **常量与温度**：`$temperature`、`$vt`、`P_K`、`P_Q`；不要硬编码 300 K。
- **AMS 混合信号**：`wreal`、`logic`、`connectrules`、`connectmodule`；数字 `always` 与 `analog` 块分离，端口 discipline 必须匹配。
- **generate**：`genvar` + `generate` 可展开阵列/匹配结构。

## 常用模型模板

### RC 低通（电荷守恒写法）

```verilog
module rc_lp(p, n);
  inout p, n;
  electrical p, n;
  parameter real R = 1k from (0:inf);
  parameter real C = 1p from (0:inf);
  analog begin
    I(p, n) <+ V(p, n) / R;
    I(p, n) <+ ddt(C * V(p, n));
  end
endmodule
```

### 二极管（含串联电阻的简化版）

```verilog
module diode_va(a, k);
  inout a, k;
  electrical a, k;
  parameter real Is = 1e-14 from (0:inf);
  parameter real N  = 1.0 from (0:inf);
  parameter real Rs = 0.1 from [0:inf);
  analog begin
    I(a, k) <+ Is * (limexp(V(a, k) / (N * $vt)) - 1);
  end
endmodule
```

> `limexp()` 是否可用取决于仿真器；不可用时用分段 `exp` + 线性延拓，避免溢出。

### OTA（跨导 + 输出电阻 + 噪声）

```verilog
module ota_va(p, n, out);
  inout p, n, out;
  electrical p, n, out;
  parameter real gm = 1m from (0:inf);
  parameter real ro = 1M from (0:inf);
  parameter real en = 10n from [0:inf);

  analog begin
    I(out) <+ gm * V(p, n);
    I(out) <+ V(out) / ro;
    I(out) <+ white_noise(en * en, "thermal");
  end
endmodule
```

### 噪声源

```verilog
module noise_src(p, n);
  inout p, n;
  electrical p, n;
  parameter real en = 10n from [0:inf);
  parameter real kf = 1e-12 from [0:inf);
  parameter real af = 1.0 from [0:inf);
  analog begin
    I(p, n) <+ white_noise(en * en, "white");
    I(p, n) <+ flicker_noise(kf, af, "flicker");
  end
endmodule
```

## 收敛与精度

- 用 `bound_step(maxstep)` 限制最大时间步，尤其是振荡器/PLL。
- 不连续跳变用 `transition()` 平滑；限斜率用 `slew()`。
- 电荷用 `ddt(q)` 而不是 `C*dV/dt`，保证电荷守恒。
- 用 `analysis("dc")` / `analysis("ac")` / `analysis("tran")` 守卫只在特定分析中有效的项（例如 `ddt` 在 DC 为 0）。
- 指数用 `limexp` 或分段线性化，避免 Newton 迭代溢出。
- 先跑 DC 工作点，再 AC/TRAN；收敛失败先查参数范围与不连续点。

## 仿真接入

| 仿真器 | 接入方式 | 本机状态 |
| --- | --- | --- |
| Cadence Spectre / AMS Designer | `ahdl_include`，Spectre `-ams`，编译 `.va` | 需外部 Virtuoso/AMS 环境 |
| OpenVAF + ngspice | `openvaf model.va` 生成 OSDI，ngspice `pre_osdi` | 未安装（系统软件边界） |
| Xyce | 通过 ADMS 转换，支持子集 | 未安装 |
| Synopsys HSPICE | 有限 Verilog-A 支持 | 未安装 |

**若当前环境没有内置 Verilog-AMS 仿真器**，模型可以写、可以做静态检查，但仿真需外部仿真器。不要把“语法看起来对”报告成“已仿真”。

## 工具路由

- `cadence-skill`：Virtuoso SKILL API 查询与静态检查；`virtuoso_*`：版图/VM/DRC。
- 已连接的 MATLAB MCP、MATLAB 命令行或当前环境的 MATLAB 技能：用 MATLAB 做数据分析、拟合、画图。 交互图可用 Plotly，或用已启用的 `smart-charts`。
- `analog-ic-research` 技能：gm/ID、噪声/失配、PVT 的设计侧方法。
- 数字 RTL：`dsh-rtl-flow` 在注册表存在，但要求 `dsh 0.2.2-rc.1`，当前 `rc.3` 被版本门禁拦截，未安装。

## 常见坑

- 漏 `` `include "disciplines.vams" `` → `electrical` 未定义。
- 同一支路同时贡献 `V()` 与 `I()` → 过约束/不收敛。
- `ddt` 在 DC 分析中为 0；需要 `analysis()` 守卫。
- 噪声功率别重复乘器件数；先确认每个器件的贡献口径。
- 参数允许 0 或负值 → 奇异点；用 `from`/`exclude` 限制。
- 硬跳变导致 timestep 崩塌；用 `transition`/`slew`/`bound_step`。
- Verilog-AMS `connectmodule` 端口 discipline 不匹配 → 连接规则不生效。
- 模型精度与仿真器 maxstep 强相关；交付时必须写明 step/reltol。

## 交付模板

1. 模型文件 + 参数表（范围、默认值、单位）。
2. Testbench（激励、分析类型、测量定义）。
3. 仿真命令与版本。
4. 结果：DC/AC/TRAN 关键曲线与数值。
5. 未验证项：未编译/未仿真/未覆盖 corner，明确标注。
