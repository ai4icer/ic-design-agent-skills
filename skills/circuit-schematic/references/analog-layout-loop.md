# 模拟版图闭环（AI 驱动）

来源与证据等级：

| 来源 | 类型 | 证据等级 |
| --- | --- | --- |
| B站《让AI画模拟电路版图》BV1Pxxr6oE2A（我的模拟电路世界） | 视频简介 + 公开元数据 | 视频**充电专属、无字幕**，本机未观看；只采用简介原文 |
| `opencad-abu/SiCo`（GPL-3.0） | 公开源码子集 | 已读 README：Virtuoso DRC/LVS/RCE/MTS 流程封装 |
| 公众号《Codex 自动设计流片 28nm LDO》 | 二手文章 | 只引其结论，未核原文 |
| `ICLayout-Bench`（PyPI） | 项目描述 | netlist→GDS、冻结字节上独立跑 DRC/LVS/PEX/后仿，支持多种 AI Agent 客户端 |

## 视频公开的流程与结果（简介原文）

> 从给出原理图、桥接设计环境开始，一边检查版图，一边讨论器件摆放、保护环、金属布线和通孔连接，
> 再通过 DRC、LVS、寄生提取以及前后仿真，不断发现问题、修改版图、验证结果。
> 经过 **21 轮迭代**，前仿增益 ≈ **53.19 dB**，后仿 ≈ **53.11 dB**，相差 **0.09 dB**。

一句话读出三层：

1. **不是"一键生成"**，是"人工判断 + 工具操作 + 仿真验证"的循环；
2. **瓶颈在检查项**（摆放/保护环/布线/通孔），不在画图本身；
3. **完成判据是可对账的数字差**，不是"图看着对"。

## 可复用的闭环（把 21 轮抽象成状态机）

```
原理图（含尺寸）
  → 环境桥接（Virtuoso/PDK/Calibre 可用性）
  → 版图初稿（器件摆放 → 保护环 → 金属 → 通孔）
  → DRC 清零
  → LVS 一致
  → 寄生提取（RC / DSPF）
  → 后仿（用同一份 testbench + 提取网表）
  → 与后仿对账：Δ(指标) 是否在规格内
  → 不达标：定位是寄生/匹配/供电/边界问题 → 改版图 → 回到 DRC
```

**每轮只允许一个变量。** 同时改摆放和布线，后仿恶化时无法归因。

## 验收门（缺一条就不算完）

| 门 | 判据 | 反面 |
| --- | --- | --- |
| DRC | 违规数 = 0 | 「只剩几个 marking 错」= 没完 |
| LVS | 网表一致 | 用短接/降级器件骗过 = 假通过 |
| PEX | 提取网表 + 寄生报告 | 只提电容不提电阻 = 低估 |
| 后仿 | 与后仿同 testbench | 后仿偷偷加补偿电容 = 造假 |
| 对账 | Δ 在规格内并写明 | 只报后仿一个数 = 无法判断 |

**最后一条最容易被糊弄。** 视频给的 0.09 dB 就是一个可复算的差值——这是它作为证据的全部价值。

## 从公开案例里读到的高频坑

1. **core 里留了不存在的理想件**：几百 pF 的片上补偿/负载电容，仿真好、版图不可能。
   边界必须写死：多少电容允许在 core（且必须用真实 MOM 并进 LVS/PEX），多少只属于 testbench/pad-side。
2. **schematic 和 layout 各说各话**：LVS 过了但器件尺寸/数量对不上，是 netlist 绑定问题。
3. **后仿 testbench 偷偷补件**：不允许在 post-PEX 网表上再挂一个"假补偿"。
4. **面积/利用率是滚动指标**：200×1000 → 200×800 → 200×700 → 197×636 µm²，每轮都要报。

## 落地前环境检查清单

| 需要 | 核对要点 |
| --- | --- |
| Virtuoso + OpenAccess | 确认远端或本地 EDA 主机 SSH、Bridge 与 CIW 均已连通 |
| PDK 器件库 | 确认工艺库路径、版本与权限就绪（勿将商业 PDK 提交到代码仓库） |
| Calibre / Quantus / StarRC | 确认物理验证与寄生提取工具可用、许可证正常 |
| DRC 结果解析 | 解析 `*.drc.summary` / `*.drc.results`，按类别与坐标归类 |
| 版图编辑 API | 通过 Virtuoso Bridge 或受控 MCP 接口执行，保留修订检查 |
| 版图评测基准 | 可按需接入 `ICLayout-Bench` 等离线/冻结网表评测工具 |

**原则：在 VM/PDK/Calibre 三件套未就绪前，只产出协议、检查清单与可复现脚本，不宣称“已完成版图签核”。**

## 与画原理图的分工

| 阶段 | 验收物 | 本 skill 覆盖 |
| --- | --- | --- |
| 原理图 | 结构网表一致（`topology:"equal"`） | ✅ 通道 A/B |
| 版图 | DRC=0、LVS 一致、Δ后仿 | 仅提供协议与验收门（需外部 EDA/PDK 环境） |

先有原理图，再谈版图。**原理图没到 `equal` 就去做版图，等于在错的地基上盖楼。**

## 附：CoLayout 的「操作区」协议（MIT，`zyc649/CoLayout`）

它是 Windows 本地客户端 + 与 Virtuoso 协作的版图画布，**底层用的就是本机已装的
`virtuoso-bridge-lite`**（固定上游提交 + Windows 兼容补丁）。人定布局并框出操作区，
Agent 只在被授予的区域内连线。以下为文档口径（我读的是 docs，不是源码）。

### Agent API 形态

- **不是 MCP**：`127.0.0.1` 上带 token 的 HTTP，令牌发布在 `agent-connection.json`。
- `POST /call`，body **恰好** `{tool, arguments, request_id, client_id}`。
- 幂等键 = `client_id + request_id + 同一 body`。**超时不换 ID**，保持 pending 直到对账。
- 先 `claim` 拿 session token，每个并行执行者用独立 client 身份。

### 十件工具

| 工具 | 作用 |
| --- | --- |
| `workspace` | 状态、显式存档保存/加载 |
| `reference_cases` | 只读参考案例 |
| `process_configuration` | 工艺需求查询/提案；**无批准权** |
| `claim_region` | 独占一个操作层 |
| `inspect_region` | 本区几何、规则、连通、原理图参考 |
| `edit_region` | 校验后采用编辑批次（边界/PIN/保护环/布线豁免） |
| `route_region` | **默认关闭**，人在工艺库勾选后才开放 |
| `check_region` | 本地支持的 DRC + 连通检查 |
| `capture_region` | 区域只读截图（不动人的视角） |
| `server_drc_region` | 服务器区域检查 |
| `release_region` | 释放/交接；证据通过后才标完成 |

### 约束模型（比"让 Agent 画整张版图"高明的地方）

1. **区域独占**：一个操作层同时只给一个 Agent；兄弟区可并行，父区只碰直接子区外框与接口。
2. **修订绑定**：`edit_region` 必须提交 `expected_revision` 和真实对象 ID；
   **不允许用全局 revision 覆盖本区的过期输入**。
3. **PIN 三段式**：方位 PIN 先搭主体 → 收紧操作区 → 转固定 PIN → 真实引出。
   "虚拟 PIN 标记不会凭空产生金属"。
4. **收紧几何**：按内容与直接子区 PIN 外形，各轴留最大 PIN 的一半 + 10%（至少一个制造网格），
   向外取整；**只在原框内收缩**，不移动原生几何。
5. **两级检查**：本地检查是受支持的**子集**（只查公开目标与已支持材质，不抽全器件内部电路），
   服务器 DRC 用含本地修改的原生私有副本。**完成要求"当前全区两项证据均通过"**。
   人批准的过滤对 UI/API/服务器验收都生效，但**不能豁免本地物理错误**。
6. **黑盒层次**：真正的原生层次只开放公开 PIN，可按指定金属层设**局部布线豁免**，不开放内部编辑。
7. **同步是人的动作**：Agent 的 `workspace save` 只生成快照，**不会自动同步 Virtuoso**。

### 三套系统放到一起看

| | Analog Canvas（原理图） | CoLayout（版图） | 视频里的 21 轮 |
| --- | --- | --- | --- |
| 编辑粒度 | 类型化动作 + 事务 | 区域 + 工具调用 | 人工推动 |
| 并发保护 | `expectedRevision` | `expected_revision` + 区域独占 | 无 |
| 幂等 | requestId + 相同 envelope | client_id+request_id+body | 无 |
| 完成判据 | `topology:"equal"` | 本地 + 服务器两类证据 | Δ前仿/后仿 |
| 共同点 | **限定写域、显式修订、可核对证据** | 同左 | 人工兜底 |

结论只有一句：**凡是要 Agent 改工程数据，先给它边界和修订号，再给它验收口。**
三者独立演进却收敛到同一套，这不是巧合。

### 源码级：`agent_tools/contract.py` 里的防绕过设计

以下不是文档措辞，是 pydantic 模型里的硬约束（已读源码）。

| 设计 | 代码证据 | 意图 |
| --- | --- | --- |
| 未知字段直接拒 | `model_config = ConfigDict(extra='forbid')` | 堵掉"多加一个字段试试" |
| 参数按 action 条件校验 | `@model_validator(mode='after')`：`save/load` 必须给 `expected_document_id` + `expected_revision`；`path` 只许 `load` 用、`name` 只许 `save` 用 | 不许"顺便"把参数用在别的动作上 |
| 提案不能自批 | `submit creates a proposal`（带 `proposal_id` 直接报错）；工具描述写明「仅 UI 可以批准、验证并启用，API 没有 approve」 | 提交权与批准权分离 |
| **DRC 排除项不可由 Agent 选** | `exclude_categories` 描述：「非空值不授予额外豁免。过滤和验收仅使用人端工艺设置」 | 被验收方不能配置验收口 |
| 「显示已豁免」不影响判定 | `include_waived`：「只改变列表，不改变 passed 或完成验收」 | 看见 ≠ 通过 |
| 报告截断只能提上限 | `result_limit`：「报告截断时显式提高后重新 start，**不改变工艺规则**」 | 提高可视量 ≠ 放宽规则 |
| 布线工具默认不给 | `route_region` 关闭时**不列入实时 tools**，`generate/recheck/apply` 返回 `AGENT_AUTOROUTE_DISABLED`；「Agent 无权开启」 | 能力开关归人 |
| 编辑必须真落地 | `edit_region` 返回 `job_id`，**`edit_applied=true` 才算采用**；「不得另换 request_id 重发」 | 已受理 ≠ 已生效 |
| 完成要双证 | `release(done)` 需当前全区本地检查与服务器 DRC 均 `passed=true`；「没有顺序门禁，两类证据缺一不可」 | 缺一不算完 |

**一句话总结这张表**：`contract.py` 把「哪些东西 Agent 永远不能自己决定」写进了类型系统——
验收口径、豁免范围、能力开关、批准权，全部锁在人手里。

这条比任何提示词都可靠：**约束写在 schema 里，不写在文档里**。文档会被 Agent 读成建议，类型不会。

### 可直接借用的编辑动作集（`EDIT_ACTIONS`）

```
create_rect / create_path90 / create_path45 / create_pathseg90 / create_pathseg45
create_polygon / create_via / place_instance / move / rotate / mirror / set_width
edit_rect / edit_path90 / edit_path45 / edit_path_ends / edit_polygon / edit_via / reset_via
set_net_intent / copy / delete / transform
create_bus / create_guard / create_auto_vias / create_multilayer_path / arrange / align
```

要点：**动作是枚举，不是自由脚本**。没有 `run_python`、没有直接 SKILL 通道——
"不给逃生舱" 是它敢把写权限交给 Agent 的前提。


