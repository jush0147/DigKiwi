# DigKiwi 數學結構與演算法本質研究（第一階段）

本目錄存放 `research/math-structure` 分支（基於 `main` @ `0bc5b2f`）之獨立理論研究與計算驗證結果，**未修改既有 `src/`、`Cargo.toml` 或其他 `research/` 目錄**。

- 主要理論文件：[THEORY_zh_TW.md](THEORY_zh_TW.md)（引理 1–6 證明、W1 放寬有效性證明、Pool 漏洞命題、模 10 同餘式與全空更新時刻）
- 獨立 Rust 實驗 crate：[lab/](lab/)（含空 `[workspace]` 表，與根 workspace 隔離，零外部相依）
- 預先登記種子：[data/seeds.txt](data/seeds.txt)（64 組，`SHA-256("DigKiwi/math-structure/20261220/{i}")` 前 8 bytes 大端序轉十進位 `u64`）

## 研究問題

1. Jstris 100L Cheese Race（Neon 審計版規則）有哪些可形式化證明且在實戰中嚴格成立的結構不變量與守恆定律？
2. 既有實戰策略（`flux`、`kite`、`bc4`、Neon 159 顆）的非 O 準備手究竟花在哪些成因上？
3. 僅保留單層窗口 $L_1$ 與上層格數池 $Z$ 的 W1 放寬 DP，能否給出顯著強於 `LB0`（$100 + \text{被迫 } O$）的可證明逐 seed 下界？

## 主要發現表

| 編號 | 發現摘要 | 適用範圍標籤 | 主要數據 / 檔案 |
|---|---|---|---|
| F1 | 封閉洞引理、懸垂格殘留目錄、相對層不變性、逐欄守恆與欄奇偶不變量成立；在 133 局、24,909 落鎖上 **0 違例、0 丟格**（64/64 seed 跨政策串流一致） | 〔證明〕〔計算驗證〕 | [data/lemma_checks.json](data/lemma_checks.json), [data/shapes.json](data/shapes.json) |
| F2 | 新不變量 $J(t) \equiv 4N(t)-D(t)-\text{lost}(t) \pmod{10}$ 成立（0 違例）；無丟格全空更新區段 $(n,d,C)$ 必滿足 $4n-d=10C$，故 $n \in \{1,2,4,7\}$ 不可能，最短零準備手全空區段為 $(10,10,3)$ | 〔證明〕〔計算驗證〕 | [data/renewal.json](data/renewal.json) |
| F3 | `JstrisRounded` 核精確統計：$\pi(0)=\pi(9)=17/290$、邊緣率 $17/145$、$P(\lvert\Delta\rvert=1)=32/145$、奇偶翻轉率 $81/145$、$E[\lvert\Delta\rvert]=3.3724$、熵率 $3.1275$ bits、首次重複欄位索引 $E[T]=4.3798$ | 〔證明〕〔計算驗證〕 | [data/kernel_stats.json](data/kernel_stats.json) |
| F4 | **W1 負結果與 Pool 漏洞命題**：64 seed 上 `LB0` 均值 `115.625`，`LB1` 均值 `116.703`，`LB1 - LB0` 均值僅 **`1.078`**（直方圖 `{0:14, 1:35, 2:11, 3:4}`）；Neon 159 為 `116 -> 117`。證明只要 $Z \ge 9$（非牆界例外），任意清除重置皆可合成 $R = \bar{F}$ 讓下一次挖掘同時清滿 $L_1$ | 〔證明〕〔放寬模型〕〔計算驗證〕 | [data/w1_bounds.csv](data/w1_bounds.csv), [data/w1_summary.json](data/w1_summary.json), [data/w1_witness_example.txt](data/w1_witness_example.txt) |
| F5 | `LB0` / `--maxdigs 161` 與引擎 `Bound::upper` 嚴格相容：`upper_161 - maxdigs(161)` 在 57/64 seed 為 `0`、7/64 seed 為 `1`（0 違例），`LB1 <= N_actual` 亦 0 違例 | 〔證明〕〔計算驗證〕 | [data/w1_bounds.csv](data/w1_bounds.csv) |
| F6 | 非 O 準備手分類：`flux` (64, 均 `190.06`) 非 O 準備手 `63.22`（`S` 39.5%、`T` 4.0%、`V_fit` 48.1%、`V_nofit` 8.4%）；`kite` (64, 均 `185.14`) 為 `58.97`（`S` 41.3%、`T` 3.3%、`V_fit` 47.1%、`V_nofit` 8.4%）；`bc4` (4, 均 `184.25`) 為 `58.00`（`S` 36.6%、`T` 5.2%、`V_fit` 52.2%、`V_nofit` 6.0%）；`neon159` 為 `37`（`S` 43.2%、`T` 0.0%、`V_fit` 40.5%、`V_nofit` 16.2%） | 〔實戰 Next-5〕〔計算驗證〕 | [data/taxonomy.csv](data/taxonomy.csv), [data/taxonomy_summary.json](data/taxonomy_summary.json) |
| F7 | **強前瞻證據（封洞模型）**：非最終挖掘 100% 滿足 $g \ge 2$；相較盲核預測封洞率 `59.6%`（`flux`）/ `59.2%`（`kite`）/ `59.6%`（`bc4`）/ `54.6%`（`neon159`），實際即時封洞僅 `17.5%` / `18.1%` / `17.2%` / `14.1%`（比值 `0.26–0.31`，`flux` $z = -76.92$、`kite` $z = -75.11$、`bc4` $z = -19.33$）；即使 $|S'|=9$ 仍有 51.6% 留空於 $h_{\text{next}}$（盲核 10.8%） | 〔實戰 Next-5〕〔計算驗證〕 | [data/seal_model.json](data/seal_model.json) |
| F8 | 全空更新時刻稀有：`flux`/`kite`/`bc4` 平均每局僅 `0.70` / `0.78` / `0.50` 次（`36/64`、`36/64`、`2/4` 局曾出現、`0` 局終局 `J=0`），平均最長無更新間距 `165.6` / `150.0` / `159.0` 顆；`neon159` 有 2 次更新（區段 56、71） | 〔實戰 Next-5〕〔計算驗證〕 | [data/renewal.json](data/renewal.json) |

## 實測執行時間與樣本數限制

- `digkiwi-play --strategy flux --trace`：seed 0 實測 **2.97s/局**（完成 64/64）。
- `digkiwi-play --strategy kite --trace`：seed 0 實測 **3.63s/局**（低於 15s 門檻，完成 64/64）。
- `digkiwi-play --strategy bc4 --trace`：因使用 H8/B28 + `root_pimc_roots=32, worlds=16`，單局實測 **~8–10+ 分鐘**；索引 0–3 共 4 局完成（`178, 187, 190, 182` 顆），索引 4–7 達遠端環境單指令 10 分鐘逾時上限，已刪除空檔，僅保留驗證通過的 4 局樣本（解讀 `bc4` 比例時請留意 $n=4$ 之樣本數限制）。
- `w1` 單層 DP 求解器（Rust release）：64 個 seed 總計 **5.19s**（平均 `81.03 ms/seed`），Neon 159 單局 **48.14 ms**。
- 所有 `data/traces/` 均採 `gzip -9` 壓縮保存。

## 完整重現指令

從 repository 根目錄執行：

```sh
# 1. 建置官方規則離線模擬器 digkiwi-play
cargo build --release --locked -p blockfish --features decision,block-stacker --bin digkiwi-play

# 2. 產生 64 組預先登記種子（已存於 data/seeds.txt）
python3 -c '
import hashlib
seeds = [str(int.from_bytes(hashlib.sha256(f"DigKiwi/math-structure/20261220/{i}".encode("ascii")).digest()[:8], "big")) for i in range(64)]
open("research/math_structure/data/seeds.txt", "w").write("\n".join(seeds) + "\n")
'

# 3. 跑 trace（flux 64 局、kite 64 局、bc4 前 8 局）
mkdir -p research/math_structure/data/traces/{flux,kite,bc4}
xargs -P 4 -I{} bash -c './target/release/digkiwi-play --seed "{}" --strategy flux --trace | gzip -9 > "research/math_structure/data/traces/flux/{}.jsonl.gz"' < research/math_structure/data/seeds.txt
xargs -P 4 -I{} bash -c './target/release/digkiwi-play --seed "{}" --strategy kite --trace | gzip -9 > "research/math_structure/data/traces/kite/{}.jsonl.gz"' < research/math_structure/data/seeds.txt
head -8 research/math_structure/data/seeds.txt | xargs -P 4 -I{} bash -c 'timeout 3000 ./target/release/digkiwi-play --seed "{}" --strategy bc4 --trace | gzip -9 > "research/math_structure/data/traces/bc4/{}.jsonl.gz"'

# 4. 建置與測試獨立 W1 DP 實驗 crate
cargo test --release --manifest-path research/math_structure/lab/Cargo.toml
cargo build --release --manifest-path research/math_structure/lab/Cargo.toml

# 5. 執行全部理論統計與驗證腳本
python3 research/math_structure/shapes.py
python3 research/math_structure/kernel.py
python3 research/math_structure/extract.py
python3 research/math_structure/lemma_check.py
python3 research/math_structure/taxonomy.py
python3 research/math_structure/renewal.py
python3 research/math_structure/seal_model.py
python3 research/math_structure/run_w1.py
```

## 第二階段建議方向（未啟動）

1. **保留重力與排列歷史的精確幾何下界**：W1 實驗已證實「無位置資訊格數池」在可任意重置下必然退化至 `LB0`。下一步應在短視窗內保留真實多層重力支撐與剛體位移，搭配分支定界或精確 SAT/IDA*，檢驗在真實 100L 區段上能將下界推進多少。
2. **以全空更新區段 $(n,d,C)$ 串接之構造性上界 / 區段 DP**：雖然實戰長對局中 `J=0` 很稀有（最長間距 150–166），但窮舉可行短區段（如 $n \in \{3,6,9,10,12,13\}$）的可達 `(片種需求, 洞距模式)` 仍可作為全資訊構造性上界與 `~168` Oracle 之比較基準。
3. **封洞與 $L_1$ 密度權衡之可解析模型**：實測顯示 `V_fit` 佔非 O 準備手 **47–48%**，而政策將即時封洞率壓低至盲核的 **29–31%**。可建立考慮可見洞前瞻長度 $G \in [3,9]$ 與 $|S'|$ 分層密度之簡化 MDP/動態權衡模型，量化「提早避洞」與「被迫清層 $S$（平均 $|L_1|=8.29$）」的理論最優邊界。
