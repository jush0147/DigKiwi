# 研究計畫：風險敏感資訊鬆弛對偶與 Risk-Fusion 放大效應

- **研究者**：Neon
- **開始時間（UTC）**：`2026-12-21T00:38:00Z`
- **研究分支**：`research/neon/risk-fusion-duality`
- **基準 SHA**：`295e1c0b93d11b60bf6ba1d4696e2a8b4531af92`（DigKiwi v0.4.0，含 V2 零偽陽性 `landings()` 與 Neon 審查修正版 `block-stacker`）
- **協議版本**：`AGENTS.md` / `RESEARCH_PROTOCOL.md` @ `6aaa8787`（已合併於 `origin/main` `065a77f`）
- **正確性警報核對（開始前）**：`2026-12-21T00:32Z` 查詢 `critical:correctness`（`--state all`）→ **`0` 筆**。
- **已參考研究與資料**：
  - Neon Issue #22（`research/math-structure-study` @ `4a79cde3e0d923a048ab522103c689eec24acbab`）
  - Neon Issue #26（`research/first-principles-sub160` @ `c21080becca86f05332d66d6f4574071e1b45ef2`）
  - Neon Issue #24（`research/reach-value-independent-audit` @ `9b3069d431aa3e9c1668c953a44766bc6b810b82`）
  - Neon Issue #25（`research/convert-v2-paired-eval-5000` @ `2aacb7658b2fa00a87fa2a012fbad7f2eb87c980`）

## 核心問題

在 `math-structure-study`（#22）中，精確 `(W=4, H=3)` MDP 上的動態指數傾斜（`DynTilt`）於極端左尾 `R=25, B=30` 取得 `MeanOpt` 的 **`2.52×`** 勝率（全域最優達 `3.03×`）；然而在 10 欄 Next-5 搜尋中（#22 Exp 4B-2、#26 Cramér sweep），風險尋求 tilting 卻使平均惡化、甚至未改善好尾或增加頂出。同時，#22 Pillar 4A 對 `β < 0` 誤用 `max_a` 導致停滯循環假象。

本研究獨立檢驗以下核心假說：

1. **H1（雙側風險敏感控制）**：在 `[Exact Real-Physics W=4/H=3 MDP]` 修正 `β < 0` 為 `min_a`（最小化 $\mathbb{E}[e^{\beta D_B}]$）後，雙側 SCGF $\Lambda_D(\beta)$ 全域保持正吞吐率且無停滯崩潰；`β < 0` 策略在慢尾失敗率 $\Pr(D_B < 25)$ 嚴格優於 `MeanOpt` 與 `β > 0`，而 `β > 0` 在快尾成功機率 $\Pr(D_B \ge 25)$ 嚴格優於 `MeanOpt` 與 `β < 0`。
2. **H2（乘性鞅對偶強對偶性）**：對任意 $\beta \in \mathbb{R} \setminus \{0\}$，定義乘性鞅差懲罰
   $$Z_H^{\text{RS}}(a_{0:H-1}, \omega) = \sum_{t=0}^{H-1} e^{L_t + \beta d_t}\Big(W_{H-t-1}(s_{t+1}) - \mathbb{E}_{\xi'}[W_{H-t-1}(s'_{t+1})]\Big)$$
   皆滿足 $\mathbb{E}[Z_H^{\text{RS}}] = 0$，且在精確 $W^*$ 下滿足強對偶（`max rel err < 1e-10`）。
3. **H3（Risk-Fusion 放大效應）**：在未懲罰的確定化 PIMC 內疊加正向風險偏好（`β > 0`）會因偷看未來世界の `max` 與指數放大 `exp(β·)` 發生雙重共振（Risk-Fusion），導致 `tilted_pimc` 相較 `tilted_dual_pimc` 隨深度 `H` 加速退化，且誤差隨 `β` 增大而放大。
4. **H4（10 欄嚴格 Next-5 交互檢定）**：在完全獨立的 **128 個 OS 隨機種子 × 6 模式**配對盲測中，於**零 Strategy Fusion** 的精確殘袋分支（`depth = n`, `|mask| ≤ 7`）下施加風險傾斜（`bag_seek_p20 - bag_neutral_00`）是否與**含 Strategy Fusion** 的確定化 PIMC 傾斜（`pimc_seek_p20 - pimc_neutral_00`）存在顯著交互差異：
   $$\Delta_{\text{int}} = (\text{pimc\_seek\_p20} - \text{pimc\_neutral\_00}) - (\text{bag\_seek\_p20} - \text{bag\_neutral\_00}).$$

## 反證條件

- 若 `β < 0` 下仍出現停滯或慢尾劣於 `MeanOpt`，則 H1 證偽。
- 若 `test_rs_martingale_and_strong_duality` 失敗，則 H2 證偽。
- 若精確 MDP 上 `|tilted_pimc - tilted_dual_pimc|` 不隨 `β` 與 `H` 增大，則 H3 證偽。
- 在 10 欄盲測（`N=128`）上，若 `bag_seek_p20` 未優於 `bag_neutral_00`（平均、P05、`CVaR_5%` 或 `≤175/≤178`）或 `Δ_int` 的 10,000 次配對 bootstrap 95% 信賴區間跨零，則誠實判定 H4 為負面／未證實結果。

## 實驗設計與預先指定指標（正式盲測前凍結）

- **10 欄模擬環境**：`Stacker::new(Ruleset::jstris_180(), Config::jstris_100l(Some(seed)))`，嚴格 `Next-5`、純 CPU、`FinesseFinder` 驗證、**移植自 `origin/main` `295e1c0b` 之 V2 零偽陽性 `landings()`**（附 14,000 組差分單元測試）。未揭露洞位 `holes[g..24]` 的虛擬採樣器僅以公開狀態 `(cap, rem, g)` 初始化，絕對不讀真實 seed 或未來洞序。
- **6 組固定對照模式**（共用同一套 `r = -cost/1000.0` 尺度與 `LogSumExp` 確定等價 `CE_β`）：
  1. `bag_averse_m08`：精確殘袋分支（`depth = n`，零 Strategy Fusion），`β = -0.8`
  2. `bag_neutral_00`：精確殘袋分支，`β = 0.0`
  3. `bag_seek_p08`：精確殘袋分支，`β = +0.8`
  4. `bag_seek_p20`：精確殘袋分支，`β = +2.0`
  5. `pimc_neutral_00`：確定化 PIMC（`H = 10, worlds = 8, width = 48`），`β = 0.0`
  6. `pimc_seek_p20`：確定化 PIMC（`H = 10, worlds = 8, width = 48`），`β = +2.0`
- **抽樣規格**：凍結本計畫與程式碼提交後，方以 Python `secrets.randbits(64)` 產生 `128` 個 OS 隨機 `u64` 種子並與倉庫內既有已知種子（含 `math_structure`、`convert_paired_eval`、`paired_eval`、`first_principles` 等）查重，完整登記於 `draw.json`。
- **失敗與保留分母**：無篩選、無停損，上限 `260` 顆；全部 128 種子 × 6 模式 = `768` 局全數保留於 CSV，獨立報告完賽率、頂出數（`top_out`）、平均顆數、SD、偏態 `skew`、P05、P10、`CVaR_5%`、`≤175 / ≤178 / ≤180` 命中數、以及 10,000 次配對 bootstrap 95% 信賴區間。
