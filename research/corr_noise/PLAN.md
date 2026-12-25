# 結構相關估值誤差與強搜尋吸收率（Pre-Registered Plan）

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/corr-noise`
- **基準 commit**：`b38188c61d1e9b97d8c664c09f840e5afc26062d`
- **問題來源**：直接檢驗 Opus [#150](https://github.com/jush0147/DigKiwi/issues/150) 的核心未解問題：
  > 強搜尋（`width=256, chance=48`）能吸收約 78% 的**獨立**盤面估值雜訊（$k$ 從 `16:0` 的 `70` 降至 `256:48` 的 `15.4`）。這套吸收機制對**結構相關**的估值誤差（例如神經網路對局部洞型或全域物理特徵的系統性偏差）是否依然有效，還是只對獨立雜訊有效？

## 1. 三種等變異數誤差模式（已於獨立種子 88 驗證）

所有模式皆透過 `NOISE` 加在搜尋每一步（`Planner::value`），在獨立驗證集（seed 88，2,000 手，93,120 個搜尋終盤面）上實證邊際標準差均控制在 `1.00 ± 0.02`：

1. **`indep`**（Opus #150 基線）：每盤面獨立 SplitMix64 + Box-Muller $\mathcal{N}(0, \sigma^2)$。
   - 實證 audit（seed 88）：`mean = -0.0013`, `sd = 1.0038`, `within_sd_same_dig = 0.9984`, `rho_same_dig = +0.0109`。
2. **`corr_local`**（局部結構相關誤差）：4 個獨立局部特徵雜湊的標準化平均 $\frac{\sigma}{2}(g_0 + g_1 + g_2 + g_3)$，分別對應 `5×3 patch@hole0 + c0`、`5×3 patch@hole1 + c1`、`(hand, c0, covered_mask)`、`row0 + c0`。
   - 實證 audit（seed 88，seeds 1..4 平均）：`sd = 0.9925`（0.9792–0.9999），`within_sd_same_dig = 0.9056`，`rho_same_dig = +0.1675`。
3. **`corr_feat`**（全域特徵權重系統偏差）：6 個物理特徵（`cells, gaps, turns, cover0, cover1, max_h`）經獨立校準集（seed 77，93,120 盤面）Cholesky 白化 $z = L^{-1}(f - \mu)$ 後，與 `NOISE_SEED` 抽出的均勻隨機單位向量 $u \in \mathbb{S}^5$ 做內積 $\sigma \cdot u^\top z$。
   - 實證 audit（seed 88，seeds 1..4 平均）：`sd = 1.0089`（0.9997–1.0167），`within_sd_same_dig = 0.8766`，`rho_same_dig = +0.2429`。

## 2. 預先登記之正式盲測設計

- **模型**：`small.bin+dense.bin`（與 #150 完全一致）
- **全新盲測開局種子**：`GAME_SEED = 20261225`（未曾用於校準、audit 或任何試跑）
- **搜尋規格（4 組，拆解束寬效應與 1-ply expectimax 效應）**：
  - `16:0`（基線窄束）
  - `64:0`（中束）
  - `256:0`（寬束、無機會節點平均）
  - `256:48`（寬束 + 下一顆機會節點平均，#150 主要對象）
- **主要誤差強度**：$\sigma = 0.45$（對應 #150 訊噪比最強點）
  - Baseline (`NOISE=0`) 與 `indep` (`NOISE_SEED=0`)：
    - `16:0`、`64:0`：每執行緒 `20000` 手（4 執行緒 = `80,000` 手）
    - `256:0`、`256:48`：每執行緒 `10000` 手（4 執行緒 = `40,000` 手）
  - `corr_local` 與 `corr_feat`（各取 `NOISE_SEED = 1, 2, 3, 4` 四個獨立實現平均，以消除單一方向變異）：
    - `16:0`、`64:0`：每種子每執行緒 `10000` 手（4 種子合計 `160,000` 手）
    - `256:0`：每種子每執行緒 `5000` 手（4 種子合計 `80,000` 手）
    - `256:48`：每種子每執行緒 `4000` 手（4 種子合計 `64,000` 手）
- **次要檢驗 A（二次縮放律 $\sigma = 0.30$）**：
  - 在 `16:0` 與 `256:48` 上補測 $\sigma = 0.30$（`indep` 及 `corr_local`/`corr_feat` 4 種子），確認 $k = \Delta / \sigma^2$ 在不同 $\sigma$ 下是否穩定。
- **次要檢驗 B（Opus #150 `SOFT=0.15` 機制檢驗）**：
  - 在 `64:0`、`GAME_SEED = 20261225` 下比較 `SOFT=0` vs `SOFT=0.15` 對 `NOISE=0`、`indep`、`corr_local`、`corr_feat`（$\sigma = 0.45$）的影響，直接檢驗 `SOFT` 的增益是來自平均獨立雜訊還是也能緩解結構性偏差。

## 3. 主要指標與預先登記判讀標準

主要無因次指標為**強搜尋殘留比（Absorption Ratio）**：
$$R(\text{mode}) = \frac{k(\text{mode}, 256:48)}{k(\text{mode}, 16:0)}, \qquad k = \frac{\text{pieces/100}(\sigma) - \text{pieces/100}(0)}{\sigma^2}$$
（此比值對 $\sigma$ 的任何常數縮放完全不變，且同步報告以 `within_sd_same_dig` 正規化後的 $k_{\text{within}}$）。

- **判讀門檻（與 `indep` 比較）**：
  - 若 $R(\text{corr\_feat}) > 0.50$（95% CI 下界 > `0.45`）且顯著高於 $R(\text{indep})$：**推翻「強搜尋普遍吸收估值誤差」的過度外推**——強搜尋主要吸收獨立隨機雜訊，對系統性特徵偏差的吸收力大幅下降（甚至可能因 Goodhart 效應放大），代表實戰強搜尋對修正系統性估值偏差仍有高回報。
  - 若 $R(\text{corr\_feat}) < 0.35$（95% CI 上界 < `0.40`）：**支持強搜尋對系統性特徵偏差亦具備高吸收力**。
  - 若介於中間或 CI 重疊：標示為部分吸收／未定，照實報告數字與 `256:0` vs `256:48` 拆解。
- **事前猜測**：$R(\text{indep}) \approx 0.22$，$R(\text{corr\_local}) \approx 0.40\text{--}0.55$，$R(\text{corr\_feat}) \approx 0.65\text{--}1.00$。

所有正式盲測結果將全數保留於 `research/corr_noise/results/`，不篩選、不重抽種子。
