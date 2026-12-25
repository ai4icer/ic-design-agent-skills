---
name: analog-layout-flow
description: >-
  End-to-end foundry-agnostic analog and mixed-signal IC layout workflow for
  Cadence Virtuoso, Calibre DRC/LVS/ERC/PEX, and Spectre paired pre- vs
  post-layout verification. Use whenever the user asks to split schematic
  devices by m, build common-centroid/1D matched arrays with linked dummies,
  floorplan and route sensitive analog/mixed-signal layouts, control
  differential cross-coupling C_cc, add continuous guard rings and coplanar
  GND shielding, audit latch-up/EM/via/IR margins, run Calibre signoff and
  PEX post-sim, prepare Agent Review reports/JSON manifests, or close layout
  review findings before block freeze.
---

# Analog & Mixed-Signal Layout Flow

本 Skill 规范了面向模拟/混合信号集成电路（Analog / Mixed-Signal IC）的 **10 阶段门禁式版图闭环流程**，适用于差分放大器、高速比较器/鉴别器、偏置电路与模拟前端（AFE）等模块在 Cadence Virtuoso + Calibre + Spectre 体系下的完整版图实现、寄生验证与签核复审。

> 涉及实时远端 Virtuoso / Spectre 工具操作时，可配合 `virtuoso-ic-design` 与 `cadence-copilot-operations` 技能，严格遵守凭据安全与远端授权目录边界。本 Skill 的全部流程、检查表与校验脚本均为**工艺无关通用规范**，实际落地时按目标 PDK DRM 与项目规格书填入对应限值即可。

## 10-Stage Gated Workflow

按顺序推进，每阶段完成后验证门禁再进入下一阶段：

1. **Stage 0 · 架构与约束冻结**：梳理信号流、模数电源域、高阻敏感节点寄生红线（区分单端 `totalC` 与反相动态负载 `totalC + C_cc`）、电流路径、缺失子单元 layout 及衬底隔离选项（核实 PDK 中衬底分割层如 `SUBD` 是 LVS 虚层还是物理掩膜、目标工艺是否含深 N 阱 `DNW`）。
2. **Stage 1 · 原理图备份、`m` 拆分与关联 Dummy**：先备份原原理图；按 `m`（非仅打散 finger）拆分保持总 `W/L/R/C` 不变；在原理图同步加入左右关联 Dummy（电容默认不加，差分对/电流镜/匹配电阻仅左右加并补齐成矩形）；跑 `schCheck` + `dbSave` 核对等价性。详见 [matching_and_floorplan.md](references/matching_and_floorplan.md)。
3. **Stage 2 · 纯器件导入与紧凑共质心布局**：仅导入真实器件与子单元（不导入原理图框线）；补齐缺失子单元 layout；差分对优先 2 行 2D 共质心（`ABBA/BAAB`），电流镜优先 1D 或偶数行，去耦电容就近拆至各级尾流旁，紧凑成矩形后待用户确认布局再连线。详见 [matching_and_floorplan.md](references/matching_and_floorplan.md)。
4. **Stage 3 · 核心信号与 45° 对称交叉布线**：先布敏感差分对（45° `dbCreatePath` 邻层金属 X 型交叉 + 负载电阻正对差分对上方），暂不布电源地；**主动拉宽高速高阻差分对并行段净距以压制互耦 `C_cc`**，避免密勒等效动态电容拖垮级间延迟与 Time-Walk。详见 [routing_guardring_em.md](references/routing_guardring_em.md)。
5. **Stage 4 · 敏感线共面屏蔽与对称性核查**：敏感线两侧铺设多点接地的模拟地屏蔽（`G-S-G-S-G` / `G-S-S-G` / `G-S-G`）；从驱动端到栅端核查分层长度、通孔数与邻网耦合（绝不把 PEX 整网 `sumR` 当作端到端导线电阻）。详见 [routing_guardring_em.md](references/routing_guardring_em.md)。
6. **Stage 5 · 连续保护环、填缝与闩锁核查**：同电位同注入有源区（`AA`/`OD`）连成单一连通分量（禁止碎块化），加均匀正交 `CT` 网格；任何窄缝纯 M1 闭合须登记局部例外并对照 PDK DRM 实测闩锁规则（最小 tap 宽、最远器件到同井 tap 距离）。详见 [routing_guardring_em.md](references/routing_guardring_em.md)。
7. **Stage 6 · 电源地、EM/单孔审计与 IO Pin**：按目标 PDK DRM 查表核算金属线宽降额与高温（如 110°C / 125°C）折减；高流干线强制双孔/多孔，并对全网剩余单孔站做坐标与支路审计；用上层金属在边界齐平引出 Pin + Label。详见 [routing_guardring_em.md](references/routing_guardring_em.md)。
8. **Stage 7 · Calibre DRC / LVS / ERC / PEX 签核**：局部 DRC 必须 0 违规，芯片级密度与边界规则分列转交顶层；LVS `CORRECT`、ERC `0`；核销 PEX 全部 GID（含 `<noref>`）与 LVS 归约网数口径；递归校验 `.pex` / `.pxi` 依赖 SHA-256；只读查询 `cv~>markers` 查实 Virtuoso `lceExtract` Marker 真实根因。详见 [signoff_pex_postsim_review.md](references/signoff_pex_postsim_review.md)。
9. **Stage 8 · 独立目录配对前仿 vs PEX RCC 后仿**：在独立验证目录运行（不覆盖冻结基线），使用 64-bit Spectre（`-64`）；显式核对 Pre vs PEX 端口顺序差异、无重复负载、双稳态/迟滞电路加确定性复位前缀；完整跑直流/迟滞扫描、PVT 逐级延迟、小过驱动 Time-Walk、非对称源阻、高频 EM/IR 与瞬态噪声 RMS 抖动。详见 [signoff_pex_postsim_review.md](references/signoff_pex_postsim_review.md)。
10. **Stage 9 · 交付包校验与客观冻结决策**：产出同步的 Markdown 报告与全量 JSON 清单（参考示例见 [DIFF_AMP_DEMO_agent_review_manifest.json](examples/diff_amp_demo/DIFF_AMP_DEMO_agent_review_manifest.json) 与 [DIFF_AMP_DEMO_agent_review_report.md](examples/diff_amp_demo/DIFF_AMP_DEMO_agent_review_report.md)）；运行 [verify_review_manifest.py](scripts/verify_review_manifest.py) 自动核验 100% GID 覆盖、全部核心文件 SHA-256 与禁用措辞；缺项目限值一律标 `PENDING_SPEC`，并列呈现“冻结现版 vs `Rev2` 定向优化”量化对比交设计负责人拍板。

## Hard Engineering Redlines

- **绝不覆盖冻结基线**：一旦某版 GDS/CDL/PEX 通过签核，后续验证与后仿必须放独立目录；任何新改版严禁沿用旧版签核证据。
- **绝不自定合格线或夸大结论**：缺规格记 `PENDING_SPEC`；禁用无条件“彻底隔离”（须区分 LVS 虚层与物理 `DNW`）、“风险已清零”、“100% 等价”、“所有电气特性完全一致”；绝不将瞬态峰值电流直接比对 DC EM 限值；绝不用无噪声单次瞬态冒充 RMS 抖动。
- **绝不凭猜测解释告警或 Marker**：所有 LVS Warning 须查实 Pre vs PEX 扩散参数（`AS/AD/PS/PD/SA/SB/SD`），所有 `lceExtract` Marker 须实查 `cv~>markers` 的 `msg` 与 `bBox`，不得误归因。
- **绝不改动未授权目录或擅改共享标准单元**：远端仅操作用户授权工作目录；如发现共享标准单元问题，只记录影响范围与回归需求，未经明确许可不修改共享子单元。

## Quick Validation Checklist

交付或冻结前，依次确认以下全部检查通过：
- [ ] 本地与远端所有基线文件（含 `.pex` 和 `.pxi` 递归依赖）SHA-256 一致且未漂移；
- [ ] `verify_review_manifest.py` 校验通过（全量 PEX GID 匹配、无 `null` 后仿项、无禁用过满表述）；
- [ ] 明确区分“已实测通过”、“`PENDING_SPEC`”、“未执行可选门禁（如 `Cmin/Cmax`、Monte Carlo）”与“转交顶层项（芯片级密度/边界/金属填充后 PEX 回归）”；
- [ ] 冻结归档完成且远端会话结束时，提醒用户按需执行远端凭据登出/清理操作（如 `virtuoso-bridge logout`）。
