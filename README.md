# IC Design Agent Skills

Three agent skills for IC designers who work with AI coding/research assistants daily. Each skill is a self-contained `SKILL.md` playbook (YAML frontmatter + Markdown) that encodes a working methodology — what to check first, what evidence to demand, and what mistakes to avoid — so an agent behaves like a careful design/verification/research partner instead of a generic chatbot.

## The skills

| Skill | What it does | Use it when |
|---|---|---|
| [`skills/ic-design-research`](skills/ic-design-research/SKILL.md) | RTL review checklist, synthesis & timing analysis (WNS/TNS, constraints, critical paths), EDA log triage, PPA trade-off discipline | Reviewing Verilog/SystemVerilog, debugging synthesis/timing reports, comparing design options |
| [`skills/hdl-verification`](skills/hdl-verification/SKILL.md) | Verification planning, self-checking testbenches, SVA assertions, coverage, formal verification, waveform failure localization | Writing/debugging testbenches, planning coverage, chasing simulation failures |
| [`skills/ai-paper-research`](skills/ai-paper-research/SKILL.md) | Literature search & screening, close reading, cross-paper comparison matrices, reproduction planning (arXiv / IEEE / ISSCC / DAC / JSSC) | Surveying a topic, comparing published results fairly, planning a reproduction |

Also included: [`scripts/eda_log_scan.py`](scripts/eda_log_scan.py) — a zero-dependency Python helper that summarizes an EDA log (error/warning counts, timing-slack and violation lines with line numbers) before you read the raw log.

```bash
python3 scripts/eda_log_scan.py <logfile> [max_lines_per_section]
python3 scripts/eda_log_scan.py <logfile> --json            # for agents/CI
python3 scripts/eda_log_scan.py <logfile> --fail-on-error   # exit 1 on errors
python3 scripts/eda_log_scan.py - --fail-on-warning         # stdin, exit 1 on warnings
python3 -m unittest discover -s tests -v                    # offline tests
```

`Critical Warning` lines count as errors only (not also as warnings),
and zero-count summary lines (`Error: 0`, `0 error found`) do not
count, so `--fail-on-error` stays green on clean runs. The summary
also reports the worst (smallest) numeric WNS/TNS value in the log
(`slack_min` in `--json` output; `null` when none is reported) —
scientific notation, leading-dot fractions (`WNS -.5`) and repeated
values on one line are handled, plural `errors`/`warnings` count too, and
a negative WNS/TNS trips `--fail-on-error` even when the log never
spells out "negative slack".

## Which agents

The skills follow the common `SKILL.md` convention (frontmatter `name` + `description`, Markdown body) used by Claude Code, Codex, and other skill-aware agents. The body text is plain methodology, so it also works pasted into any assistant's system/project instructions.

## How to use

1. Copy a skill folder into your agent's skills directory (e.g. `~/.claude/skills/`, `.codex/skills/`, or your framework's equivalent), keeping the folder name.
2. Or reference the `SKILL.md` from your project instructions (`AGENTS.md`, `CLAUDE.md`, …).
3. Keep `scripts/eda_log_scan.py` somewhere on your path if you use the ic-design-research skill's log-triage step.

Skill bodies are written in Chinese (the author's working language) with English frontmatter; the checklists translate mechanically if you prefer English.

## 中文简介

面向 IC 设计研究者的三套 AI agent 技能：IC 设计研究（RTL 审查、综合/时序分析、EDA 日志排障、PPA 对比）、HDL 验证（验证计划、自检 testbench、断言/覆盖率/形式验证、波形定位）、AI 与论文研究（检索筛选、精读对比、复现计划）。每套都是一个可直接放入 agent skills 目录的 `SKILL.md`，另附零依赖的 EDA 日志扫描脚本。

## License

[MIT](LICENSE)
