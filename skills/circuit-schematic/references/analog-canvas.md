# Analog Canvas 协议速查（源码核对 + 已上机实测）

来源：`cascode-ai/analog-canvas`（AGPL-3.0），逐文件核对：
`docs/agent/shared/authoring.md`、`packages/agent-adapter/src/schema.ts`、
`packages/agent-adapter/src/authoring-command.ts`、
`packages/agent-adapter/src/agent-authoring-catalog.generated.ts`。

## 0. 本机已实测的完整链路（2026-11-18）

环境：MCP `0.17.119`，origin `https://analog-canvas.tokenzhang.com`，Node v24。

```
open_canvas({})                 → CANVAS_APPROVAL_PENDING（浏览器点 Allow Agent access）
open_canvas({taskRef})          → ok, authorization:"active", projectRead:"ready"
circuit_place([place-component…]) → revision 0→1，placed:[5]，diagnostics 8
inspect({target:{kind:"pins"}})  → 每个引脚的 gridLanding
circuit_wire([connect ×4])       → revision 1→2，resolvedRoutes 4 条，diagnostics 8→0
verify({expectedNetlist, details:true}) → topology:"equal"
render / export_file(png) / circuit_view(fit-document)
```

实测中踩到、并且**只有真跑才会暴露**的两点：

1. **地符号会变成 Cell Pin `vss`**。`ground` 放在 Cell 里不会接到全局 `0`，而是生成一个叫
   `vss` 的端口。写 `expectedNetlist` 时用 `vss`，不是 `0`；否则 `scope` 与 `connection` 双双报差异。
2. **`.subckt` 的端口是空格分隔，没有括号**。写成 `.subckt dut (in out)` 会被当成一个名叫
   `(in out)` 的端口，`verify` 报 `interface` 差异。正确写法：`.subckt dut vss in out`。

这条教训的价值：`verify` 的差异**逐条可读**，`different` 不一定是接错，先看 `expected`/`actual`
两列再改图。

## 1. 安装（已验证的路径）

| 项 | 值 |
| --- | --- |
| 清单 | `GET /api/agent/mcp-manifest.json`（版本、Node 要求、归档 SHA-256 都在里面） |
| 版本 | `0.17.119`，要求 Node `>=24.0.0` |
| 包名 | `@analog-canvas/mcp-server`（**未发布 npm**） |
| 归档 | 站点 `/downloads/mcp/...-0.17.119.tgz`；GitHub Releases 有同一份 |
| SHA-256 | `a055fda458df59e11297036be8a69bf0635663ec62ef8181a9953e197464e061` |
| 本地部署路径 | `<local-mcp-dir>/package/bin/analog-canvas-mcp.mjs` |

通用 MCP 客户端注册方式：在客户端 MCP 配置（如 `mcp_config.json` 或平台等效配置）中新增一条 stdio 服务，配置 `command`（Node `>=24`）、`args`（指向上述 entry 路径）以及环境变量 `ANALOG_CANVAS_API_URL`。修改前先备份配置；重启客户端或开启新会话后工具生效。

> 安装成功后 `connection_status` 仍显示 `unpaired` 是正常的：安装 ≠ 配对。配对必须由人在
> 浏览器点一次授权（`open_canvas` 会等他）。

## 2. 运行时词汇


## 传输与版本

```
apiVersion: "3.0"        AGENT_API_VERSION
snapshotVersion: "3.0"
```

HTTP 的 Circuit 资源只有四个操作：`capabilities` / `snapshot` / `transact` / `render`。
`verify`、`inspect`、`circuit_*` 是 **MCP 适配器**的工具，不是 HTTP 操作。

## transact 请求（唯一写入口）

```ts
{
  apiVersion: "3.0",
  requestId: StableId,
  operation: "transact",
  documentId: StableId,
  transactionId: StableId,
  expectedRevision: int >= 0,
  expectedStructureRevision?: int >= 0,   // 有 structureEdits 时必填
  dryRun?: boolean,
  // 以下六选一，且只能有一个：
  edits? | wireIntent? | semanticIntent? | structureEdits? | command? | actions?
}
```

违反"六选一"直接被 schema 拒。`structureEdits` 缺 `expectedStructureRevision` 也被拒。

## 动作（command / actions 里的 kind）

放置：`place-components`（数组 + `pinAnchors` + `terminalDirections` + `displays`）、
`place-cell`、`place-existing`。

几何：`transform`（translate/rotate/mirror）、`copy`、`align`、`detach-move`、`unplace`、
`move-junction`、`arrange-instances`、`reset-cell`（`clear-drawing`/`reset-placement`/`reset-body`）。

连接与标签：`route-net`、`disconnect-pin`、`set-no-connect`、`set-net-label`、`expand-net-labels`、
`add-text`、`set-text`、`move-annotation`、`arrange-labels`、`apply-label-preset`、
`add-power-rail`、`extend-power-rail`。

属性：`set-properties`（参数/供电/端子/控制/形状/放置）、`set-model`、`set-instance-display`、
`set-display-alias`、`set-port-direction`、`set-vdd-mode`、`set-mos-bulk-default`、
`remove-cell-terminal`。

层级：`create-cell`、`rename-cell`、`delete-cell`、`set-top-cell`、`make-unique-cell`、
`replace-cell`、`flatten-instance`、`cell-from-selection`、`bind-cell-parameter`、
`rename-cell-parameter`、`set-cell-parameter-default`、`remove-cell-parameter`、
`rename-cell-terminal`、`set-cell-symbol-pins`、`set-cell-pin-order`、
`set-cell-symbol-size`、`set-cell-symbol-artwork`。

批量：`batch { commands: [...] }` —— 一个事务、一个 Undo，无部分提交。

**`vdd` 不是符号资产**：`add_instance` / `set_instance_symbol` 用 `vdd` 会被拒，要求改用
`add_power_rail`（schema.ts 里写死的 superRefine 规则）。
**Cell 接口与符号的编辑必须包在 `structureEdits` 里**，放进顶层 `edits` 会被拒。

## 实例放置请求的两个字段形状（已核对的部分）

`place-components` 的 `instances` 是 `InstancePlacementRequest[]`（schema 定义在
`packages/model`，本 skill **没有逐字提取**），但下面这些是确定的：

- 每个实例可带 `reference`；不给则取下一个空闲名（`R1`、`X2`）。
- `displays` 按新实例 ID 给 `{showReference?, showValue?}`；不给时只显示名字。
- `pinAnchors` 按新实例 ID 给 `{pinName, position}`：用这个引脚的落点反解原点，
  保持旋转/镜像；**不产生隐式连接**。
- `terminalDirections` 按新实例 ID 给方向。

## 修订与错误

| 情况 | 正确动作 |
| --- | --- |
| 修订过期 / `STATE_CHANGED` | 重读、重新规划；**不许改个修订号重放旧载荷** |
| 响应不确定 | 用**完全相同的** envelope（IDs/修订/载荷）重试 |
| schema 被拒 | 改载荷、换新 ID |
| `ACTION_COMPILE_FAILED` | `error.issues[]` 逐条给出 `actionIndex`/`actionKind`/`message`/`dependsOn` |
| `ACTION_BATCH_NOT_ATOMIC` | `error.calls[]` 给出该拆成哪几次调用、每次含哪些 action 下标 |

成功回执含：`applied`、`revision`、`proposedRevision`、
`diff{editKinds, changedObjectIds}`、`diagnostics[]`、`diagnosticDelta{added,removed}`、
`resolvedRoutes[{routeId, polyline}]`、`projectStructure{changedDocumentIds,...}`。

**`resolvedRoutes` 是唯一能证明"线真的落在那"的运行时数据**；别用图片推断。

## 符号几何（来自生成目录，y 向下）

`symbolId` 共 84 个。常用器件的真实数据：

| symbolId | 引脚（局部坐标，y 向下） | 参数默认 |
| --- | --- | --- |
| `resistor` | `1 (0,-20)` `2 (0,20)` | `value=1k` |
| `capacitor` | `1 (0,-20)` `2 (0,20)` | `value=1p` |
| `inductor` | `1 (0,-30)` `2 (0,30)` | — |
| `diode` | `A (-20,0)` `K (20,0)` | — |
| `nmos` | `D (10,-20)` `G (-20,0)` `S (10,20)` `B (20,0)` | `w=1u l=150n nf=1 m=1` |
| `pmos` | `D (10,20)` `G (-20,0)` `S (10,-20)` `B (20,0)` | 同上 |
| `npn` | `C (0,-20)` `B (-30,0)` `E (0,20)` | `m=1` |
| `opamp` | `IN+ (-40,10)` `IN- (-40,-10)` | `gain=1e6 vhigh=VDD vlow=VSS` |
| `ground` | `0 (0,-10)` | — |
| `named-ground` | `P (0,-10)` | — |
| `vdd-port` | `P (0,20)`（labelVisibility: hidden） | — |
| `port` | `P (0,0)` | — |
| `port-filled` | `P (0,0)`（"Bias Voltage Port"） | — |

要点：

- **nmos 的 D 在 y=-20（上），S 在 y=+20（下）**；pmos 相反。这与 y 向下一致。
- `nmos`/`pmos` 默认变体是 `textbook-3terminal`：隐藏 `B`，另有辅助脚
  `B at (-4,0) landing (0,0)` —— 衬底要走 `via`，不是普通引脚。
- `vdd-port` 的标签默认不显示；`named-ground` 用于 VSS/AGND 这类非 0 地。
- 全部坐标是**整数栅格**，旋转按 `(x,y)→(-y,x)` 每 90° 顺时针，再镜像。

完整机读版：`references/canvas-catalog.json`（从生成文件解析；解析源被截断，
只收录 15 个符号，`voltage-source` 等条目不完整，见文件内 `note`）。

## RNL 0.4（文件级交接）

Canvas 只读 0.4；公开 `rnl` 工具还是 0.3，只能靠导入校验。

```
* @RNL(type="header") { @USE-PACKAGE(name="rnl-std-all", version="0.4"); @VERSION("0.4")}
```

- 单位是**栅格步**，1 步 = 10 Canvas 单位，y 向上（与目录里的 y 向下相反，注意换算）。
- 未旋转符号的引脚（RNL 文档口径，与目录一致）：NMOS `d(0,2) g(-3,0) s(0,-2)`；
  PMOS `d(0,-2) s(0,2)`；R/C/L `(0,2)(0,-2)`；运放 `inp(-4,1) inn(-4,-1) out(3,0)`。
- 记录：`#M1 @PLACE(x,y)`、`%j = (x,y)` + `$JUNCTION @ATTACH %j`、
  `&x @WIRE {#M3:1 %j #M1:1}`、`$IO_PORT`/`$GROUND`/`$SUPPLY`/`$NET_LABEL`。
- 导入后看 `source.diagnostics`：`RNL_IMPORT_RNL_ERROR`（文件:行）、
  `RNL_IMPORT_WIRE_WRONG_NET`、`RNL_IMPORT_WIRES_OVERLAP`、`RNL_IMPORT_UNPLACED`、
  `RNL_IMPORT_LAYOUT_HINT`。

**本 skill 不提供 RNL 发射器**：语法能核对，但本机无法导入验证，不产出不可验证的东西。
