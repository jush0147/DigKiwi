# 事前凍結計畫：四策略（Flux / Kite / Wide / Pivot）5,000 種子無條件配對評估

## 1. 研究目標與版本一致性確認
本計畫在正式抽取任何實驗種子之前凍結策略實作、模擬器環境、抽樣方法與統計指標，對 DigKiwi 四套純 CPU、嚴格 Next-5 策略進行大規模無條件配對評估：

- **共同模擬基礎**：Main v0.3.0 (`0bc5b2fd`) 之 `block-stacker`（Jstris 100L 官方規則：`jstris_first_bag = true` 首袋拒抽 `SZ/ZS`、`HoleKernel::JstrisRounded`、`CheeseRefillMode::JstrisOfficial` 9/3 補行、`Ruleset::jstris_180()`、`jstris_ceiling = true`）、修正後 `support/guideline.json` 與 `support/test/srs-shape-table.json`、以及修正後 `FinesseFinder`。
- **程式碼一致性確認**：經 `git diff 0bc5b2fd..b3418ba7` 與 `git diff b3418ba7..1c9393d2` 確認，`block-stacker/`、`support/` 與 `models/` 於 `0bc5b2fd`、`b3418ba7`（`research/kiwi-tail-value`）與 `1c9393d2`（`research/kiwi-pivotal-search`）間為 **0 差異**；且 `1c9393d2` 為 `b3418ba7` 與 `0bc5b2fd` 之直接線性後代，透過統一 `decision::Engine` 同時提供 `Strategy::{Flux, Kite, Wide, Pivot}`，僅接收公開 `Observation`（盤面、`current`、`next[0..5]`、`hold`、`garbage_rows`、`remaining`、`locked`）。
- **零改動承諾**：不修改任何策略邏輯、不調參、不修改權重檔、不修改 `main` 或任何既有研究分支。

## 2. 抽樣設計與嚴格執行規範
- **樣本規模**：`N = 5,000` 個全新隨機無號 64 位元整數 seed，對 `flux`、`kite`、`wide`、`pivot` 進行全配對完整測試，總計 **20,000 局完整完賽**。
- **抽樣與不重複性**：於本凍結提交推送至 GitHub 之後，由 `research/paired_eval/generate_seeds.py` 呼叫 Python `secrets.token_hex(32)` 產生 256 位元隨機金鑰並記錄於 `research/paired_eval/draw.json`，再以 `SHAKE256("digkiwi-paired-4p-v1/" + key)` 依小端 64 位元整數抽出 5,000 個互異種子，並檢查與既有研究種子（Flux 3,355 萬、Bounded 300 等）無重複。
- **無條件完整對局**：全程停用所有篩選（screen）與停損機制（`bound = None`、`limit = None`），每局均完整執行至清完 100 行垃圾（`finish`）或頂出／無合法動作（`topout` / `no_move`，安全上限 1,000 顆）。
- **平行執行與可重現性**：使用 GitHub Actions `ubuntu-latest`（4 vCPU）分 20 個獨立分片（每片 250 個種子 × 4 策略 = 1,000 局），統一使用標準 `--release --locked`（不啟用 `-C target-cpu=native`，確保跨機器可重現性）。每局記錄路徑雜湊 `paths_hash`，事後於本機以 `digkiwi-play` 抽樣交叉重播核對。

## 3. 事前凍結之統計分析指標
1. **平均表現與完整分布**：完賽率、平均顆數、中位數、標準差、IQR、最小／最大值及分位數（P01, P05, P10, P25, P50, P75, P90, P95, P99）。
2. **兩兩成對比較（全 6 組策略對）**：成對顆數差均值（Δpieces）、10,000 次 bootstrap 95% 信賴區間、成對勝／平／負局數、配對符號檢定（雙尾 exact / normal p-value）與 Wilcoxon 符號秩檢定。
3. **極端左尾命中率**：完賽顆數 `≤ 161`、`≤ 165`、`≤ 170`、`≤ 175`、`≤ 180` 之命中次數、比例與精確 Clopper-Pearson 95% 信賴區間（0 命中時附單側 95% 上界），以及成對 McNemar 檢定。
4. **策略互補性**：四策略跨種子之 Pearson 與 Spearman 相關係數矩陣、Oracle 最佳四選一（`min(flux, kite, wide, pivot)`）分布與相對於單一最佳策略的增益、以及極端門檻（`≤ 170`、`≤ 175`）之各策略獨有／重疊命中集合分析。
5. **決策延遲與運算成本**：單局平均／中位數 CPU 秒、總 CPU 時數、單手牆鐘延遲（mean, P50, P95, P99, max）、原始超時（`> 250 ms`）與計入 I/O 模型（`wall + 40 ms + 5 ms × keys > 250 ms`）之 4 PPS 超時率與超時毫秒數。
