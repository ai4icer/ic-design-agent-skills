---
name: hdl-verification
description: HDL verification support — testbenches, assertions, coverage, waveform debugging, and formal verification. Use when writing or debugging Verilog/SystemVerilog testbenches and verification plans.
---

# HDL Verification

## 先定验证计划

- 先列功能点、接口协议、边界条件和异常场景，再写 testbench，不用随机激励代替计划。
- 确认时钟、复位、握手协议和数据格式的时序定义，协议不清时先向用户确认或从 RTL 推导并标注假设。
- 区分定向测试、约束随机、断言和形式验证各自覆盖的风险，按风险选方法。

## Testbench 与激励

- 写自检式 testbench，包含参考模型或记分板、超时看门狗和明确的 PASS 或 FAIL 输出。
- 覆盖复位中途、背靠背传输、满空边界、非法输入和背压停顿等容易漏掉的场景。
- 随机测试固定种子并记录种子，失败时能用同一种子复现。
- 开源工具链可参考 OSS CAD Suite（Icarus Verilog、Verilator、Yosys、GTKWave、SymbiYosys）：将 `bin/` 加入 PATH 后，iverilog 做快速仿真、Verilator 做 lint/高速仿真、sby 做断言证明；无显示环境下 GTKWave 可用 xvfb-run 启动。

## 断言、覆盖率与形式验证

- 用 SVA 或等价断言检查协议握手、数据稳定性和状态机合法转移，断言失败要能定位到周期和信号。
- 覆盖率报告区分代码覆盖、功能覆盖和断言覆盖，指出未覆盖项是不可达还是没测到。
- 形式验证先写清假设和待证属性，警惕假设过强把真实 bug 假设掉。

## 波形与失败定位

- 定位失败时先找第一个偏离预期的周期，再向前追信号来源，不从最后的报错倒推全部逻辑。
- 对比预期与实际时给出周期表或波形关键时刻，标出时钟边沿和采样点。
- 修复后重跑失败用例和相邻回归用例，并说明是否引入新的时序或接口变化。

## Alternatives for better results

- 协议类模块优先用断言加形式验证抓角落情况，数据通路优先用参考模型加约束随机。
- 回归时间太长时按失败历史和覆盖率增益排序用例，先跑最可能抓 bug 的子集。
