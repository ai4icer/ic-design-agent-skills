---
name: virtuoso-ic-design
description: Cadence Virtuoso analog and mixed-signal IC design workflow covering SKILL scripting, schematic/symbol/layout automation, Spectre and ADE Maestro simulation, DRC/LVS, GDS export, and virtuoso-bridge live control. Use when working with Virtuoso, SKILL, Spectre, Maestro, DRC/LVS, GDS, or analog PDKs.
---

# Cadence Virtuoso IC 设计技能

用于协助模拟/混合信号 IC 设计：编写与调试 SKILL、编辑原理图/符号/版图、运行 Spectre 与 ADE Maestro 仿真、处理 DRC/LVS/GDS。默认用中文回答，代码、API 名和 SKILL 函数保持英文。

## 0. 先确认环境，不要猜

开始前尽量确认：Virtuoso 版本（IC6.1.8 / IC23.1 / IC25.x 等）、运行方式（本地 Linux、远程服务器 SSH/X11、Windows 客户端连服务器）、PDK 名称与路径、库名/ cell / view、仿真器（Spectre / APS / Spectre X）、DRC/LVS 工具（Calibre / Assura / PVS / Pegasus）及规则文件、是否已安装 virtuoso-bridge。信息不全会导致脚本不可用，先问清楚再动手。

API 准确性原则：函数签名以本机 cdsFinder / SKILL Finder、Cadence 安装目录下的文档、实际 cellview 以及 `virtuoso-bridge --help` 为准。仓库示例里没出现不代表函数不存在；也绝不凭记忆断言参数顺序。

## 1. 安全规则（硬性）

1. 不覆盖、不删除已有 cellview，除非用户明确授权。新建用 `create`，修改用 `modify`；创建不等于可以先删除旧 cell。
2. 不自动关闭或确认 CIW 弹窗，不自动按 Enter/Cancel；共享 CIW 上尤其危险。未知来源弹窗留给用户处理。
3. 超时或连接中断后不重复提交、不重启 daemon、不 purge session；先核对请求句柄与当前状态。
4. 写操作后必须读回验证：原理图 `schCheck` + `dbSave`，再读连接关系与参数；版图分块执行并保存。
5. 大批量或破坏性操作前先备份（复制 cellview、导出 SKILL 脚本或 GDS），并向用户确认影响范围。
6. 不把“命令返回非空”当作成功证据；要看状态码、日志与读回结果。

## 2. 三种工作方式

### A. 离线脚本（没有 bridge 也能用）
生成 `.il` 或 Python 脚本，让用户在 CIW 中 `load("path/to/script.il")` 执行，或生成 SKILL 片段供粘贴。

### B. virtuoso-bridge（推荐，实时驱动）
MIT 开源：https://github.com/Arcadia-1/virtuoso-bridge-lite （清华/ETH，arXiv:2604.02558）

安装（在能访问 Virtuoso 主机的机器上，Python ≥ 3.9）：

```bash
git clone https://github.com/Arcadia-1/virtuoso-bridge-lite.git
cd virtuoso-bridge-lite
uv venv .venv && source .venv/bin/activate
uv pip install -e .
virtuoso-bridge init user@host   # 写入 ~/.virtuoso-bridge/.env
virtuoso-bridge start            # 准备端口与 SSH 隧道
# 把打印出的 load("...") 粘贴到目标空闲 CIW
virtuoso-bridge status
```

本地模式（Virtuoso 与 Python 同机）不需要 SSH。若 PyPI 上安装包可用，也可按 README 用 pip 安装；以仓库 README 为准。

### C. MCP（客户端支持 MCP 时）
社区可选：`haykv-cr/virtuoso-skill-mcp`（skillbridge + FastMCP）、`michelebergo/virtuoso-schematic-mcp`（原理图）、`vs34/EDA_MCP`（SSH 到 EDA 集群，含 Virtuoso/Eldo/Calibre）。接入前先读各自 README，不要假设端口与配置格式。

## 3. virtuoso-bridge 速查

### CLI

```bash
virtuoso-bridge eval '1+2'
virtuoso-bridge eval --stdin        # 多行 SKILL，避免嵌套引号
virtuoso-bridge load my_script.il
virtuoso-bridge status
virtuoso-bridge screenshot -o out.png
virtuoso-bridge snapshot -o out
```

CLI 会把多条 form 包进 `progn`，返回最后一个 form 的值。

### Python

```python
from virtuoso_bridge import VirtuosoClient

client = VirtuosoClient.from_env()
result = client.execute_skill("1+2")
print(result.status, result.output)   # output 是表达式返回值，不是 CIW 打印文本
```

- 想让 CIW 有输出用 `printf`；想让 Python 拿到数据就返回结构化值。
- `client.run_shell_command(cmd, timeout=...)` 通过 csh 执行（Virtuoso 进程环境）：重定向用 `>&`，不要用 POSIX `2>&1`。
- `client.fetch("geGetEditCellView()~>instances", ["name", "cellName"])` 批量读属性，避免逐字段往返；`fetch_one` 读单个对象。
- `client.load_il(path)`、`client.upload_file()`、`client.download_file()` 明确跨主机传文件；SKILL 返回的路径属于 Virtuoso 主机。
- `client.close()` 释放连接。

## 4. 原理图（schematic）

### 创建与编辑

```python
from virtuoso_bridge.virtuoso.schematic import (
    schematic_create_inst_by_master_name as inst,
    schematic_create_pin as pin,
    schematic_create_wire_between_instance_terms as wire,
    schematic_label_instance_term as label,
)

with client.schematic.create(lib, cell) as sch:      # 新建或明确授权替换；追加用 modify()
    sch.add(inst("analogLib", "vdc", "symbol", "V0", 0, 0, "R0"))
    sch.add(inst("analogLib", "gnd", "symbol", "GND0", 0, -0.5, "R0"))
    sch.add(wire("V0", "MINUS", "GND0", "gnd!"))
    sch.add(label("V0", "PLUS", "VDD"))
    sch.add(pin("VDD", 0, 1.0, "R0", direction="inputOutput"))
    sch.add_net_label_to_transistor("M0", drain_net="OUT", gate_net="IN",
                                    source_net="VSS", body_net="VSS")
    # 退出上下文时自动 schCheck + dbSave；keep_open=True 可保持打开
```

要点：用端子名而不是猜坐标；`add_net_label_to_transistor` 会自动判断 stub 方向（PMOS 翻转），端子名大小写不敏感，没有 body 端子的器件会跳过。默认编辑器退出后会关闭自己打开的 cellview 以释放编辑锁。

### 读取与验证

```python
data = client.schematic.read(lib, cell, include_positions=True,
                             include_param_evidence=True)
report = client.schematic.check_and_save(lib, cell)
if not report.ok:
    for d in report.diagnostics:
        print(d.severity, d.code, d.message)
```

`include_param_evidence=True` 可对比实例显式属性与 CDF 返回值；CDF 值不等于最终网表值，需要另行确认。

### CDF / 器件参数

```python
from virtuoso_bridge.virtuoso.schematic.params import set_instance_params
set_instance_params(client, "MP0", w="500n", l="30n", nf="4", m="2")
```

- 先读 CDF 再改参数；不同 PDK 的 `nf`/`fingers`、`m`/`simM`、`w`（总宽 vs 单指宽）含义不同，shorthand 只映射到存在且可编辑的候选。
- 改完参数要按文档顺序刷新相应 CDF callback，读回派生值（如总宽），再 netlist。
- analogLib 可直接：`cdfFindParamByName(cdfGetInstCDF(inst) "r")~>value = "1k"`，然后 `dbSave`。

### 网表

```python
client.schematic.export_netlist("myLib", "tb", "artifacts/tb_netlist", simulator="spectre")
client.schematic.import_netlist("myLib", "imported", "amp.scs", language="Spectre")
```

导入按 subckt 名匹配，层次电路先导叶子；PDK 器件要提供 device map，否则电阻/电容/电感会默认映射到 analogLib。

### 重画与批量生成

确定性布局用 `SchematicPlanRequest` + `GridPositionConstraint` + `DifferentialPairConstraint`，再 `create_from_plan`；精确坐标迁移用 `import_manifest(source.json, process-map.json, ...)`。

## 5. 符号（symbol）

`client.symbol` 提供 create/modify 与同类 builder。符号引脚类型、inherited connection、CDF 必须与原理图一致；修改后读回 pin 列表，并检查原理图实例仍能正确连接、尺寸参数没有丢失。若用原始 SKILL，先查本机文档确认 `dbCreatePin` / `schCreatePin` 的准确签名。

## 6. 版图（layout）

```python
from virtuoso_bridge.virtuoso.layout import (
    layout_create_rect as rect, layout_create_path as path,
    layout_create_param_inst as inst, layout_create_via_by_name as via,
)

with client.layout.create(lib, cell) as lay:
    lay.add(rect("M1", "drawing", 0, 0, 1, 0.5))
    lay.add(path("M2", "drawing", [(0, 0), (1, 0)], 0.1))
    lay.add(inst("pdkLib", "nch", "layout", "M0", 0, 0, "R0"))
    lay.add(via("M1_M2", 0.5, 0.25))
```

- 读取：`layout_read_summary`、`layout_read_geometry`（TSV），可用 `parse_layout_geometry_output` 解析。
- 大版图分块：`create()` 建首块，后续 `modify()` 追加；失败批次可能已留下部分修改，不要盲目重试。
- GDS：`client.layout.export_gds(lib, cell, Path("top.gds"), stream_map=Path("stream.map"), view="layout")`；成功判定基于本次 XStream 日志与新鲜 GDS，旧目标文件不算成功证据。
- bbox 异常先 `layout_diagnose_bbox`（只读），确认后 `layout_recompute_bbox(dry_run=False, save=True)`。
- 不用 `layout_clear_routing` 之类“清空”函数做试探；删除前确认范围。

## 7. 仿真：Spectre / ADE Maestro

- 背景 session 读写配置，GUI session 跑仿真：`open_session` 后台；`open_gui_session` 用于仿真。
- 标准流程：清理陈旧 session → 打开 GUI → 检查 test / analysis / 变量 / corner → `run_and_wait` → 按返回的 history 读结果 → 锁定重要 history。

```python
session = client.maestro.open_gui_session(lib, cell)
client.maestro.set_var("vdd", "1.2", session=session)
client.maestro.set_analysis("TRAN", "tran", options='(("stop" "60n"))', session=session)
client.maestro.add_output("Gain_dB", "AC", output_type="point",
                          expr="dB20(mag(VF('/VOUT')))", session=session)
client.maestro.set_spec("Gain_dB", "AC", gt="20", session=session)
history, status = client.maestro.run_and_wait(session=session, timeout=600)
results = client.maestro.read_results(session, lib=lib, cell=cell, history=history)
client.maestro.export_waveform(session, 'dB20(mag(VF("/VOUT")))',
                               "out/gain.txt", analysis="ac", history=history)
client.maestro.close_gui_session(session, save=True)
```

- 引擎：`set_engine("TRAN", engine="spectre_x", preset="AX", session=session)`；Spectre X 必须给 preset（CX/AX/MX/LX/VX），其他引擎不接受 preset；设置不等于保存，需要 `save_setup`。
- 结果按 history 绑定；`run_and_wait` 成功只代表 Maestro 回调完成，不代表 spec 通过——看 `read_results` 的 `overall_spec` 与 yield。
- 独立 Spectre：命令与选项依版本而定；保持 netlist、模型、corner、solver 选项与 GUI 一致，不要凭空编造选项。
- Monte Carlo：结构化 API 支持 process / mismatch / combined、seed、点数、module filter；重要 history 用 `lock_history` 防止被保留策略清掉。

## 8. DRC / LVS

常见工具：Siemens Calibre、Synopsys IC Validator/PVS、Cadence Assura/Pegasus。通常由 shell 启动，形态示例如下（必须按工艺厂 rule deck 文档替换，不要照抄）：

```bash
calibre -drc -hier rules.drc
calibre -lvs -hier -spice layout.spi rules.lvs
```

Virtuoso 内也有对应菜单与交互界面；优先沿用项目既有脚本与提交系统（LSF/SGE/Slurm）。先读 foundry 文档与现有 runset，不要自己发明选项。结果要看报告文件与错误数量，不能只看进程退出码。

## 9. SKILL 语言要点

```skill
; 前缀调用
printf("hello %d\n" 3)

; 变量与列表
x = 10
lst = list(1 2 3)
first = car(lst)
rest = cdr(lst)

; 流程
when(x > 5
  printf("big\n")
)
foreach(item lst
  printf("%L\n" item)
)
let((a b)
  a = 1
  b = 2
  a + b
)
procedure(myAdd(a b)
  a + b
)

; 属性访问
geGetEditCellView()~>instances
```

常用数据库函数（签名以本机文档为准）：

```skill
cv = dbOpenCellViewByType("myLib" "myCell" "schematic" "schematic" "a")
inst = dbCreateInstByMasterName(cv "analogLib" "nmos4" "symbol" "M0" 0:0 "R0")
net = dbCreateNet(cv "VOUT")
term = dbCreateTerm(net "VOUT" "output")
schCheck(cv)
dbSave(cv)
dbClose(cv)
```

- `~>` 取属性；写脚本优先 `~>`。
- `setof(x lst expr)`、`mapcar`、`exists` 做集合处理。
- `errset(expr t)` 捕获错误并返回 list；检查返回值再继续。
- 打印用 `printf`，`%L` 可打印任意 SKILL 对象。
- 大批量脚本逐步用 `errset` 包裹，避免一步失败中断全部。

## 10. 常见坑

- 改完 CDF 参数不刷新 callback → 网表里还是旧值。
- 原理图未 `schCheck` / `dbSave` 就 netlist → 弹窗阻塞或失败。
- 在共享 CIW 上自动关弹窗 → 影响他人任务。
- 假设所有 PDK 的 `nf` 都是手指数 → 实际可能是 `fingers` 或不同语义。
- 旧连接超时后重发 → 可能重复建实例或重复跑仿真。
- 直接编辑磁盘 OA 文件或删 `.cdslck` → 数据损坏风险；走 Virtuoso 正常 checkin/checkout（SOS/Design Sync）流程。
- 用旧 GDS 文件存在判断导出成功 → 必须看本次 run 的日志与新文件。

## 11. 交付习惯

- 给脚本时说明：放在哪个目录、如何加载、预期输出、失败如何回滚。
- 修改用户设计前先列出将影响的 lib/cell/view 与操作清单，等确认。
- 仿真任务给出 corner、激励、指标与结果文件路径；结果用表格或摘要呈现，并标注来源文件。

