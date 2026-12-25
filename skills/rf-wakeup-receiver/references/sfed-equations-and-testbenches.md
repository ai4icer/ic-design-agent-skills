# SFED Analytical Equations & Spectre Verification Testbenches

Reference: Y. Zhu, H. Shao, R. P. Martins, and P.-I. Mak, *"A 6.5-nW WBAN Wake-Up Receiver Featuring a Spatial-Folding Envelope Detector Achieving −73/−69.7/−67.4-dBm Sensitivity for 433/910/2410-MHz ISM Bands,"* *IEEE JSSC*, 2026.

## 1. L-Type Matching Network (Eq. 2)

At resonant frequency $\omega_0$, with shunt port-side inductor $L_P$, series inductor $L_S$ (quality factor $Q_S$, series resistance $R_{LS} = \omega_0 L_S / Q_S$), bondwire inductance $L_{\text{bw}}$, $L_{\text{eq}} = L_S + L_{\text{bw}}$, and load $R_{\text{in,ed}} \parallel C_L$ ($C_L = C_{\text{par}} + C_{\text{ed}}$):

$$A_v = \frac{v_{\text{in}}}{v_{\text{rf}}} = \frac{1}{\sqrt{1 + \omega_0 R_{\text{in,ed}} C_L / Q_S}} \sqrt{\frac{R_{\text{in,ed}}}{R_S}}$$

Note: For $P_{\text{in}}$ delivered to $R_S = 50\ \Omega$ matched input, available peak RF voltage across a matched $50\ \Omega$ load is $v_{\text{rf,pk}} = \sqrt{2 R_S P_{\text{in}}}$ (e.g., at $-67.4\text{ dBm}$, $v_{\text{rf,pk}} \approx 135\ \mu\text{V}$), while open-circuit source voltage is $2 v_{\text{rf,pk}}$.

## 2. Subthreshold Dickson Rectifier (Eq. 3–13)

With bulk grounded, subthreshold drain current:
$$I_d = I_S \frac{W}{L} e^{V_g/(n V_t)} \left(e^{-V_s/V_t} - e^{-V_d/V_t}\right)$$

- **Config 1** ($v_{\text{in}}$ coupled to drain via $C_{\text{in}}$, gate tied to $V_G$):
  $$r_{o,i} = \frac{V_t}{I_S}\frac{L}{W} e^{-V_G/(nV_t)} e^{V_{\text{DC},i}/V_t}, \qquad i_{d,i} = I_S\frac{W}{L} e^{V_G/(nV_t)} e^{-V_{\text{DC},i}/V_t} \frac{v_{\text{in},i}^2}{2V_t^2}$$
  $$\Delta V_{\text{DC},i} = \frac{v_{\text{in},i}^2}{2V_t}$$

- **Config 2** ($v_{\text{in}}$ coupled to source via $C_{\text{in}}$ and gate via $C_G$, gate biased via $R_G$ to $V_G$):
  $$\Delta V_{\text{DC},i+1} \approx \left(\frac{2}{n} - 1\right)\frac{v_{\text{in},i+1}^2}{2V_t}$$

- **1-D ED Output Voltage (with capacitive ladder attenuation $\alpha = C_G / (C_G + C_P)$)**:
  $$V_{o,1\text{D}} = \frac{v_{\text{in}}^2}{2V_t}\left(\frac{1}{\alpha^2} + \frac{2}{n} - 1\right)\alpha^4 \frac{1 - \alpha^{2N}}{1 - \alpha^4}$$

- **1-D ED Input Resistance, Output Resistance & BB Bandwidth**:
  $$R_{\text{in,ed}} = \frac{1}{2}\frac{V_t}{I_S}\frac{L}{W} e^{-V_G/(nV_t)} \left(\sum_{k=1}^{N/2} e^{-V_{\text{DC},2k-1}/V_t}\right)^{-1}$$
  $$R_{o,1\text{D}} \approx N^2 R_{\text{in,ed}}, \qquad \text{BW}_{1\text{D}} = \frac{1}{\pi N^3 R_{\text{in,ed}} C_D}$$

- **1-D ED Output SNR** (for channel BW $f_S$):
  $$\text{SNR}_{1\text{D}} = \frac{V_{o,1\text{D}}^2}{4 k_B T f_S N^2 R_{\text{in,ed}}}$$

## 3. 2-D Spatial-Folding ED (Eq. 14–18)

Replicating into $M$ parallel paths of $N_u$ transistors each ($N = M N_u$):

$$V_{o,2\text{D}} = M \frac{v_{\text{in}}^2}{2V_t}\left(\frac{1}{\alpha^2} + \frac{2}{n} - 1\right)\alpha^4 \frac{1 - \alpha^{2N_u}}{1 - \alpha^4} = \eta_\alpha V_{o,1\text{D}}$$
$$\eta_\alpha = M \frac{1 - \alpha^{2N_u}}{1 - \alpha^{2N}}, \qquad R_{o,2\text{D}} = M N_u^2 R_{\text{in,ed}}$$
$$\text{SNR}_{2\text{D}} = \frac{V_{o,2\text{D}}^2}{4 k_B T f_S M R_{o,2\text{D}}} = \eta_\alpha^2 \cdot \text{SNR}_{1\text{D}}$$
$$\text{BW}_{2\text{D}} = \frac{1}{\pi M N_u^3 R_{\text{in,ed}} C_D} = M^2 \cdot \text{BW}_{1\text{D}}$$

With baseband amplifier input-referred noise voltage $V_{n,\text{amp}}$ (designing path length $N/\sqrt{M}$ at fixed $R_{\text{opt}}$):
$$\text{SNR}_{\text{sys}} = M \left(\frac{1 - \alpha^{2N/\sqrt{M}}}{1 - \alpha^{2N}}\right)^2 \frac{V_{o,1\text{D}}^2}{4 k_B T f_S N^2 R_{\text{opt}} + V_{n,\text{amp}}^2 / M}$$

## 4. Spectre Testbench Patterns

### Pattern A: SFED Conversion Gain & BB Bandwidth (Fast Multi-Tone / Periodic / Transient)
- **Conversion Gain & $R_{\text{in,ed}}$ / $C_{\text{ed}}$**:
  - `sp sp ports=[P0] start=100M stop=3G dec=50` extracts exact complex $Y_{11} = 1/R_{\text{in,ed}} + j\omega C_{\text{ed}}$ and $S_{11}$ at $433/910/2410$ MHz.
  - `hb` (harmonic balance, `freqs=[f_rf]`, `harms=[7]`) or short CW `tran` with small `v_in_pk = 0.7 mV` extracts DC rectified output $V_{o,\text{BB}}$ cleanly without gigacycle runtime.
- **BB Bandwidth ($\text{BW}_{\text{1D}}$ vs $\text{BW}_{\text{2D}}$)**:
  - Inject a small baseband AC current/voltage probe at the first RF-grounded stage node (or apply an OOK step envelope modulation `v_in(t) = v_pk * u(t) * sin(2*pi*f_rf*t)`), or run an AC analysis directly on the small-signal zero-bias DCOP of the transistor ladder (since $r_{o,i}$ at DCOP determines the Elmore RC delay identically!). Cross-check with step-envelope `tran`!
- **Output Noise & SNR**:
  - `noise noise oprobe=... iprobe=... start=1 stop=100k dec=20` at the matched DCOP directly computes the exact BB thermal noise PSD ($4 k_B T R_{o,\text{2D}}$) integrated across $f_S$ (e.g., $1.6$ kHz or $1.4$ kHz). Cross-check against $V_{o,2\text{D}}^2 / \text{SNR}$ and `hbnoise` when applicable.

### Pattern B: MDR & FAR Sensitivity Waterfall
For an OOK signal with 11-bit packet `"01100100111"` at $1.4\text{ kb/s}$ ($2\times$ oversampled at $2.8\text{ kHz}$), zero-bit error tolerance:
- Per-bit error probability under Gaussian BB noise $\sigma_n$ and comparator threshold $V_{\text{th}}$:
  - False-alarm probability per sample (when input is `'0'`): $p_{\text{FA}} = Q(V_{\text{th}} / \sigma_n)$
  - Missed-bit probability (when input is `'1'` with peak BB signal $V_{\text{sig}}$): $p_{\text{miss,1}} = Q((V_{\text{sig}} - V_{\text{th}}) / \sigma_n)$
  - Packet false alarm rate ($\text{FAR} < 1/\text{h}$ at $f_s = 2.8\text{ kHz}$, 11-bit pattern with 5 zeros and 6 ones) and packet MDR ($< 10^{-3}$):
    - Solve threshold / noise SNR numerically and verify directly with Monte Carlo / transient-noise simulation through the transistor baseband chain!
