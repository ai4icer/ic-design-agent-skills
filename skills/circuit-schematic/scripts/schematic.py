#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""schematic.py -- 结构化网表 -> 确定性原理图 (SVG/PNG) + ERC/几何校验 + Virtuoso 发射器

设计原则（决策与执行分离）:
  模型只负责"选积木 + 连针脚"(netlist.json)，绘图是纯确定性执行。
  同一份 netlist.json 出三样东西: 图、校验报告、Virtuoso SKILL 脚本。
  图是否等于网表，由 G5/G6/G7 三条几何闸门证明，不靠肉眼。

子命令:
  check  netlist.json              只跑 ERC + 几何校验（CI 用，非零退出=不合格）
  draw   netlist.json -o DIR       出 out.svg / out.png / report.md
  skill  netlist.json -l LIB -c CELL -o file.il   出可在 CIW 执行的 SKILL 脚本

坐标: 世界坐标 y 轴向上，整数格 (1 格 = 0.0625 inch = Virtuoso 默认吸附栅格)。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

Point = Tuple[float, float]
Box = Tuple[float, float, float, float]

GRID = 0.0625
WIRE_W = 0.16
SYM_W = 0.13
FONT = 1.0
EPS = 1e-6

# ---------------------------------------------------------------- 符号库

class Master:
    __slots__ = ("name", "size_h", "pins", "draw", "roles")

    def __init__(self, name, size_h, pins, draw, roles):
        self.name = name
        self.size_h = size_h                 # (w, h) 横向
        self.pins = pins                     # pin -> {"H":(x,y,side), "V":(...)}
        self.draw = draw
        self.roles = roles                   # pin -> in/out/neutral/pwr

    def size(self, orient):
        w, h = self.size_h
        return (w, h) if orient != "V" else (h, w)

    def pin_table(self, orient):
        o = "V" if orient == "V" else "H"
        return {k: v[o] for k, v in self.pins.items()}


def _arc_poly(cx, cy, r, a0, a1, n=10):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _d_resistor(p, o):
    if o == "V":
        p.line([(0, -4), (0, -1.6)]); p.line([(0, 1.6), (0, 4)])
        p.rect(-0.75, -1.6, 0.75, 1.6)
    else:
        p.line([(-4, 0), (-1.6, 0)]); p.line([(1.6, 0), (4, 0)])
        p.rect(-1.6, -0.75, 1.6, 0.75)


def _d_capacitor(p, o):
    if o == "V":
        p.line([(0, -4), (0, -0.7)]); p.line([(0, 0.7), (0, 4)])
        p.line([(-1.5, -0.7), (1.5, -0.7)]); p.line([(-1.5, 0.7), (1.5, 0.7)])
    else:
        p.line([(-4, 0), (-0.7, 0)]); p.line([(0.7, 0), (4, 0)])
        p.line([(-0.7, -1.5), (-0.7, 1.5)]); p.line([(0.7, -1.5), (0.7, 1.5)])


def _d_inductor(p, o):
    if o == "V":
        p.line([(0, -4), (0, -2.4)]); p.line([(0, 2.4), (0, 4)])
        for i in range(3):
            p.line(_arc_poly(0, 1.6 - 1.6 * i, 0.8, 0, 180))
    else:
        p.line([(-4, 0), (-2.4, 0)]); p.line([(2.4, 0), (4, 0)])
        for i in range(3):
            p.line(_arc_poly(-1.6 + 1.6 * i, 0, 0.8, 90, 270))


def _d_vsource(p, o):
    p.line([(-4, 0), (-2, 0)]); p.line([(2, 0), (4, 0)])
    p.circle((0, 0), 2)
    p.text((-1.0, 0.45), "+", 1.2); p.text((1.0, 0.45), "-", 1.2)


def _d_isource(p, o):
    p.line([(-4, 0), (-2, 0)]); p.line([(2, 0), (4, 0)])
    p.circle((0, 0), 2)
    p.line([(0, -1.1), (0, 1.1)])
    p.line([(-0.55, 0.55), (0, 1.1), (0.55, 0.55)])


def _d_gnd(p, o):
    p.line([(0, 0), (0, -1.0)])
    p.line([(-1.8, -1.0), (1.8, -1.0)])
    p.line([(-1.1, -1.7), (1.1, -1.7)])
    p.line([(-0.45, -2.4), (0.45, -2.4)])


def _d_vdd(p, o):
    p.line([(0, 0), (0, 1.0)])
    p.line([(-1.5, 1.0), (1.5, 1.0)])


def _d_opamp(p, o):
    p.line([(-6, 4), (-6, -4), (6, 0), (-6, 4)])
    p.line([(-8, 2), (-6, 2)]); p.line([(-8, -2), (-6, -2)])
    p.line([(6, 0), (8, 0)]); p.line([(0, 9), (0, 4.4)]); p.line([(0, -4.4), (0, -9)])
    p.text((-5.1, 2), "+", 1.0); p.text((-5.1, -2), "-", 1.0)


def _d_mos(p, o, kind):
    for y0, y1 in ((-3.0, -1.6), (-0.7, 0.7), (1.6, 3.0)):
        p.line([(0, y0), (0, y1)])
    p.line([(-1.5, -2.5), (-1.5, 2.5)])
    p.line([(-6, 0), (-1.5, 0)])
    p.line([(0, 2.3), (2, 2.3), (2, 6)])
    p.line([(0, -2.3), (2, -2.3), (2, -6)])
    if kind == "nmos":
        p.tri([(1.35, -2.3), (0.45, -1.85), (0.45, -2.75)])
    else:
        p.tri([(0.45, -2.3), (1.35, -1.85), (1.35, -2.75)])


def _d_npn(p, o):
    p.circle((0, 0), 3)
    p.line([(-6, 0), (-1.6, 0)]); p.line([(-1.6, -2.2), (-1.6, 2.2)])
    p.line([(-1.6, 1.0), (2, 3.0), (2, 5.4)])
    p.line([(-1.6, -1.0), (2, -3.0), (2, -5.4)])
    p.tri([(1.15, -2.4), (1.9, -2.05), (1.5, -2.9)])


def _d_diode(p, o):
    p.line([(-4, 0), (-1.3, 0)]); p.line([(1.3, 0), (4, 0)])
    p.line([(-1.3, 1.3), (-1.3, -1.3), (1.3, 0), (-1.3, 1.3)])
    p.line([(1.3, 1.3), (1.3, -1.3)])


def _d_port(p, o, direction="input"):
    # 约定：箭头始终指向信号流方向(右)。输入端口在左侧、输出端口在右侧。
    p.line([(0, 0), (2.2, 0)])
    p.line([(2.2, 0), (1.4, -0.85)])
    p.line([(2.2, 0), (1.4, 0.85)])


MASTERS: Dict[str, Master] = {}


def _reg(name, size, pins, draw, roles, symmetric=False):
    MASTERS[name] = Master(name, size, pins, draw, roles)


_P2 = {"1": {"H": (-4, 0, "left"), "V": (0, 4, "top")},
       "2": {"H": (4, 0, "right"), "V": (0, -4, "bottom")}}
_P2R = {"1": "neutral", "2": "neutral"}

_reg("resistor", (8, 2.6), _P2, _d_resistor, _P2R)
_reg("capacitor", (8, 3.4), _P2, _d_capacitor, _P2R)
_reg("inductor", (8, 2.6), _P2, _d_inductor, _P2R)
_reg("vsource", (8, 4.4), _P2, _d_vsource, {"1": "out", "2": "neutral"})
_reg("isource", (8, 4.4), _P2, _d_isource, {"1": "out", "2": "neutral"})
_reg("diode", (8, 2.6), _P2, _d_diode, {"1": "in", "2": "out"})
_reg("gnd", (3.6, 3.4), {"1": {"H": (0, 0, "top"), "V": (0, 0, "top")}}, _d_gnd, {"1": "pwr"})
_reg("vdd", (3.0, 2.0), {"1": {"H": (0, 0, "bottom"), "V": (0, 0, "bottom")}}, _d_vdd, {"1": "pwr"})
_reg("opamp", (16, 18), {
    "in+": {"H": (-8, 2, "left"), "V": (-8, 2, "left")},
    "in-": {"H": (-8, -2, "left"), "V": (-8, -2, "left")},
    "out": {"H": (8, 0, "right"), "V": (8, 0, "right")},
    "vdd": {"H": (0, 9, "top"), "V": (0, 9, "top")},
    "vee": {"H": (0, -9, "bottom"), "V": (0, -9, "bottom")}},
    _d_opamp, {"in+": "in", "in-": "in", "out": "out", "vdd": "pwr", "vee": "pwr"})
_reg("nmos", (8, 12), {
    "g": {"H": (-6, 0, "left"), "V": (-6, 0, "left")},
    "d": {"H": (2, 6, "top"), "V": (2, 6, "top")},
    "s": {"H": (2, -6, "bottom"), "V": (2, -6, "bottom")}},
    lambda p, o: _d_mos(p, o, "nmos"), {"g": "in", "d": "out", "s": "neutral"})
_reg("pmos", (8, 12), {
    "g": {"H": (-6, 0, "left"), "V": (-6, 0, "left")},
    "d": {"H": (2, -6, "bottom"), "V": (2, -6, "bottom")},
    "s": {"H": (2, 6, "top"), "V": (2, 6, "top")}},
    lambda p, o: _d_mos(p, o, "pmos"), {"g": "in", "d": "out", "s": "neutral"})
_reg("nmos4", (8, 12), {
    "g": {"H": (-6, 0, "left"), "V": (-6, 0, "left")},
    "d": {"H": (2, 6, "top"), "V": (2, 6, "top")},
    "s": {"H": (2, -6, "bottom"), "V": (2, -6, "bottom")},
    "b": {"H": (2, 0, "right"), "V": (2, 0, "right")}},
    lambda p, o: _d_mos(p, o, "nmos"), {"g": "in", "d": "out", "s": "neutral", "b": "neutral"})
_reg("pmos4", (8, 12), {
    "g": {"H": (-6, 0, "left"), "V": (-6, 0, "left")},
    "d": {"H": (2, -6, "bottom"), "V": (2, -6, "bottom")},
    "s": {"H": (2, 6, "top"), "V": (2, 6, "top")},
    "b": {"H": (2, 0, "right"), "V": (2, 0, "right")}},
    lambda p, o: _d_mos(p, o, "pmos"), {"g": "in", "d": "out", "s": "neutral", "b": "neutral"})
_reg("npn", (12, 12), {
    "b": {"H": (-6, 0, "left"), "V": (-6, 0, "left")},
    "c": {"H": (2, 6, "top"), "V": (2, 6, "top")},
    "e": {"H": (2, -6, "bottom"), "V": (2, -6, "bottom")}},
    _d_npn, {"b": "in", "c": "out", "e": "neutral"})
_reg("port", (4, 2.4), {"p": {"H": (0, 0, "left"), "V": (0, 0, "left")}},
    lambda p, o: _d_port(p, o), {"p": "neutral"})


# ---------------------------------------------------------------- 画笔

class Pen:
    def __init__(self):
        self.ops: List[dict] = []
        self.ox = 0.0
        self.oy = 0.0

    def place(self, ox, oy):
        self.ox, self.oy = ox, oy

    def _t(self, pts):
        return [(self.ox + x, self.oy + y) for x, y in pts]

    def line(self, pts, color="sym", w=None):
        self.ops.append({"k": "line", "pts": self._t(pts), "color": color,
                         "w": SYM_W if w is None else w})

    def rect(self, x0, y0, x1, y1, color="sym"):
        self.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], color)

    def circle(self, c, r, fill=False, color="sym"):
        self.ops.append({"k": "circle", "c": (self.ox + c[0], self.oy + c[1]), "r": r,
                         "fill": fill, "color": color, "w": SYM_W})

    def tri(self, pts, color="sym"):
        self.ops.append({"k": "line", "pts": self._t(list(pts) + [pts[0]]),
                         "color": color, "w": SYM_W, "fill": True})

    def text(self, p, s, size=FONT, anchor="mm", color="txt"):
        self.ops.append({"k": "text", "p": (self.ox + p[0], self.oy + p[1]), "s": s,
                         "size": size, "anchor": anchor, "color": color})


# ---------------------------------------------------------------- 网表

@dataclass
class Inst:
    ref: str
    master: str
    value: str
    orient: str
    pins: Dict[str, str]
    hint: Dict[str, Any] = field(default_factory=dict)
    m: Master = field(init=False)
    size: Tuple[float, float] = field(init=False)
    pin_tab: Dict[str, Tuple[float, float, str]] = field(init=False)

    def __post_init__(self):
        self.m = MASTERS[self.master]
        self.size = self.m.size(self.orient)
        self.pin_tab = self.m.pin_table(self.orient)


@dataclass
class Design:
    design: str
    title: str
    instances: List[Inst]
    ports: List[dict]
    supplies: Dict[str, List[str]]
    nets: Dict[str, List[Tuple[str, str]]]
    order: Dict[str, int]
    port_dir: Dict[str, str]
    label_nets: List[str] = field(default_factory=list)


class NetlistError(Exception):
    pass


def load_netlist(path: str) -> Design:
    with open(path, "r", encoding="utf-8") as f:
        return parse_netlist(json.load(f))


def parse_netlist(raw: dict) -> Design:
    errs: List[str] = []
    insts: List[Inst] = []
    seen = set()
    for i, d in enumerate(raw.get("instances", [])):
        ref = d.get("ref")
        if not ref:
            errs.append(f"instances[{i}] 缺 ref"); continue
        if ref in seen:
            errs.append(f"ref 重复: {ref}")
        seen.add(ref)
        master = d.get("master")
        if master not in MASTERS:
            errs.append(f"{ref}: 未知 master '{master}'，可用: {sorted(MASTERS)}"); continue
        orient = d.get("orient", "H")
        if orient not in ("H", "V"):
            errs.append(f"{ref}: orient 只能是 H/V")
        insts.append(Inst(ref=ref, master=master, value=str(d.get("value", "")),
                          orient=orient, pins=dict(d.get("pins", {})),
                          hint=dict(d.get("layout") or {})))
    for inst in insts:
        need, got = set(inst.pin_tab), set(inst.pins)
        if need - got:
            errs.append(f"{inst.ref}: 缺引脚 {sorted(need - got)}")
        if got - need:
            errs.append(f"{inst.ref}: 多余引脚 {sorted(got - need)}  (master={inst.master} 可用 {sorted(need)})")

    ports = list(raw.get("ports", []))
    pd: Dict[str, str] = {}
    for p in ports:
        n = p.get("name")
        if not n:
            errs.append("port 缺 name"); continue
        if n in pd:
            errs.append(f"port 重复: {n}")
        d = p.get("direction", "input")
        if d not in ("input", "output", "inout"):
            errs.append(f"port {n}: direction 非法")
        pd[n] = d

    supplies = {k: list(v) for k, v in (raw.get("supplies") or {}).items()}

    nets: Dict[str, List[Tuple[str, str]]] = {}
    for inst in insts:
        for pin, net in inst.pins.items():
            if not net:
                errs.append(f"{inst.ref}.{pin}: 空网络名"); continue
            nets.setdefault(net, []).append((inst.ref, pin))

    if errs:
        raise NetlistError("网表错误:\n  - " + "\n  - ".join(errs))

    return Design(design=raw.get("design", "design"), title=raw.get("title", ""),
                  instances=insts, ports=ports, supplies=supplies, nets=nets,
                  order={i.ref: k for k, i in enumerate(insts)}, port_dir=pd,
                  label_nets=list(raw.get("label_nets") or []))


def build_explicit_model(design: Design) -> "Model":
    """按 layout.at 直接构造模型：不做自动排布，也不生成离线走线。

    离线几何闸门验证的是离线自动排布的结果，与显式指定坐标不是同一空间，
    因此这里的验收改为"Virtuoso 读回网表"，见 references/virtuoso-realpins.md。
    """
    placed: Dict[str, Placed] = {}
    for k, inst in enumerate(design.instances):
        at = inst.hint.get("at") or [0.0, 0.0]
        placed[inst.ref] = Placed(inst, float(at[0]) / GRID, float(at[1]) / GRID, k, {})
    ports: Dict[str, dict] = {}
    for p in design.ports:
        ports[p["name"]] = {"net": p["name"], "x": 0.0, "y": 0.0,
                            "dir": p.get("direction", "input"), "col": 0,
                            "at": (p.get("layout") or {}).get("at")}
    return Model(placed=placed, ports=ports, wires=[], junctions=[], labels=[],
                 bbox=(0.0, 0.0, 0.0, 0.0), supply_links=[])


def supply_class(design: Design, net: str) -> Optional[str]:
    for cls, names in design.supplies.items():
        if net in names:
            return cls
    return None


# ---------------------------------------------------------------- 布局

@dataclass
class Placed:
    inst: Inst
    x: float
    y: float
    col: int
    pins_abs: Dict[str, Point]

    @property
    def box(self) -> Box:
        w, h = self.inst.size
        return (self.x - w / 2, self.y - h / 2, self.x + w / 2, self.y + h / 2)


@dataclass
class Model:
    placed: Dict[str, Placed]
    ports: Dict[str, dict]
    wires: List[dict]
    junctions: List[Point]
    labels: List[dict]
    bbox: Box
    supply_links: List[dict]


GAP_BASE = 17.0
ROW_GAP = 8.0
STUB = 3.0


def _signal_graph(design: Design):
    """有向信号流图: 输出脚 -> 输入脚; 端口作为虚拟节点。"""
    nodes = [i.ref for i in design.instances] + [f"PORT:{n}" for n in design.port_dir]
    edges: Dict[str, List[str]] = {n: [] for n in nodes}

    def role_of(ref: str, pin: str) -> str:
        inst = next(i for i in design.instances if i.ref == ref)
        return inst.m.roles.get(pin, "neutral")

    for net, nodes_pins in design.nets.items():
        if supply_class(design, net):
            continue
        entries = [(r, p, role_of(r, p)) for r, p in nodes_pins]
        pdir = design.port_dir.get(net)
        if pdir:
            entries.append((f"PORT:{net}", "p", "out" if pdir == "input" else
                            ("in" if pdir == "output" else "neutral")))
        drivers = [e for e in entries if e[2] == "out"]
        if drivers:
            for d in drivers:
                for r in entries:
                    if r[0] != d[0] and r[2] != "out":
                        edges[d[0]].append(r[0])
        else:
            # 无源网络: 按网表顺序串成链，端口放末尾
            ordered = sorted(entries, key=lambda e: (e[0].startswith("PORT:"),
                                                     design.order.get(e[0], 999)))
            for a, b in zip(ordered, ordered[1:]):
                if a[0] != b[0]:
                    edges[a[0]].append(b[0])
    return nodes, edges


def _rank(design: Design) -> Dict[str, int]:
    nodes, edges = _signal_graph(design)
    state: Dict[str, int] = {}
    level: Dict[str, int] = {}
    sys.setrecursionlimit(20000)

    def dfs(u: str, depth=0) -> int:
        s = state.get(u)
        if s == 2:
            return level[u]
        if s == 1:                     # 回边（反馈）: 忽略
            return -1
        state[u] = 1
        best = 0
        for v in edges.get(u, []):
            r = dfs(v, depth + 1)
            if r >= 0:
                best = max(best, r + 1)
        level[u] = best
        state[u] = 2
        return best

    for n in nodes:
        if state.get(n) is None:
            dfs(n)
    mx = max(level.values()) if level else 0
    return {n: mx - v for n, v in level.items()}


def build_model(design: Design, label_nets: bool = True) -> Model:
    rank = _rank(design)

    # 显式列覆盖
    col: Dict[str, int] = {}
    for inst in design.instances:
        c = inst.hint.get("col")
        col[inst.ref] = rank[inst.ref] if c is None else int(c)
    for p_ in design.ports:
        net = p_["name"]
        n = f"PORT:{net}"
        hint = (p_.get("layout") or {}).get("col")
        c = rank[n]
        # 端口轻微外推：输入更左、输出更右
        col[n] = (c - (1 if design.port_dir[net] == "input" else -1)
                  if hint is None else int(hint))

    # 归一化列号
    used = sorted(set(col.values()))
    remap = {c: i for i, c in enumerate(used)}
    col = {k: remap[v] for k, v in col.items()}
    ncol = max(col.values()) + 1 if col else 1

    inst_cols: Dict[int, List[Inst]] = {}
    for inst in design.instances:
        inst_cols.setdefault(col[inst.ref], []).append(inst)

    # 行序: hint.row 优先，其次重心排序减少交叉
    ypos: Dict[str, float] = {}
    rows: Dict[int, List[Inst]] = {}
    for c in range(ncol):
        items = inst_cols.get(c, [])
        items.sort(key=lambda i: (i.hint.get("row", 1e9), design.order[i.ref]))
        rows[c] = items
    for _ in range(3):
        for c in range(ncol):
            items = rows[c]
            if not items:
                continue

            def bary(i: Inst):
                ys = []
                for pin, net in i.pins.items():
                    for r2, _p2 in design.nets.get(net, []):
                        if r2 != i.ref and r2 in ypos:
                            ys.append(ypos[r2])
                if "row" in i.hint:
                    return 0.0
                return sum(ys) / len(ys) if ys else design.order[i.ref] * 1e-3

            if not any("row" in i.hint for i in items):
                items.sort(key=bary)
            prev_h = None
            cursor = 0.0
            for i in items:
                h = i.size[1]
                if prev_h is None:
                    cursor = h / 2
                else:
                    cursor += max(prev_h / 2 + ROW_GAP + h / 2, 18.0)
                ypos[i.ref] = -cursor
                prev_h = h
    for c in range(ncol):
        items = rows[c]
        if not items:
            continue
        ys = [ypos[i.ref] for i in items]
        sh = (max(ys) + min(ys)) / 2
        for i in items:
            ypos[i.ref] -= sh

    # 通道需求 -> 列间距
    def c_of(ref_or_port: str) -> int:
        return col[ref_or_port]

    gap_nets: Dict[int, List[str]] = {}
    same_nets: Dict[int, List[str]] = {}
    for net, nodes_pins in design.nets.items():
        if supply_class(design, net):
            continue
        cs = sorted({c_of(r) for r, _ in nodes_pins})
        if net in design.port_dir:
            cs.append(c_of(f"PORT:{net}"))
        cs = sorted(set(cs))
        if len(cs) < 2:
            if cs:
                same_nets.setdefault(cs[0], []).append(net)
            continue
        for a, b in zip(cs, cs[1:]):
            if b - a == 1:
                gap_nets.setdefault(a, []).append(net)
            else:
                same_nets.setdefault(a, []).append(net)   # 跨多列走底部/右侧
    for d in (gap_nets, same_nets):
        for k in d:
            d[k].sort()

    gap_w = {g: max(GAP_BASE, 8.0 + 2.6 * len(ns)) for g, ns in gap_nets.items()}
    for g in range(ncol - 1):
        gap_w.setdefault(g, GAP_BASE)
    # 同列网络需要列右侧的专属车道：把它们计入该列后面的间距，而不是撑大列宽
    for c in sorted(same_nets):
        extra = 5.0 + 2.6 * len(same_nets[c])
        gap_w[c] = gap_w.get(c, GAP_BASE if c < ncol - 1 else 0.0) + extra
    for c in range(ncol):
        if c not in same_nets and c >= ncol - 1:
            gap_w.setdefault(c, 0.0)
        elif c not in same_nets:
            gap_w.setdefault(c, GAP_BASE)

    xcenter: Dict[int, float] = {}
    x = 0.0
    for c in range(ncol):
        w = max((i.size[0] for i in rows[c]), default=0.0)
        xcenter[c] = x + w / 2
        x += w + gap_w.get(c, 0.0)

    placed: Dict[str, Placed] = {}
    for c in range(ncol):
        for i in rows[c]:
            px, py = xcenter[c], ypos[i.ref]
            pins_abs = {pin: (px + lx, py + ly) for pin, (lx, ly, _s) in i.pin_tab.items()}
            placed[i.ref] = Placed(i, px, py, c, pins_abs)

    # 端口几何
    ports_out: Dict[str, dict] = {}
    for net, direction in design.port_dir.items():
        c = col[f"PORT:{net}"]
        w = max((i.size[0] for i in rows.get(c, [])), default=0.0)
        ends = [(r, pn) for r, pn in design.nets.get(net, []) if r in placed]
        if ends:
            drv = [(r, pn) for r, pn in ends
                   if placed[r].inst.m.roles.get(pn) == "out"]
            pick = drv[0] if drv else ends[0]
            py = placed[pick[0]].pins_abs[pick[1]][1]
        else:
            py = 0.0
        if direction == "output":
            px = xcenter[c] + w / 2 + STUB + 4.0
        else:
            px = xcenter[c] - w / 2 - STUB - 4.0
        ports_out[net] = {"net": net, "x": px, "y": py, "dir": direction, "col": c}

    wires: List[dict] = []
    labels: List[dict] = []
    supply_links: List[dict] = []

    def add_wire(net: str, pts: List[Point], cls: str = "sig"):
        clean = [pts[0]]
        for q in pts[1:]:
            if abs(q[0] - clean[-1][0]) > EPS or abs(q[1] - clean[-1][1]) > EPS:
                clean.append(q)
        if len(clean) >= 2:
            wires.append({"net": net, "pts": clean, "cls": cls})

    # 电源符号
    off = {"top": (0, 4.0), "bottom": (0, -4.0), "left": (-4.0, 0), "right": (4.0, 0)}
    for inst in design.instances:
        pl = placed[inst.ref]
        for pin, net in inst.pins.items():
            cls = supply_class(design, net)
            if not cls:
                continue
            side = inst.pin_tab[pin][2]
            ox, oy = off.get(side, (0, 4.0))
            a = pl.pins_abs[pin]
            b = (a[0] + ox, a[1] + oy)
            mk = "gnd" if cls.lower().startswith("g") else "vdd"
            add_wire(net, [a, b], "pwr")
            supply_links.append({"net": net, "cls": cls, "master": mk, "at": b})
            if mk == "vdd":
                labels.append({"text": cls.upper(), "at": (b[0], b[1] + 2.1),
                               "anchor": "mm", "color": "txt"})

    # 信号布线
    def outward(p: Point, side: str, d: float = STUB) -> Point:
        if side == "left":
            return (p[0] - d, p[1])
        if side == "right":
            return (p[0] + d, p[1])
        if side == "top":
            return (p[0], p[1] + d)
        return (p[0], p[1] - d)

    def side_of(ref: str, pin: str) -> str:
        return placed[ref].inst.pin_tab[pin][2]

    endpoints: Dict[str, List[Tuple[str, Point, str]]] = {}
    for net, nodes_pins in design.nets.items():
        if supply_class(design, net):
            continue
        eps = [(r, placed[r].pins_abs[pn], side_of(r, pn)) for r, pn in nodes_pins]
        if net in ports_out:
            po = ports_out[net]
            eps.append((f"PORT:{net}", (po["x"], po["y"]), "left" if po["dir"] == "output" else "right"))
        endpoints[net] = eps

    gap_lane_x: Dict[Tuple[int, str], float] = {}
    for g, nsl in gap_nets.items():
        left = xcenter[g] + (max((i.size[0] for i in rows.get(g, [])), default=0.0)) / 2
        for k, net in enumerate(nsl):
            gap_lane_x[(g, net)] = left + 3.2 + 2.6 * k

    same_lane_x: Dict[Tuple[int, str], float] = {}
    for c, nsl in same_nets.items():
        right = xcenter[c] + (max((i.size[0] for i in rows.get(c, [])), default=0.0)) / 2
        k0 = len(gap_nets.get(c, []))
        for k, net in enumerate(nsl):
            same_lane_x[(c, net)] = right + 3.2 + 2.6 * (k0 + k)

    base_y = min((pl.box[1] for pl in placed.values()), default=0.0)
    bottom_lane: Dict[str, float] = {}
    bl = 0

    def trunk_x(net: str, pa: Point, pb: Point) -> float:
        lo, hi = sorted((pa[0], pb[0]))
        if hi - lo > 1e-6:
            cands = [v for (g, n2), v in gap_lane_x.items()
                     if n2 == net and lo + 1e-6 < v < hi - 1e-6]
            if cands:
                return min(cands)
        cands = [v for (_c, n2), v in same_lane_x.items() if n2 == net]
        if not cands:
            cands = [v for (_g, n2), v in gap_lane_x.items() if n2 == net]
        if cands:
            return max(cands)
        return lo + 3.0 if hi - lo < 1e-6 else (lo + hi) / 2.0

    def route_pair2(net: str, a: Point, sa: str, b: Point, sb: str,
                    stub_a=True, stub_b=True):
        pa = outward(a, sa) if stub_a else a
        pb = outward(b, sb) if stub_b else b
        if abs(pa[1] - pb[1]) < EPS:
            add_wire(net, [a, pa, pb, b])          # 同一水平线：直连
            return
        xd = trunk_x(net, pa, pb)
        lo, hi = sorted((pa[0], pb[0]))
        if hi - lo > 1e-6 and not (lo + 1e-6 < xd < hi - 1e-6):
            xd = (lo + hi) / 2.0                    # 水平方向越界才退中点；同 x 组合保留专属车道
        add_wire(net, [a, pa, (xd, pa[1]), (xd, pb[1]), pb, b])

    for net, eps in endpoints.items():
        eps = sorted(eps, key=lambda e: (col[e[0]], e[1][1]))
        n = len(eps)
        for k in range(n - 1):
            _, p1, s1 = eps[k]
            _, p2, s2 = eps[k + 1]
            if abs(p1[0] - p2[0]) < EPS and abs(p1[1] - p2[1]) < EPS:
                continue
            route_pair2(net, p1, s1, p2, s2,
                        stub_a=(k == 0), stub_b=(k == n - 2))

    # T 接点
    segs = []
    for w in wires:
        for a, b in zip(w["pts"], w["pts"][1:]):
            segs.append((w["net"], a, b))
    junctions: List[Point] = []
    for net in {s[0] for s in segs}:
        ns = [s for s in segs if s[0] == net]
        pts = {p for _, a, b in ns for p in (a, b)}
        for p in pts:
            touch = [(a, b) for _, a, b in ns if _on_seg(p, a, b)]
            inner = [(a, b) for a, b in touch if not (
                (abs(p[0] - a[0]) < EPS and abs(p[1] - a[1]) < EPS) or
                (abs(p[0] - b[0]) < EPS and abs(p[1] - b[1]) < EPS))]
            ends = [s for s in touch if s not in inner]
            orients = set()
            for a, b in touch:
                orients.add("v" if abs(a[0] - b[0]) < EPS else "h")
            if len(orients) >= 2 and (len(touch) >= 3 or (inner and ends)):
                junctions.append(p)

    # 网名标签
    if label_nets:
        done = set()
        for w in wires:
            net = w["net"]
            if net in done or net in ports_out or supply_class(design, net) or len(net) > 14:
                continue
            for a, b in zip(w["pts"], w["pts"][1:]):
                if abs(a[1] - b[1]) < EPS and abs(b[0] - a[0]) > 6:
                    labels.append({"text": net, "at": ((a[0] + b[0]) / 2, a[1] + 1.0),
                                   "anchor": "mm", "color": "net"})
                    done.add(net)
                    break

    # bbox
    xs, ys = [], []
    for pl in placed.values():
        b = pl.box
        xs += [b[0], b[2]]; ys += [b[1], b[3]]
    for w in wires:
        for x0, y0 in w["pts"]:
            xs.append(x0); ys.append(y0)
    for po in ports_out.values():
        xs += [po["x"] - 4, po["x"] + 4]; ys += [po["y"] - 2.5, po["y"] + 2.5]
    for lb in labels:
        xs += [lb["at"][0] - 4, lb["at"][0] + 4]; ys += [lb["at"][1] - 1.2, lb["at"][1] + 1.2]
    for sl in supply_links:
        b = sl["at"]
        xs += [b[0] - 2, b[0] + 2]; ys += [b[1] - 3, b[1] + 3]
    pad = 7.0
    bbox = (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)

    return Model(placed=placed, ports=ports_out, wires=wires,
                 junctions=list({(round(p[0], 4), round(p[1], 4)) for p in junctions}),
                 labels=labels, bbox=bbox, supply_links=supply_links)


# ---------------------------------------------------------------- 校验

def _on_seg(p: Point, a: Point, b: Point, tol=1e-6) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    if abs(ax - bx) < tol:
        return abs(px - ax) <= tol and min(ay, by) - tol <= py <= max(ay, by) + tol
    if abs(ay - by) < tol:
        return abs(py - ay) <= tol and min(ax, bx) - tol <= px <= max(ax, bx) + tol
    return False


def _overlap(a1, a2, b1, b2, tol=1e-6) -> bool:
    vert = abs(a1[0] - a2[0]) < tol
    if vert != (abs(b1[0] - b2[0]) < tol):
        return False
    if vert:
        if abs(a1[0] - b1[0]) > tol:
            return False
        lo = max(min(a1[1], a2[1]), min(b1[1], b2[1]))
        hi = min(max(a1[1], a2[1]), max(b1[1], b2[1]))
    else:
        if abs(a1[1] - b1[1]) > tol:
            return False
        lo = max(min(a1[0], a2[0]), min(b1[0], b2[0]))
        hi = min(max(a1[0], a2[0]), max(b1[0], b2[0]))
    return hi - lo > 1e-6


def _seg_hits_box(a: Point, b: Point, box: Box, inset: float) -> bool:
    x0, y0, x1, y1 = box
    x0 += inset; y0 += inset; x1 -= inset; y1 -= inset
    if x1 <= x0 or y1 <= y0:
        return False
    sx0, sx1 = sorted((a[0], b[0]))
    sy0, sy1 = sorted((a[1], b[1]))
    return not (sx1 <= x0 or sx0 >= x1 or sy1 <= y0 or sy0 >= y1)


def verify(design: Design, model: Model) -> dict:
    errors: List[str] = []
    warns: List[str] = []
    stats: Dict[str, Any] = {}

    stats["instances"] = len(design.instances)
    stats["pins"] = sum(len(i.pins) for i in design.instances)
    stats["nets"] = len(design.nets)

    sup = {}
    for cls, names in design.supplies.items():
        for n in names:
            sup[n] = cls

    # ERC
    for net, nodes in design.nets.items():
        if len(nodes) < 2 and net not in model.ports and net not in sup:
            errors.append(f"E2 单端点(悬空)网络 '{net}': {nodes}")
        if net in sup and any(sup[net] != sup.get(n2) for n2 in []):
            pass
    for p in design.ports:
        if p["name"] not in design.nets:
            errors.append(f"E4 端口 '{p['name']}' 未接器件")
        if p["name"] in sup:
            warns.append(f"W4 端口 '{p['name']}' 落在电源网络上")
    # 两种电源被同一器件短接（粗略：同一器件不同引脚落在不同电源类网络）
    for inst in design.instances:
        classes = {sup[n] for n in inst.pins.values() if n in sup}
        if len(classes) > 1:
            warns.append(f"W5 {inst.ref} 同时跨接 {sorted(classes)} —— 确认不是短路")

    # G1 器件重叠
    pls = list(model.placed.values())
    for i in range(len(pls)):
        for j in range(i + 1, len(pls)):
            a, b = pls[i].box, pls[j].box
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                errors.append(f"G1 器件重叠: {pls[i].inst.ref} / {pls[j].inst.ref}")

    segs = []
    for w in model.wires:
        for k in range(len(w["pts"]) - 1):
            a, b = w["pts"][k], w["pts"][k + 1]
            if abs(a[0] - b[0]) > EPS and abs(a[1] - b[1]) > EPS:
                errors.append(f"G3 非正交走线 net={w['net']} {a}->{b}")
            segs.append((w["net"], a, b))
    stats["segments"] = len(segs)

    # G5 短路（不同网络共线重叠）
    shorts = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            if segs[i][0] == segs[j][0]:
                continue
            if _overlap(segs[i][1], segs[i][2], segs[j][1], segs[j][2]):
                shorts += 1
                if shorts <= 8:
                    errors.append(f"G5 网络共线重叠(短路) '{segs[i][0]}' / '{segs[j][0]}' "
                                  f"@ {segs[i][1]}->{segs[i][2]}")
    if shorts > 8:
        errors.append(f"G5 另有 {shorts-8} 处重叠")

    # G2 走线穿器件
    for net, a, b in segs:
        for pl in pls:
            if _seg_hits_box(a, b, pl.box, 1.3):
                if net in pl.inst.pins.values():
                    continue
                errors.append(f"G2 走线穿器件 net='{net}' 穿过 {pl.inst.ref}")

    # G6/G7 几何连通性
    def k(p: Point):
        return (round(p[0] * 1000), round(p[1] * 1000))

    parent: Dict[Any, Any] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    segs_sig = [s for s in segs if not supply_class(design, s[0])]
    for net, a, b in segs_sig:
        union(("p", k(a)), ("p", k(b)))
    for net, a, b in segs_sig:
        for p in (a, b):
            for net2, c, d in segs_sig:
                if net2 == net and {k(c), k(d)} == {k(a), k(b)}:
                    continue
                if _on_seg(p, c, d):
                    union(("p", k(p)), ("p", k(c)))
                    union(("p", k(p)), ("p", k(d)))

    net_points: Dict[str, set] = {}
    for net, a, b in segs_sig:
        net_points.setdefault(net, set()).update({k(a), k(b)})
    broken = 0
    for net, pts in net_points.items():
        roots = {find(("p", q)) for q in pts}
        if len(roots) > 1:
            broken += 1
            if broken <= 8:
                errors.append(f"G6 网络 '{net}' 几何断裂: {len(roots)} 段不连通")
    if broken > 8:
        errors.append(f"G6 另有 {broken-8} 个网络断裂")

    root_net: Dict[Any, str] = {}
    clash = 0
    for net, pts in net_points.items():
        for q in pts:
            r = find(("p", q))
            if r in root_net and root_net[r] != net:
                clash += 1
                if clash <= 4:
                    errors.append(f"G5' 同一连通块混入两个网络: '{root_net[r]}' / '{net}'")
                break
            root_net[r] = net

    # G7 引脚落线
    for inst in design.instances:
        pl = model.placed[inst.ref]
        for pin, net in inst.pins.items():
            p = pl.pins_abs[pin]
            if net in sup:
                ok = any(k(p) in (k(a), k(b)) for n2, a, b in segs if n2 == net)
                if not ok:
                    errors.append(f"G7 {inst.ref}.{pin} 电源符号未接")
                continue
            ok = any(n2 == net and _on_seg(p, a, b) for n2, a, b in segs)
            if not ok:
                errors.append(f"G7 {inst.ref}.{pin} 未连到网络 '{net}'")
    for net, po in model.ports.items():
        p = (po["x"], po["y"])
        ok = any(n2 == net and _on_seg(p, a, b) for n2, a, b in segs)
        if not ok:
            errors.append(f"G7 端口 '{net}' 未接走线")

    errors = list(dict.fromkeys(errors))
    warns = list(dict.fromkeys(warns))
    stats["errors"] = len(errors)
    stats["warnings"] = len(warns)
    stats["shorts"] = shorts
    return {"ok": not errors, "errors": errors, "warnings": warns, "stats": stats}



# ---------------------------------------------------------------- 版图度量 (Analog Canvas 口径)

CANVAS_PER_UNIT = 40.0 / 12.0   # 本渲染器 MOS 高 12 单位 = Canvas 40 单位
PART_AREA = 60 * 60             # Canvas 每个器件按 60x60 计面积
PAD = 80.0                      # 原点包围盒每轴外扩 80


def style_metrics(design: Design, model: Model) -> dict:
    """按 Analog Canvas《Drawing a schematic》口径度量紧凑度。

    这是同口径换算，不是 Canvas 实测：坐标经 CANVAS_PER_UNIT 换算到 Canvas 单位。
    """
    pls = list(model.placed.values())
    n = len(pls)
    if n == 0:
        return {"ok": False, "reason": "no instances"}
    ox = [pl.x * CANVAS_PER_UNIT for pl in pls]
    oy = [pl.y * CANVAS_PER_UNIT for pl in pls]
    W, H = max(ox) - min(ox), max(oy) - min(oy)
    util = (PART_AREA * n) / ((W + PAD) * (H + PAD))
    aspect = max(W + PAD, H + PAD) / max(min(W + PAD, H + PAD), 1e-9)

    # 最近邻距离中位数（Canvas 单位）
    nn = []
    for i in range(n):
        d = min(((ox[i] - ox[j]) ** 2 + (oy[i] - oy[j]) ** 2) ** 0.5
                for j in range(n) if j != i) if n > 1 else 0.0
        nn.append(d)
    nn_sorted = sorted(nn)
    nn_med = nn_sorted[len(nn_sorted) // 2] if nn_sorted else 0.0

    # 同列纵向间距 / 列间横向间距
    cols = {}
    for pl in pls:
        cols.setdefault(round(pl.x, 6), []).append(pl.y * CANVAS_PER_UNIT)
    row_pitch = []
    for ys in cols.values():
        ys = sorted(ys)
        row_pitch += [abs(b - a) for a, b in zip(ys, ys[1:])]
    xs = sorted(set(round(v, 6) for v in ox))
    col_pitch = [abs(b - a) for a, b in zip(xs, xs[1:])]

    min_sep = min(nn) if n > 1 else 999.0
    checks = {
        "utilization>=36%": util >= 0.36,
        "aspect<=3.5": aspect <= 3.5,
        "min_spacing>=55": min_sep >= 55.0,
        "row_pitch<=85": all(v <= 85.0 for v in row_pitch),
    }
    return {
        "ok": all(checks.values()),
        "units": "Canvas(1 step=10u)",
        "instances": n,
        "bbox_origins": [round(W, 1), round(H, 1)],
        "utilization": round(util, 3),
        "targets": ">=0.36 aim 0.45",
        "aspect": round(aspect, 2),
        "nn_median": round(nn_med, 1), "min_spacing": round(min(nn), 1) if n > 1 else None,
        "row_pitch": [round(v, 1) for v in sorted(row_pitch)],
        "col_pitch": [round(v, 1) for v in sorted(col_pitch)],
        "pitch_bands": {"stacked": "60", "side_by_side": "60-80",
                        "stage_to_stage": "100-140"},
        "checks": checks,
        "note": "同口径换算，非 Canvas 实测；小电路(<6件)利用率不具参考性",
    }

# ---------------------------------------------------------------- 渲染

COLORS = {"sym": "#1b1b1b", "wire": "#0b6e2e", "txt": "#333333",
          "net": "#1b4fa0", "ref": "#111111", "val": "#6a3d9a"}


def _collect_ops(design: Design, model: Model) -> List[dict]:
    pen = Pen()
    for ref, pl in model.placed.items():
        pen.place(pl.x, pl.y)
        pl.inst.m.draw(pen, pl.inst.orient)
        w, h = pl.inst.size
        if pl.inst.master in ("nmos", "pmos", "npn", "opamp"):
            pen.text((w / 2 + 1.6, 1.5), ref, FONT, "lm", "ref")
            if pl.inst.value:
                pen.text((w / 2 + 1.6, 0.1), pl.inst.value, FONT * 0.85, "lm", "val")
        elif pl.inst.orient == "V" and w < h:
            pen.text((w / 2 + 1.4, 1.3), ref, FONT, "lm", "ref")
            if pl.inst.value:
                pen.text((w / 2 + 1.4, -0.1), pl.inst.value, FONT * 0.85, "lm", "val")
        else:
            pen.text((0, -h / 2 - 1.0), ref, FONT, "mm", "ref")
            if pl.inst.value:
                pen.text((0, -h / 2 - 2.3), pl.inst.value, FONT * 0.85, "mm", "val")
    for sl in model.supply_links:
        pen.place(sl["at"][0], sl["at"][1])
        MASTERS[sl["master"]].draw(pen, "H")
    for net, po in model.ports.items():
        pen.place(po["x"], po["y"])
        _d_port(pen, "H", po["dir"])
        pen.text((0, 2.4), net, FONT, "mm", "net")
    for w in model.wires:
        pen.ops.append({"k": "line", "pts": w["pts"], "color": "wire", "w": WIRE_W})
    for j in model.junctions:
        pen.ops.append({"k": "circle", "c": j, "r": 0.45, "fill": True,
                        "color": "wire", "w": WIRE_W})
    for lb in model.labels:
        pen.ops.append({"k": "text", "p": lb["at"], "s": lb["text"],
                        "size": FONT * 0.9, "anchor": lb["anchor"], "color": lb["color"]})
    return pen.ops


def render_svg(design, model, path):
    ops = _collect_ops(design, model)
    x0, y0, x1, y1 = model.bbox
    W, H = x1 - x0, y1 - y0
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W*8:.0f}" height="{H*8:.0f}" '
         f'viewBox="{x0:.3f} {-y1:.3f} {W:.3f} {H:.3f}">',
         f'<rect x="{x0:.3f}" y="{-y1:.3f}" width="{W:.3f}" height="{H:.3f}" fill="#fff"/>']
    for op in ops:
        c = COLORS.get(op.get("color", "sym"), "#000")
        if op["k"] == "line":
            pts = " ".join(f"{p[0]:.3f},{-p[1]:.3f}" for p in op["pts"])
            o.append(f'<polyline points="{pts}" fill="{c if op.get("fill") else "none"}" '
                     f'stroke="{c}" stroke-width="{op["w"]:.3f}" '
                     f'stroke-linecap="round" stroke-linejoin="round"/>')
        elif op["k"] == "circle":
            cx, cy = op["c"][0], -op["c"][1]
            o.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{op["r"]:.3f}" '
                     f'fill="{c if op.get("fill") else "#fff"}" stroke="{c}" '
                     f'stroke-width="{op["w"]:.3f}"/>')
        elif op["k"] == "text":
            anc = {"mm": "middle", "lm": "start", "rm": "end"}.get(op["anchor"], "middle")
            o.append(f'<text x="{op["p"][0]:.3f}" y="{-op["p"][1]:.3f}" '
                     f'font-family="Arial, DejaVu Sans, sans-serif" font-size="{op["size"]:.3f}" '
                     f'fill="{c}" text-anchor="{anc}" dominant-baseline="central">'
                     f'{_esc(op["s"])}</text>')
    o.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_png(design, model, path, target_px=1900):
    from PIL import Image, ImageDraw, ImageFont
    ops = _collect_ops(design, model)
    x0, y0, x1, y1 = model.bbox
    W, H = x1 - x0, y1 - y0
    s = target_px / max(W, H)
    img = Image.new("RGB", (int(W * s) + 2, int(H * s) + 2), "white")
    d = ImageDraw.Draw(img)

    def T(p):
        return ((p[0] - x0) * s, (y1 - p[1]) * s)

    fp = None
    for cand in ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(cand):
            fp = cand; break
    cache = {}

    def font(sz):
        px = max(8, int(sz * s))
        if px not in cache:
            cache[px] = ImageFont.truetype(fp, px) if fp else ImageFont.load_default(size=px)
        return cache[px]

    for op in ops:
        c = COLORS.get(op.get("color", "sym"), "#000")
        if op["k"] == "line":
            pts = [T(p) for p in op["pts"]]
            wpx = max(1, int(op["w"] * s))
            if op.get("fill"):
                d.polygon(pts, fill=c)
            else:
                d.line(pts, fill=c, width=wpx, joint="curve")
        elif op["k"] == "circle":
            cx, cy = T(op["c"]); r = op["r"] * s
            box = [cx - r, cy - r, cx + r, cy + r]
            if op.get("fill"):
                d.ellipse(box, fill=c)
            else:
                d.ellipse(box, fill="white", outline=c, width=max(1, int(op["w"] * s)))
        elif op["k"] == "text":
            px, py = T(op["p"])
            d.text((px, py), op["s"], fill=c, font=font(op["size"]),
                   anchor={"mm": "mm", "lm": "lm", "rm": "rm"}.get(op["anchor"], "mm"))
    img.save(path)
    return img.size


# ---------------------------------------------------------------- Virtuoso 发射器


PIN_DEFAULT = {
    "resistor": {"1": "PLUS", "2": "MINUS"},
    "capacitor": {"1": "PLUS", "2": "MINUS"},
    "inductor": {"1": "PLUS", "2": "MINUS"},
    "vsource": {"1": "PLUS", "2": "MINUS"},
    "isource": {"1": "PLUS", "2": "MINUS"},
    "nmos": {"g": "G", "d": "D", "s": "S"},
    "pmos": {"g": "G", "d": "D", "s": "S"},
    "nmos4": {"g": "G", "d": "D", "s": "S", "b": "B"},
    "pmos4": {"g": "G", "d": "D", "s": "S", "b": "B"},
    "gnd": {"0": "gnd!"},
}


def _sym(map_entry, master):
    if isinstance(map_entry, dict):
        return (
            map_entry["lib"],
            map_entry["cell"],
            map_entry.get("pins") or PIN_DEFAULT.get(master, {}),
            map_entry.get("pin_offsets") or {},
            map_entry.get("orient") or None,
        )
    return map_entry[0], map_entry[1], PIN_DEFAULT.get(master, {}), {}, None


PIN_OFF = {
    ("analogLib", "res", "R0"): {"PLUS": (0.0, 0.0), "MINUS": (0.0, -0.375)},
    ("analogLib", "res", "R90"): {"PLUS": (0.0, 0.0), "MINUS": (0.375, 0.0)},
    ("analogLib", "cap", "R0"): {"PLUS": (0.0, 0.0), "MINUS": (0.0, -0.375)},
    ("analogLib", "cap", "R90"): {"PLUS": (0.0, 0.0), "MINUS": (0.375, 0.0)},
    ("analogLib", "ind", "R0"): {"PLUS": (0.0, 0.0), "MINUS": (0.0, -0.375)},
    ("analogLib", "ind", "R90"): {"PLUS": (0.0, 0.0), "MINUS": (0.375, 0.0)},
}
# 二端无源件默认水平（教科书画法）；电容保持竖直以便下地。
# 具体 PDK 器件的 pin_offsets / orient 可在 --map JSON 中按器件条目自定义传入，避免硬编码工艺库数据。
ORIENT = {("analogLib", "res"): "R90"}
PITCH_X = 2.2


def emit_skill_realpins(design, model, lib, cell, sym_map):
    """Straight-wire schematic: place on a staircase using measured pin offsets.

    Offsets are measured once per symbol on the real PDK (see
    references/virtuoso-realpins.md). Wiring still resolves real pin
    coordinates inside Virtuoso, so a wrong offset shows up as a bend,
    not as a wrong connection.
    """
    L = []
    A = L.append
    A('; circuit-schematic emitter (staircase + real pins)')
    A('; design: %s' % (design.title or design.design))
    A('(define (csPinPt cv ref tname)')
    A('  (let ((pt nil) (iv nil) (f nil) (bb nil))')
    A('    (foreach i cv~>instances (when (equal i~>name ref) (setq iv i)))')
    A('    (when iv')
    A('      (foreach it iv~>instTerms')
    A('        (when (equal it~>name tname)')
    A('          (foreach p it~>term~>pins')
    A('            (setq f p~>fig)')
    A('            (when f')
    A('              (setq bb f~>bBox)')
    A('              (when bb')
    A('                (setq pt (dbTransformPoint')
    A('                           (list (times (plus (car (car bb)) (car (cadr bb))) 0.5)')
    A('                                 (times (plus (cadr (car bb)) (cadr (cadr bb))) 0.5))')
    A('                           iv~>transform))))))))')
    A('    pt))')
    A('(define (csWire cv a b)')
    A('  (when (and a b)')
    A('    (let ((ax (car a)) (ay (cadr a)) (bx (car b)) (by (cadr b)))')
    A('      (if (or (lessp (abs (difference ay by)) 0.0001)')
    A('              (lessp (abs (difference ax bx)) 0.0001))')
    A('          (schCreateWire cv "draw" "full" (list a b) 0.0625 0.0625 0.0)')
    A('        (schCreateWire cv "draw" "full" (list a (list ax by) b) 0.0625 0.0625 0.0)))))')
    A('(define (csStub cv pt dx dy nm)')
    A('  (when pt')
    A('    (let ((q (list (plus (car pt) dx) (plus (cadr pt) dy))) (w nil) (e nil))')
    A('      (setq w (schCreateWire cv "draw" "full" (list pt q) 0.0625 0.0625 0.0))')
    A('      (when w')
    A('        (setq e (list (plus (car pt) (times 0.5 dx)) (plus (cadr pt) (times 0.5 dy))))')
    A('        (schCreateWireLabel cv (car w) e nm "lowerLeft" "R0" "fixed" 0.08 nil)))))')
    A('(define (csLabel cv wid nm)')
    A('  (when wid')
    A('    (let ((w (car wid)) (p nil) (q nil))')
    A('      (when w (setq p (car w~>points)))')
    A('      (when p')
    A('        (setq q (list (plus (car p) 0.12) (plus (cadr p) 0.12)))')
    A('        (schCreateWireLabel cv w q nm "lowerLeft" "R0" "fixed" 0.08 nil)))))')

    order = list(model.placed.keys())
    sym = {}
    pins = {}
    custom_off = {}
    custom_orient = {}
    for ref in order:
        pl = model.placed[ref]
        ml, mc, pm, po, ori = _sym(sym_map.get(pl.inst.master, [lib, pl.inst.master]), pl.inst.master)
        sym[ref] = (ml, mc)
        pins[ref] = pm
        if po:
            custom_off[ref] = {k: (float(v[0]), float(v[1])) for k, v in po.items()}
        if ori:
            custom_orient[ref] = ori

    def orient_of(ref):
        ml, mc = sym[ref]
        return custom_orient.get(ref) or ORIENT.get((ml, mc), "R0")

    def off(ref, pin):
        ml, mc = sym[ref]
        tname = pins[ref].get(pin, pin)
        if ref in custom_off and tname in custom_off[ref]:
            return custom_off[ref][tname]
        return PIN_OFF.get((ml, mc, orient_of(ref)), {}).get(tname, (0.0, 0.0))

    # ---- 阶梯：让相连的两个引脚同高（一次传播）
    posY = {ref: 0.0 for ref in order}
    for _pass in range(2):
        for net in design.nets:
            eps = [(r, p) for (r, p) in design.nets[net] if r in posY]
            if len(eps) != 2:
                continue
            (ra, pa), (rb, pb) = eps
            if ra == rb:
                continue
            ya = posY[ra] + off(ra, pa)[1]
            ob = off(rb, pb)[1]
            posY[rb] = ya - ob

    posX = {ref: i * PITCH_X for i, ref in enumerate(order)}
    # 显式坐标优先（layout.at），套筒式等对称结构必须自己摆
    for ref in order:
        at = model.placed[ref].inst.hint.get("at")
        if at:
            posX[ref], posY[ref] = float(at[0]), float(at[1])

    # ---- 电源轨几何（提前算：放符号时要用轨端点）
    supply_geom = {}
    for _cls, _nets in (design.supplies or {}).items():
        for _net in _nets:
            _pts = []
            for _r, _pin in design.nets.get(_net, []):
                if _r not in posX:
                    continue
                _ox, _oy = off(_r, _pin)
                _pts.append((posX[_r] + _ox, posY[_r] + _oy))
            if not _pts:
                continue
            _ys = [p[1] for p in _pts]
            _rail = (max(_ys) + 0.45) if _cls == "vdd" else (min(_ys) - 0.45)
            _xs = [p[0] for p in _pts]
            supply_geom[_net] = (_pts, _rail, min(_xs), max(_xs))

    A('(let ((cv nil))')
    A('  (setq cv (dbOpenCellViewByType "%s" "%s" "schematic" "schematic" "a"))' % (lib, cell))
    A('  (unless cv (error "cannot open cellview"))')
    A('  (unless (null cv~>instances) (error "cell already has instances; clear it first"))')
    for ref in order:
        ml, mc = sym[ref]
        A('  (dbCreateInstByMasterName cv "%s" "%s" "symbol" "%s" list(%.5f %.5f) "%s" 1)'
          % (ml, mc, ref, posX[ref], posY[ref], orient_of(ref)))

    # ---- 端口：与锚点引脚同高
    port_expr = {}
    port_side = {}
    xmax = max(posX.values()) if posX else 0.0
    for net, po in model.ports.items():
        if po["dir"] == "output":
            master, direction, xe = "opin", "output", xmax + PITCH_X + 0.5
        elif po["dir"] == "inout":
            master, direction, xe = "iopin", "inout", xmax + PITCH_X + 0.5
        else:
            master, direction, xe = "ipin", "input", -PITCH_X + 0.5
        anchor = None
        for r, p in design.nets.get(net, []):
            if r in posY:
                anchor = (r, p)
                break
        if anchor is None:
            continue
        ref0, pin0 = anchor
        y = posY[ref0] + off(ref0, pin0)[1]
        at = (po.get("at") if isinstance(po, dict) else None)
        if at:
            xe, y = float(at[0]), float(at[1])
        pname = "P_%s" % net
        port_side[net] = "left" if xe < posX.get(ref0, 0.0) else "right"
        A('  (dbCreateInstByMasterName cv "basic" "%s" "symbol" "%s" list(%.5f %.5f) "R0" 1)'
          % (master, pname, xe, y))
        port_expr[net] = '(csPinPt cv "%s" "%s")' % (pname, master)

    # ---- 电源符号：锚点引脚正下方 1.2
    SUP_SYM = {"vdd": ("vdd", "vdd!", 1), "vss": ("vss", "vss!", -1), "gnd": ("gnd", "gnd!", -1)}
    gnd_ref = {}
    gnd_xy = {}
    sup_anchor = {}
    for cls, nets in (design.supplies or {}).items():
        cellname, termname, side = SUP_SYM.get(cls, ("gnd", "gnd!", -1))
        for net in nets:
            # 取最外侧的脚：vdd 用最高、vss/gnd 用最低。
            # 竖桩只碰这一个脚，不穿越栈内其他引脚（否则会把相邻引脚短接）。
            cands = []
            for r, p in design.nets.get(net, []):
                if r in posY:
                    _o2 = off(r, p)
                    cands.append((posY[r] + _o2[1], r, p, _o2))
            if not cands:
                continue
            cands.sort()
            _y, ref0, pin0, _po = cands[-1] if side > 0 else cands[0]
            sup_anchor[net] = (ref0, pin0)
            gx = posX[ref0] + _po[0]
            gy = _y + side * 0.8
            name = "P_%s" % net
            A('  (dbCreateInstByMasterName cv "basic" "iopin" "symbol" "%s" list(%.5f %.5f) "R0" 1)'
              % (name, gx, gy))
            gnd_ref[net] = (name, termname)
            gnd_xy[net] = (gx, gy)

    # ---- 先存盘重开：新建实例的 instTerm 只有在重开后才能解析
    A('  (dbSave cv)')
    A('  (dbClose cv)')
    A('  (setq cv (dbOpenCellViewByType "%s" "%s" "schematic" "schematic" "a"))' % (lib, cell))

    # ---- 电源轨
    for _net, (_pts, _rail, _xmin, _xmax) in ([] if True else supply_geom.items()):
        A('  ; supply rail %s' % _net)
        A('  (schCreateWire cv "draw" "full" (list (list %.5f %.5f) (list %.5f %.5f)) 0.0625 0.0625 0.0)'
          % (_xmin - 0.4, _rail, _xmax + 0.75, _rail))
        for (_px, _py) in _pts:
            # 先向右让开器件本体，再竖降到轨（否则竖线会穿过源漏脚 → 短路）
            _sx = _px + 0.35
            if abs(_sx - _px) > 1e-6:
                A('  (schCreateWire cv "draw" "full" (list (list %.5f %.5f) (list %.5f %.5f)) 0.0625 0.0625 0.0)'
                  % (_px, _py, _sx, _py))
            if abs(_py - _rail) > 1e-6:
                A('  (schCreateWire cv "draw" "full" (list (list %.5f %.5f) (list %.5f %.5f)) 0.0625 0.0625 0.0)'
                  % (_sx, _py, _sx, _rail))

    # ---- 连线
    def stub_dir(pin):
        """引脚朝外的方向：栅极在左，源漏衬底在右（典型 4 端 MOS 符号，按实际 PDK 符号校准）。"""
        return (-0.6, 0.0) if pin == "g" else (0.6, 0.0)

    supply_nets = {n for ns in (design.supplies or {}).values() for n in ns}
    label_all = set(design.label_nets or []) | supply_nets

    n_wire = 0
    for net in sorted(design.nets.keys()):
        if net in label_all:
            A('  ; net %s (label-joined)' % net)
            for r, p in design.nets[net]:
                dx, dy = stub_dir(p)
                A('  (csStub cv (csPinPt cv "%s" "%s") %.2f %.2f "%s")'
                  % (r, pins[r].get(p, p), dx, dy, net))
            if net in gnd_ref:
                nm, tm = gnd_ref[net]
                cls = next((c for c, ns in (design.supplies or {}).items() if net in ns), "gnd")
                # 端口符号的引脚热点就在其原点邻域，用 csPinPt 两端连线（已验证可连）
                _ar, _ap = sup_anchor.get(net, (None, None))
                if _ar:
                    A('  (csWire cv (csPinPt cv "%s" "iopin") (csPinPt cv "%s" "%s"))'
                      % (nm, _ar, pins[_ar].get(_ap, _ap)))
                continue
                _sx, _sy = gnd_xy[net]          # 符号引脚就在其原点，用已知坐标即可
                A('  (csStub cv (list %.5f %.5f) 0.0 %.2f "%s")' % (_sx, _sy, dy, net))
            if net in port_expr:
                sx = -0.6 if port_side[net] == "left" else 0.6
                A('  (csStub cv %s %.2f 0.0 "%s")' % (port_expr[net], sx, net))
            continue
        pts = []
        for r, p in design.nets[net]:
            if r not in posY:
                continue
            pts.append('(csPinPt cv "%s" "%s")' % (r, pins[r].get(p, p)))
        if net in port_expr:
            pts.append(port_expr[net])
        if net in gnd_ref:
            nm, tm = gnd_ref[net]
            pts.append('(csPinPt cv "%s" "%s")' % (nm, tm))
        if len(pts) < 2:
            continue
        A('  ; net %s' % net)
        label = net if (net not in gnd_ref and len(net) <= 10) else None
        for i in range(len(pts) - 1):
            if i == 0 and label:
                A('  (let ((w (csWire cv %s %s))) (csLabel cv w "%s"))' % (pts[i], pts[i + 1], label))
            else:
                A('  (csWire cv %s %s)' % (pts[i], pts[i + 1]))
            n_wire += 1

    A('  (dbSave cv)')
    A('  (dbClose cv)')
    A('  (printf "%s/%s done inst=%d seg=%d")' % (lib, cell, len(order), n_wire))
    A('  t)')
    return "\n".join(L) + "\n"

def emit_skill(design: Design, model: Model, lib: str, cell: str,
               sym_map: dict | None = None) -> str:
    sym_map = sym_map or {}
    def V(p):
        return f"{p[0]*GRID:.5f}:{p[1]*GRID:.5f}"

    L = []
    L.append(f'; circuit-schematic emitter — 由 netlist 确定性生成，勿手改')
    L.append(f'; 设计: {design.design} {design.title}')
    L.append(f'; master 需已存在于目标库: {", ".join(sorted({i.master for i in design.instances}))}')
    L.append('(let ((cv nil))')
    L.append(f'  (unless (ddGetObj "{lib}" "{cell}")')
    L.append(f'    (error "cell {lib}/{cell} 不存在，先建库/建 cell"))')
    L.append(f'  (setq cv (dbOpenCellViewByType "{lib}" "{cell}" "schematic" "schematic" "a"))')
    L.append('  (unless cv (error "打不开 cellview"))')
    L.append('  ; 防重复: 目标 cell 必须为空。要覆盖请手工执行:')
    L.append('  ;   (foreach sh cv~>shapes (dbDeleteObject sh))')
    L.append('  (unless (null cv~>instances)')
    L.append('    (error "cell 已有 %d 个实例，拒绝重复绘制" (length cv~>instances)))')
    L.append('  ; ---- 实例')
    for ref, pl in sorted(model.placed.items(), key=lambda kv: (kv[1].col, kv[0])):
        ml, mc, _pm, _po, _ori = _sym(sym_map.get(pl.inst.master, [lib, pl.inst.master]), pl.inst.master)
        L.append(f'  (dbCreateInstByMasterName cv "{ml}" "{mc}" "symbol" '
                 f'"{ref}" list({pl.x*GRID:.5f} {pl.y*GRID:.5f}) "R0" 1)')
    L.append('  ; ---- 走线 (含网名标签)')
    for w in model.wires:
        pts = " ".join(V(p) for p in w["pts"])
        L.append(f'  (let ((wid (schCreateWire cv "draw" "full" list({pts}) 0.0625 0.0625 0.0)))')
        # 把网名贴到第一段足够长的水平线上
        lbl = None
        for a, b in zip(w["pts"], w["pts"][1:]):
            if abs(a[1] - b[1]) < EPS and abs(b[0] - a[0]) > 3:
                lbl = ((a[0] + b[0]) / 2, a[1]); break
        if lbl:
            L.append(f'    (when wid (schCreateWireLabel cv wid list({V(lbl)}) "{w["net"]}" '
                     f'"lowerLeft" "R0" "fixed" 0.08 nil))')
        L.append('    t)          ; let needs at least one body form')
    L.append('  ; ---- 端口')
    for net, po in model.ports.items():
        if po["dir"] == "output":
            master, direction = "opin", "output"
        elif po["dir"] == "inout":
            master, direction = "iopin", "inputOutput"
        else:
            master, direction = "ipin", "input"
        L.append(f'  (let ((m (dbOpenCellViewByType "basic" "{master}" "symbol" "" "r")))')
        L.append(f'    (when m (schCreatePin cv m "{net}" "{direction}" nil '
                 f'list({po["x"]*GRID:.5f} {po["y"]*GRID:.5f}) "R0")))')
    L.append('  (dbSave cv)')
    L.append('  (dbClose cv)')
    _msg = "circuit-schematic: %s/%s done inst=%d wire=%d\\n" % (lib, cell, len(model.placed), len(model.wires))
    L.append('  (printf "' + _msg + '")')
    L.append('  t)')
    return "\n".join(L)


# ---------------------------------------------------------------- CLI

def _report(design, model, res) -> str:
    st = res["stats"]
    L = [f"# 原理图校验报告 — {design.design}"]
    if design.title:
        L.append(f"\n**{design.title}**\n")
    L.append(f"- 器件 {st['instances']} · 引脚 {st['pins']} · 网络 {st['nets']} · 走线段 {st['segments']}")
    L.append(f"- 结论 **{'PASS' if res['ok'] else 'FAIL'}** "
             f"(error {st['errors']} / warning {st['warnings']} / 短路 {st['shorts']})")
    if res["errors"]:
        L.append("\n## 错误\n")
        L += [f"- {e}" for e in res["errors"]]
    if res["warnings"]:
        L.append("\n## 警告\n")
        L += [f"- {w}" for w in res["warnings"]]
    if res["ok"]:
        L += ["\n## 通过项\n",
              "- G1 器件包围盒不重叠",
              "- G3 走线全部水平/垂直",
              "- G5 不同网络无共线重叠（无视觉短路）",
              "- G6 每个网络的图元几何连通",
              "- G7 每个引脚与端口都落在本网络走线上"]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="structured netlist -> schematic")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check"); c.add_argument("netlist"); c.add_argument("--json", action="store_true")
    d = sub.add_parser("draw"); d.add_argument("netlist"); d.add_argument("-o", "--out", default="out")
    d.add_argument("--no-labels", action="store_true"); d.add_argument("--px", type=int, default=1900)
    s = sub.add_parser("style", help="按 Analog Canvas 版图口径度量紧凑度")
    s.add_argument("netlist"); s.add_argument("--json", action="store_true")

    k = sub.add_parser("skill"); k.add_argument("netlist")
    k.add_argument("-l", "--lib", required=True); k.add_argument("-c", "--cell", required=True)
    k.add_argument("-o", "--out", required=True)
    k.add_argument("--map", default=None, help="符号映射 JSON: {master: {lib,cell,pins,pin_offsets?,orient?}} 或 [lib,cell]")

    a = ap.parse_args(argv)
    try:
        design = load_netlist(a.netlist)
    except (NetlistError, json.JSONDecodeError) as e:
        print(f"FAIL 网表: {e}", file=sys.stderr)
        return 2

    explicit = (a.cmd == "skill" and bool(design.instances)
                and all(i.hint.get("at") for i in design.instances))
    if explicit:
        model = build_explicit_model(design)
        res = {"ok": True, "errors": [],
               "warnings": ["显式坐标放置：离线几何闸门不适用，验收改为 Virtuoso 读回网表"],
               "stats": {"instances": len(design.instances),
                         "pins": sum(len(i.pins) for i in design.instances),
                         "nets": len(design.nets), "segments": 0,
                         "errors": 0, "warnings": 1, "shorts": 0}}
    else:
        model = build_model(design, label_nets=not getattr(a, "no_labels", False))
        res = verify(design, model)

    if a.cmd == "check":
        print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else _report(design, model, res))
        return 0 if res["ok"] else 1

    if a.cmd == "draw":
        os.makedirs(a.out, exist_ok=True)
        svg = os.path.join(a.out, f"{design.design}.svg")
        png = os.path.join(a.out, f"{design.design}.png")
        rpt = os.path.join(a.out, f"{design.design}.report.md")
        render_svg(design, model, svg)
        size = render_png(design, model, png, a.px)
        with open(rpt, "w", encoding="utf-8") as f:
            f.write(_report(design, model, res) + "\n")
        print(f"SVG  {svg}")
        print(f"PNG  {png} {size[0]}x{size[1]}")
        print(f"RPT  {rpt}")
        print(f"{'PASS' if res['ok'] else 'FAIL'} error={res['stats']['errors']} "
              f"warning={res['stats']['warnings']} shorts={res['stats']['shorts']}")
        for e in res["errors"][:20]:
            print("  -", e)
        return 0 if res["ok"] else 1

    if a.cmd == "style":
        m = style_metrics(design, model)
        if a.json:
            print(json.dumps(m, ensure_ascii=False, indent=2))
        else:
            print(f"# 版图度量 {design.design}  ({m['instances']} 器件)")
            print(f"原点包围盒 {m['bbox_origins'][0]} x {m['bbox_origins'][1]} Canvas单位")
            print(f"利用率   {m['utilization']:.3f}   (目标 {m['targets']})")
            print(f"长宽比   {m['aspect']}      (<=3.5)")
            print(f"最近邻中位 {m['nn_median']}  最小间距 {m['min_spacing']}  (>=55)")
            print(f"纵向间距 {m['row_pitch']}")
            print(f"列间距   {m['col_pitch']}")
            print("未达标: " + (", ".join(k for k, v in m['checks'].items() if not v) or "无"))
        return 0 if m["ok"] else 1

    if a.cmd == "skill":
        sym = {}
        if getattr(a, "map", None):
            sym = json.load(open(a.map, encoding="utf-8"))
            txt = emit_skill_realpins(design, model, a.lib, a.cell, sym)
        else:
            txt = emit_skill(design, model, a.lib, a.cell, sym)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
        print(f"SKILL {a.out} lib={a.lib} cell={a.cell} "
              f"{'PASS' if res['ok'] else 'FAIL(勿上机)'}")
        return 0 if res["ok"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
