---
name: rf-wakeup-receiver
description: >
  Design, analyze, and verify ultra-low-power (nW-class) RF envelope-detector-first
  wake-up receivers (WuRX) using passive gate-biased subthreshold Dickson 1-D and
  2-D spatial-folding envelope detectors (SFED), high-Q L-type matching networks,
  cross-connected self-biased baseband OTAs, asymmetric-cap StrongARM comparators,
  UHVT ring oscillators, and 2x-oversampled sliding-window correlators in Spectre.
---

# RF Wake-Up Receiver (WuRX) & 2-D SFED Design Skill

Use this skill when designing or reproducing passive ED-first OOK wake-up receivers
targeting nW-class power, multi-ISM bands (433/910/2410 MHz), and sub-10-ms latency.

## Core Design Equations

See [sfed-equations-and-testbenches.md](references/sfed-equations-and-testbenches.md)
for the complete analytical derivation (Zhu et al., *IEEE JSSC* 2026, Eq. 1–18),
Spectre testbench templates, and SNR/sensitivity waterfall extraction workflow.

### Key Architectural Rules

1. **WuRX Figure of Merit (FoM)**:
   $$\text{FoM} = \text{Sensitivity (dBm)} + 5\log_{10}\left(\frac{\text{Latency}}{1\text{ s}}\right) + 10\log_{10}\left(\frac{P_{\text{total}}}{1\text{ mW}}\right)$$
2. **Optimal ED Input Resistance ($R_{\text{opt}}$)**:
   $$R_{\text{opt}} = \frac{Q_S}{\omega_0 C_L}$$
   Tune $R_{\text{in,ed}}$ exponentially with the subthreshold gate bias $V_G$ across ISM bands
   (e.g., 36/18/7 k$\Omega$ at 433/910/2410 MHz for $Q_S \approx 100\text{--}120$, $C_L \approx 1\text{--}1.2$ pF).
3. **2-D Spatial-Folding Scaling** ($M$ parallel paths, $N_u$ transistors/path, $N = M N_u$ total):
   - Voltage conversion gain increases by $\eta_\alpha = M \frac{1 - \alpha^{2N_u}}{1 - \alpha^{2N}}$ (up to $M\times$).
   - Baseband $-3\text{-dB}$ bandwidth expands by strictly **$M^2\times$**:
     $$\text{BW}_{2\text{D}} = \frac{1}{\pi M N_u^3 R_{\text{in,ed}} C_D} = M^2 \cdot \text{BW}_{1\text{D}}$$
   - Intrinsic SNR improves by $\eta_\alpha^2$ (up to $M^2\times$ in deep saturation), and subsequent BB amplifier input-referred noise power is suppressed by $1/M$.
4. **Gate-Bias Isolation Pitfall (CRITICAL)**:
   In an $M$-path, $N_u$-transistor SFED, there are $M N_u / 2$ Config-2 gates AC-coupled to $v_{\text{in}}$ via $C_G$ and biased to $V_G$ through $R_G$. At RF, all $R_G$ resistors appear in parallel ($R_G / (MN_u/2)$). Always enforce:
   $$\frac{R_G}{M N_u / 2} \gg R_{\text{in,ed}}$$
   For $M=8, N_u=64$ (256 Config-2 transistors) and $R_{\text{in,ed}} = 36\text{ k}\Omega$, use $R_G \ge 100\text{--}200\text{ M}\Omega$ (or an off-state MOS pseudo-resistor).
5. **Dual-Polarity Differential Outputs**:
   Flip drain and source on half ($M/2$) of the spatial paths to produce inverted baseband outputs directly without a balun or active inverter; verify the drain-source asymmetry penalty (~0.9 dB typical).
6. **Sub-nW Baseband Stack ($V_{\text{DD}} = 0.4\text{ V}$)**:
   - Cross-connected self-biased OTAs with asymmetric pseudo-resistors and output noise-limiting cap $C_f$.
   - StrongARM comparator with HVT clock switches and intentional output capacitance mismatch $\Delta C = C_H - C_N$ setting built-in input-referred offset $V_{\text{OS}} \approx -V_{\text{TH,N}}(C_N/C_H - C_H/C_N)/2$ (note sign: $C_H > C_N$ gives $V_{\text{OS}} < 0$, positive trip point $+|V_{\text{OS}}|$).
   - Add $\ge 2\text{ G}\Omega$ DC bias resistors after AC-coupling caps at the comparator inputs so DCOP converges cleanly.
   - 3-stage UHVT RO with 3 stacked NMOS pull-downs and $0^\circ/120^\circ/240^\circ$ phase MUX for $2\times$-oversampled correlator clock alignment.
7. **Spectre Verification Order**:
   1. Subthreshold MOS characterization (`dc` sweep of $V_{GS}$ & $V_{DS}$ around 0 V to extract $n$, $I_S$, $r_{o0}$).
   2. 1-D vs 2-D SFED comparison (`tran` with CW RF burst / envelope step, or `hb`/`pss` + `noise`/`hbnoise`).
   3. L-type MN + SFED S-parameters (`sp` for $S_{11}$) and passive voltage gain (`ac` / `sp`).
   4. Individual BB blocks (`dc`, `ac`, `noise`, `tran`, `montecarlo` mismatch).
   5. Multi-timescale top-level integration (true RF OOK transient + BB-noise MDR/FAR waterfall + PVT corners).
