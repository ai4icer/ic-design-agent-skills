# Virtuoso 上机：SKILL 发射器说明

## 坐标换算

1 个布局格 = **0.0625 inch**（Virtuoso 原理图默认吸附栅格）。
发射器把 `grid × 0.0625` 作为用户单位写进 `schCreateWire` 的坐标点。

器件原点间距在 1–7 inch×0.0625 量级（约 0.06–0.44 inch），与常规 symbol 尺寸相容。

## 函数映射（签名均已用 `skill_api` 核实）

| 用途 | 函数 | 关键参数 |
| --- | --- | --- |
| 放实例 | `dbCreateInstByMasterName` | `(cv 库 cell "symbol" 位号 list(x y) "R0" 1)` |
| 拉线 | `schCreateWire` | `(cv "draw" "full" list(p1 p2 ...) 0.0625 0.0625 0.0)` |
| 贴网名 | `schCreateWireLabel` | `(cv 线ID list(x y) "网名" "lowerLeft" "R0" "fixed" 0.08 nil)` |
| 建端口 | `schCreatePin` | `(cv 引脚master "名" "input" nil list(x y) "R0")` |
| 开 cellview | `dbOpenCellViewByType` | `(库 cell "schematic" "schematic" "a")` |
| 保存/关闭 | `dbSave` / `dbClose` | `(cv)` |

**未入库不等于不存在**：`dbDeleteObjects`（复数）在 IC6.1.8 手册里查不到，只有单数
`dbDeleteObject`。发射器注释里已改成逐个删除的写法。

## 前置条件（缺一不可）

1. 目标库已存在（`ddCreateLib` 或用已有库）。
2. 目标 cell 的 `schematic` view 可写；**首次运行必须是空的**——发射器检测到已有实例会
   直接 `error`，不静默叠加。
3. 库里存在同名 **symbol cellview**：`resistor`/`capacitor`/`nmos`/`pmos`/`opamp`…
   本 skill 不生成器件符号，只用符号搭图。
4. `basic` 库有 `ipin`/`opin`。若你的 PDK 用别的引脚符号，改 `emit_skill()` 里的两个
   `dbOpenCellViewByType "basic" ...` 调用。
5. `virtuoso_status` 四层全通（VM / sshd / tunnel / CIW）。

## 执行

```bash
# 1) 出脚本（校验不 PASS 会返回非零退出码，别硬跑）
schematic.py skill examples/miller_ota.json -l myLib -c millerOta -o millerOta.il

# 2) 静态检查（语法/废弃 API/事务陷阱）
skill_check target=millerOta.il

# 3) 真机执行
virtuoso_eval file=/绝对路径/millerOta.il

# 4) 看结果
virtuoso_screenshot target=current
```

`virtuoso_eval` 走 stdin 投递，`file=` 只接受绝对路径。

## 真机上最容易踩的坑

- **`schCreateWireLabel` 必须拿到线对象**：发射器用 `(let ((wid (schCreateWire ...))) ...)`
  把返回值接住再贴标签。先建线后贴标签，顺序不能反。
- **同名网络贴多次标签**：Virtuoso 靠同名标签做"按名连接"，一次多端网络会有多个标签，
  这是正常的，不是重复定义。
- **`error` 会中断整个脚本**：前置条件不满足时脚本立刻停，不会画出半张图。
  这是刻意设计——宁可失败，也不留半成品污染 cell。
- **`dbSave` 之后才 `dbClose`**：顺序反了改动会丢。
- **CIW 报 `*Error*` 但图看起来是对的**：先看是哪一行；本 skill 的脚本是逐行生成的，
  行号能直接对上实例或走线。
- **批量模式禁用 `hi*`/`ge*`/`leHi*`**：发射器只用了 `db*`/`schCreate*` 的非交互版本，
  可以在无 GUI 的 batch 下跑。

## 验证边界说明

需要已连通的 Virtuoso 会话才能在机上验证，否则仅做离线语法与括号平衡检查：

- ✅ 核心 `db*`/`schCreate*` 函数签名已逐一核对
- ✅ 生成脚本应通过静态检查（`skill_check` error 0 / warning 0）与括号平衡校验
- ✅ 脚本内坐标、位号、网络名来自已通过几何闸门的同一份模型
- ⚠️ 未连接真实 Virtuoso 会话执行并截图确认前，不宣称“已上机验证完成”

上机前必须在目标会话跑一遍、检查每网 `instTerms` 并截图。
