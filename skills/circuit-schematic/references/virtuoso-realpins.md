# Virtuoso 上机发射器：真实引脚两相法

来源：在 Virtuoso 实机上总结的通用经验（具体 PDK 器件引脚偏移需以本机实测为准）。以下每条都是**真机报错**换来的，
静态检查（`skill_check`）一个都抓不到。

## 为什么必须两相

单相 = 按自己的符号模型算坐标再一次性落 SKILL。**必错**，因为真实符号引脚位置不同：

| 符号 | 真实引脚名 | 真实位置（相对实例原点） |
| --- | --- | --- |
| `analogLib/res` | **PLUS / MINUS** | PLUS (0,0)，MINUS (0,−0.375) |
| `analogLib/cap` | PLUS / MINUS | 同上 |
| `analogLib/gnd` | `gnd!` | — |
| `<PDK_LIB>/<nmos_cell>` | S / G / B / D | 需实测并在 `--map` 的 `pin_offsets` 中传入 |
| `basic/ipin` `opin` `iopin` | 同名 | — |

单相法的实测结果：器件摆好、线画了，但 `Nets = 6`（应为 3）——线没接到引脚上。

两相法：**先放器件 → 在 Virtuoso 里反查每个 `instTerm` 的真实坐标 → 再拉线**。

## 取真实引脚坐标的唯一可靠路径

```skill
; 引脚图元 p 没有 ~>point；几何在 p~>fig~>bBox（实例局部坐标）
(setq f p~>fig)
(setq bb f~>bBox)                  ; ((x0 y0) (x1 y1))
; 中心点
(list (times (plus (car (car bb)) (car (cadr bb))) 0.5)
      (times (plus (cadr (car bb)) (cadr (cadr bb))) 0.5))
; 再用实例变换映射到绝对坐标
(dbTransformPoint <local-point> iv~>transform)
```

`dbTransformPoint` 在 IC6.1.8 文档库里查不到（KB 缺口），但**函数存在且可用**。

## SKILL 语言的十个坑（全部实测）

| # | 坑 | 现象 | 正确写法 |
| --- | --- | --- | --- |
| 1 | **CRLF 换行** | `syntax error ... at line N column M`，行号乱跳 | 写 .il 必须 `newline="\n"`；上传前查 `CR bytes == 0` |
| 2 | `(/ a b)` 前缀写法 | 语法错误 | 只有中缀 `a / b`；函数是 `(times a 0.5)` |
| 3 | `(+ a b)` 前缀写法 | 语法错误 | 函数是 `(plus a b)` |
| 4 | **`in` 是关键字** | 语法错误 | 局部变量改名（用 `iv`） |
| 5 | `define` 写在 `let` 里 | 语法错误 | `define` 必须在顶层，把 `cv` 作为参数传进去 |
| 6 | `(obj~>prop)` 套括号 | `car: argument #1 should be a list - cellView` | `(setq x obj~>prop)` 后再用 `x` |
| 7 | `car cv~>instances` | 被解析成 `(car cv)~>instances` | 先 `setq` 到变量再 `car` |
| 8 | `cv~>shapes` **不含 instance** | 清理后实例仍在，被防重复守卫拦住 | 两个列表都要遍历删 |
| 9 | `let` 空 body | `let: too few arguments (at least 2 expected, 1 given)` | 至少留一个 body form（补 `t`） |
| 10 | `schCreateWireLabel` 的点 | `Invalid point - ((x y))` | 传 `x:y`，不要 `list(x:y)` |

## 两个致命时序/用法坑（排版时踩到）

### A. 新建实例的 `instTerm` 查不到，必须存盘重开

刚 `dbCreateInstByMasterName` 出来的实例，**在同一会话内 `iv~>instTerms` 是空的**。
表现：`csPinPt` 全部返回 nil → `csWire` 静默跳过 → 器件摆好但一根线都没有，
且 `load` 返回 success、日志无错。

正确顺序：

```
放置实例 → 端口 → 电源符号
   (dbSave cv) (dbClose cv)
   (setq cv (dbOpenCellViewByType ... "a"))     ← 重开后 instTerms 才有内容
连线 → (dbSave cv) (dbClose cv)
```

### B. 端口不要用 `schCreatePin`，要用实例

- `schCreatePin` 返回 `t`，但 `cv~>pins` 始终为 0、`cv~>shapes` 里也没有它 —— 静默不生效。
- 用户的 `<work_lib>/<sample_ota>` 参考实现本身就是**实例**形式：`PIN2 basic ipin`。

做法：`(dbCreateInstByMasterName cv "basic" "ipin" "symbol" "P_in" list(x y) "R0" 1)`，
连线时用 `(csPinPt cv "P_in" "ipin")`。`basic/ipin` 的引脚**热点不在实例原点**
（实测偏移 (−0.0625, 0)），所以必须查坐标，不能拿放置点当连接点。

## 排版：靠"放置"而不是"移动"

`dbMoveFig` 的签名是 `(fig cellView [l_transform])`，`cellView` 要传 `nil` 才能原地移动，
`l_transform` 是 `dx:dy` 点加可选标志。实测三次调用三种形态都报错，**不值得用**。

正确思路：**用实测的引脚偏移表在放置时就算好 y**，让相连引脚共线，然后一路直线。

| 符号 | 引脚偏移（相对实例原点） |
| --- | --- |
| `analogLib/res` **R0**（竖） | PLUS (0,0) · MINUS (0,−0.375) |
| `analogLib/res` **R90**（横） | PLUS (0,0) · MINUS (**+0.375, 0**) |
| `analogLib/cap` R0（竖） | PLUS (0,0) · MINUS (0,−0.375) |
| `analogLib/cap` R90（横） | PLUS (0,0) · MINUS (+0.375, 0) |
| `analogLib/gnd` | `gnd!` 在实例原点 |
| `basic/ipin` | `ipin` 在 (−0.0625, 0) |

**取向不要一律 "R0"。** 二端无源件的取向由画法决定：

| 画法 | 取向 |
| --- | --- |
| 串联在水平主通路上的电阻/电感 | **"R90"**（横放，左右出脚） |
| 从节点下地/上电源的电容 | "R0"（竖放，上下出脚） |

RC 低通的正确形态：`in —[R90 电阻]— 节点 — out`，节点上 `R0 电容` 垂直向下接 `gnd`。
全部引脚落在同一条水平线 y=0 上，因此只需 4 段直线（2 横 + 1 竖 + 1 端口段），
`Nets = 3`、每个网的端子数与网表一致。

写成规则：**`y_b = y_a + off(a).y − off(b).y`，取向先定、偏移随取向查表。**


阶梯规则：`y_b = y_a + off(a).y − off(b).y`，两遍传播即可让整条串联链共线。

效果：RC 低通从 8 段线降到 **4 段**，`Nets` 从 6 → **3**，且每网端子数正确。

## 对齐 Analog Canvas 的绘图风格

`analog-canvas.tokenzhang.com` 本身是纯前端应用（抓 HTML 只有标题，没有可见风格文档），
所以风格口径取自本 skill 的 `drawing-standard.md`（从 `cascode-ai/analog-canvas` 仓库提炼）。
落到 Virtuoso 的四条：

| Canvas 规则 | Virtuoso 落法 |
| --- | --- |
| 主信号链左→右，正电源在上、地位于下 | 器件单行排布，地符号在器件正下方 |
| 同一个电源 Net 用**一根轨 + 一个标记** | 每个 supply 网只放一个 `analogLib/gnd` |
| **远端连接用网名标签**，不要长线 | 每条网在首段线上打 `schCreateWireLabel`，网名=设计里的网名 |
| 紧凑：按器件栅距，不整体拉伸 | `PITCH_X = 2.2`、地线垂落 `0.7`（别再 1.2） |

标签实现（`schCreateWire` 返回 id 列表，取 `(car wid)` 得到线对象）：

```skill
(define (csLabel cv wid nm)
  (when wid
    (let ((w (car wid)) (p nil) (q nil))
      (setq p (car w~>points))                       ; 线的第一个点
      (setq q (list (plus (car p) 0.12) (plus (cadr p) 0.12)))  ; 让开线头
      (schCreateWireLabel cv w q nm "lowerLeft" "R0" "fixed" 0.08 nil))))
```

效果：`net1/net2` 变成 **`in` / `out`**，`gnd!` 由地符号承担；`Nets=3`、4 段线。

**标签不是装饰**：它同时决定网名。不打标签，网表里就是 `net1`、`net2`。

## 电源符号：不要用 `analogLib/vdd|vss`，用 `basic/iopin`

实测退到结论：`analogLib/vdd` 和 `analogLib/vss` 的电气热点**不等于**引脚 bbox 中心
（MOS 和 R/C 可以，这两个不行）。试过并全部失败的接法：

| 接法 | 结果 |
| --- | --- |
| 符号桩 + 网名标签（端点/中点） | 符号始终独立成网（`vdd!`/`vss!`） |
| VDD/VSS 水平轨 + 直接竖降 | 竖线穿源漏脚 → 短路 |
| 轨道 + 先横移再竖降 | 仍短路 |
| 实线直连器件脚 | 短路 |
| 符号与器件脚重合放置 | 更严重（VDD 吸 12 个端） |
| 用引脚偏移算 x（含 +0.25） | 符号接上了，但竖线穿过中间的 S/D，短接 M7 |

**可用做法**（与常见手绘原理图一致，例如 `<work_lib>/<sample_ota>`）：

```skill
(dbCreateInstByMasterName cv "basic" "iopin" "symbol" "P_VDD" list(gx gy) "R0" 1)
(csWire cv (csPinPt cv "P_VDD" "iopin") (csPinPt cv "M8" "S"))
```

- 符号换成 `basic/iopin`/`ipin`：热点可靠，`csPinPt` 两端都能解析；
- 锚点取**最外侧**的脚（VDD 取最高、VSS 取最低），竖线只碰这一个脚，不穿越栈内其他引脚；
- 每个电源网单独记锚点（`sup_anchor[net]`），别让循环变量泄漏到后面的连线段。

效果：`VDD 7` / `VSS 6`（含端口），`vdd!`/`vss!` 假网消失，总网数 18 → 16，无短路。

## 走线：三条硬约束

1. **必须水平进入引脚**。二端器件两脚同列（PLUS/MINUS 都在实例 x 上），任何竖直线都会穿过另一个脚 → 短路。
2. **每个网独立通道**。共用通道时两条网的竖/横段在拐角相交 → 短路。
   实测：不分通道时 `Nets=2`（`out` 被并入 `gnd!`）。
3. **桩长也按网递增**。只错开横向通道不够，竖直段的 x 相同照样重叠。

可用形态（桩 → 通道 → 桩 → 入脚）：

```
a → (sax, ay) → (sax, ym) → (sbx, ym) → (sbx, by) → b
d  = 0.35 + 0.3·ch      ; 桩长
sax = ax ± d  (朝 b 方向)
sbx = bx ∓ d
ym  = min(ay, by) − (0.25 + 0.25·ch)
```

## 验收判据（不是"看着对"）

```skill
(foreach n cv~>nets
  (let ((names nil))
    (foreach it n~>instTerms (setq names (cons (list it~>inst~>name it~>name) names)))
    ...))
```

RC 低通的正确读数：

```
3 nets / 5 inst
  "in"   : R1.PLUS
  "out"  : R1.MINUS, C1.PLUS
  "gnd!" : C1.MINUS, G_gnd.gnd!
```

**网数 + 每个网的 instTerm 清单**才是证据；Navigator 里的 Nets 计数只是第一关。

## 工具链前置（通用参考）

| 环节 | 建议 |
| --- | --- |
| 桥接状态检查 | 先用 SSH / `virtuoso-bridge sessions` 确认目标 CIW 会话与端点可达 |
| 推荐执行通道 | `virtuoso_bridge_runtime` + `virtuoso_bridge_api`（`client.execute_skill`）或已验证的 Analog Copilot MCP 工具 |
| 守护进程启动异常 | 检查 CIW 日志与端口占用；必要时在目标 CIW 会话中手动加载站点 `setup.il` |
| 清理 cell | `while cv~>instances` + `while cv~>shapes` 双循环删 |

## 自检门（写完必跑）

1. 括号平衡检查（忽略注释与字符串）→ 必须是 `BALANCED OK`；
2. `CR bytes == 0`；
3. 上机 `load` 返回 `success` 且 `errors` 为空；
4. 读回 `（instances, nets, 每网 instTerms）`，与网表逐网对照。

第 4 条不过，前三条全绿也不算完成。
