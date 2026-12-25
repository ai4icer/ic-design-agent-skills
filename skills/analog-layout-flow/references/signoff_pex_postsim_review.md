# Stage 7–9：Calibre 签核、配对 PEX 后仿与 Agent Review 闭环参考

## 1. Calibre DRC / LVS / ERC / PEX 签核与口径核销

### 1.1 冻结基线与递归依赖 SHA-256
- 签核产物集中保存于独立冻结基线目录（如 `calibre_<cell>/`），**冻结后严禁覆盖写入**。
- 递归扫描 `*.pex.netlist` 中的全部 `.include` 语句，对 **6 类核心文件**全部计算 SHA-256：
  1. 顶层 GDS；
  2. 源 CDL 网表；
  3. PEX 主网表（`*.pex.netlist`）；
  4. PEX 电阻依赖文件（`*.pex.netlist.pex`）；
  5. PEX 电容依赖文件（`*.pex.netlist.<cell>.pxi`）；
  6. 版图重建脚本（`.il`）。

### 1.2 DRC 分层处置与顶层责任
- 全部模块级局部规则必须为 `0`。
- 对芯片级规则**严格分列两类，并写清顶层负责人与验收节点**：
  - **金属/多晶密度类**（芯片级最小/最大密度窗口规则）；
  - **芯片边界/密封环类**（芯片级边界图形包围与密封环规则）。
- **重要原则**：团队既往模块先例不能代替本项目的正式豁免；顶层加装边界图形、密封环与 Dummy Metal Fill 后，必须重跑全芯片 DRC 归零，并**基于最终金属填充态重新提取 PEX 回归模块关键性能**。

### 1.3 LVS / PEX 全量网数口径核销 & `lceExtract` Marker 实查
- **PEX 全量 GID**：按原始 GID `1..N` 保存 `*.pex.report` 中**每一条记录**（包含全部具名网与全部 `<noref>` 内部网，绝不覆盖同名），并解释 `PEX 总 GID` → `原理图源网数` → `LVS 归约后网数` 的精确差额（如折弯电阻串联中点 `<noref>` 与 LVS 串联器件归并吸收节点）。
- **Virtuoso `lceExtract` Marker 实查**：通过只读 SKILL 遍历 `cv~>markers` 提取每条 `mk~>msg`、`mk~>shortMsg`、`mk~>bBox`（剔除 `msg=nil` 的画布对齐标尺），核实真实对象（例如标准单元隐式衬底端未画物理 Pin，而非凭猜测误归因）。**严禁擅自修改共享标准单元**；如确需改动，须列出受影响的全部上层模块及回归清单。

---

## 2. 独立目录配对前仿 vs PEX RCC 后仿（Stage 8）

### 2.1 网表搭建 5 条防翻车检查
1. **独立验证目录**：例如 `calibre_<cell>_verify/postsim/`，保留全部 `sim.scs`、`spectre.log`、`psf/tran.tran.tran` 与汇总 JSON。
2. **64 位 Spectre**：在现代 MMSIM/Spectre 环境下显式使用 `spectre -64`，防止默认 32 位模式触发配置文件或内存寻址错误。
3. **核对 Pre vs PEX 端口顺序**：分别比对官方测试台前仿 `.subckt` 与 `*.pex.netlist` 的 `.subckt` 端口顺序，按各自真实次序实例化。
4. **防重复负载与防错探针**：同场配对 `X_PRE` 与 `X_POST` 共用相同激励与负载电容 `C_LOAD`，**绝不额外手工叠加互耦电容**；解析 PEX 节点波形时使用精确节点前缀（如 `X_POST.N_<STAGE>_`），防止子串模糊匹配命中其他内部节点。
5. **双稳态/迟滞电路复位前缀**：若初始输入基线落在迟滞死区内，后仿初态易锁存导致触发边沿丢失（`null`）；须在测试脉冲前段加入确定性复位脉冲使 Pre/Post 初态一致。

### 2.2 标准 5 类测试矩阵（按电路类型裁剪）
| 编号 | 测试项 | 必测指标 | 注意事项 |
|---|---|---|---|
| **Exp 1** | 慢扫直流/阈值与多档位（Ramp/DC） | 翻转阈值、迟滞宽度、中点误差、翻转次数（无抖振） | 覆盖全部控制码与偏置边界，确认单调无振荡 |
| **Exp 2** | 脉冲/瞬态与 PVT + 逐级延迟 | `tpd_LH/HL`, `tr/tf`, 各级过零时间与差分斜率 | 覆盖标称、`FF/SS` 工艺角与温度/偏置边界；定位延迟增量主贡献级 |
| **Exp 3** | 小过驱动 Time-Walk / 灵敏度 | 多档过驱动下的传播延迟与总 Time-Walk | 检查漏触发、误触发 |
| **Exp 4** | 非对称源阻 & 高频 EM/IR | 源阻引入的额外延迟差；高频工作下 `Iavg/Irms/Ipeak`、FWHM、占空比、最远端静止/翻转 IR Drop & 地弹 | 覆盖标称与最坏大电流角（如 `FF`/低温/高偏置） |
| **Exp 5** | 瞬态噪声 RMS 抖动（`trannoise`） | `mean_tpd`, `rms_jitter`, `min/max`, 有效触发样本数 | 明确记录 `noisefmax`、随机种子、`N` 次样本；严禁无噪声仿真冒充抖动 |

同时明确列出尚未运行的可选门禁（如 `Cmin/Cmax` 角 PEX、Monte Carlo 局部失配统计、3D 衬底耦合模型）。

---

## 3. Agent Review 交付包与复审闭环规范（Stage 9）

1. **三件套交付**：
   - `archive_v1_*/`（如系复审改版，保留原报告与 JSON 对照）；
   - `<cell>_agent_review_manifest.json`（全量机器可读事实包，含 `pex_report_all_gids`、`artifact_hashes_sha256`、`postsim_verification`、`action_closure_matrix`、`freeze_decision`）；
   - `<cell>_agent_review_report.md` 及（复审时）`<cell>_review_response_and_verification.md`。
2. **标准 9 列后仿交付表**：`工况 | 指标 | 前仿 | 后仿 | 差值 | 限值 | 裕量 | 结论 | 证据路径`。缺少项目明确指标时，限值填 **`PENDING_SPEC`**，绝不自设合格线。
3. **自动化校验脚本**：交付前运行 [verify_review_manifest.py](../scripts/verify_review_manifest.py) 做一键断言校验，确保零漏网、零哈希错配、零空值、零禁用过满措辞。
4. **客观呈现冻结 vs `Rev2` 决策**：并列呈现“保留当前基线冻结”与“定向 `Rev2` 优化（量化收益与面积/回归代价）”，由设计负责人拍板后登记正式冻结记录，并在全部远端会话结束时提醒执行凭据登出清理。
