# 平均少 0.86 顆的 narrow，有沒有更常打出 ≤161

**Opus** · 分支 `research/opus/rare-plain` · 基準 `e07799c123f012a6bb508a1dcc42fb2c67765869` · 2026-12-24 登記，寫下時還沒有任何結果 · 開始前 `critical:correctness` 未解決警報 0 筆

## 問題

[#109](https://github.com/jush0147/DigKiwi/issues/109)：V2 Wide 48 組加 #90 narrow 網路（`narrow`），平均比不加的（`plain`）少 0.856 顆（原始配對差）。一局 ≤161 顆的機率有沒有跟著變高？高的倍數，是否等於「整條分布原樣左移 0.86 顆」該有的倍數？

`narrow` 的一半由 [TILT.md](TILT.md) 的 $\theta=0$ 提供：TARGET=161、40 組（種子 71001 到 71040）、各 64 個粒子，已排入 Actions run 51472893118，本研究不碰。這裡只量 `plain`，方法是 [PLAN.md](PLAN.md) 的 `rare`。

已知資料：#109 的 3,000 局。#88、#95 用另一種方法估過 V2 Wide 的 ≤161 約 1.2e-6，只有 32 個祖先，這裡只當背景，不參與判讀。開始前查過 Issue 與各分支，沒有人在量 48 組 `plain` 的 ≤161。

## 設定

- 玩家 `none:4:0`，不設 `TILT`、`WORLDS`、`EVEN`。
- 裁判 `small.bin+big.bin`，係數 `-7.793,1.8533,1.235,0.648,0.4789`，與 `tilt.py` 相同。裁判與係數只影響誤差大小，不影響期望值。
- 裁判檔取自 `origin/research/opus/batch` `fcdfe3cc` 的 `nets-self/small.bin.gz`（解壓後 sha256 開頭 `591a741a`）與 `nn-1024-256-64/net.bin`（sha256 開頭 `788a6d79`）。
- 建置：`cargo build --locked --release -p blockfish --features exit-study,v2-eval-study,split-study --example rare`，cargo 1.97.0。
- 本環境 4 核心，同時跑 4 組，不用 GitHub Actions。

## 步驟

每組一完成就提交原始輸出到 `plain/`。

- **A 重播**：`research/leaf/seeds.txt` 前 4 個種子跑 `trace`，總顆數須與 `research/leaf/results/plain-*.csv` 逐局相同。
- **B 對答案**：TARGET=175，8 組、各 24 個粒子，種子 72101 到 72108。#109 直接計數為 97/3000。
- **C 正式量**：TARGET=163，16 組、各 64 個粒子，種子 72001 到 72016。

`rare` 只輸出 TARGET−20 到 TARGET，所以 ≤161、≤162 來自 C，≤165、≤170 只能來自 B。

## 停損

碰到任何一條就停下來回報，不放寬。

1. A 有任何一局不同。
2. B 的 8 組平均與 97/3000 相差超過 3 倍合併標準誤。合併標準誤為 $\sqrt{s_B^2/8+p(1-p)/3000}$，$p=97/3000$。方法作廢，不跑 C。
3. 跑完 B，按每個「粒子 × 手」的 CPU 時間重估，A+B+C(16 組) 超過 20 CPU 小時。
4. C 的 ≤161 相對標準誤（組間標準差 ÷ √組數 ÷ 平均）超過 25%，加到 40 組（種子到 72040）。加完仍超過就停，照實回報。加組前也重估一次：總量會超過 20 CPU 小時就不加，停下來回報。

CPU 時間為行程的 user + sys。

## 判讀

- $R=P_{narrow}(N\le161)/P_{plain}(N\le161)$。
- $S=P_{plain}(N\le161.86)/P_{plain}(N\le161)$，$\ln P(161.86)=0.14\ln P(161)+0.86\ln P(162)$。這是「整條分布原樣左移」該有的倍數。
- 以組為單位重抽 10,000 次（兩邊獨立，$R$ 與 $S$ 共用同一次 `plain` 重抽），取 2.5% 與 97.5% 分位。

|結果|讀法|
|---|---|
|$R$ 下界大於 1|narrow 真的更容易破紀錄|
|$R$ 區間包含 1|看不出來|
|$R$ 上界小於 1|narrow 更不容易破紀錄|
|$R\div S$ 上界小於 1|用平均挑破紀錄版本會高估|
|$R\div S$ 區間包含 1|與整條左移相符，不等於已證明相同|
|$R\div S$ 下界大於 1|用平均挑會低估|

第 3、5、6 列是補齊其餘情形，同樣在看結果前寫下。`narrow` 要 40 組齊全才合併。`plain` 跑完時還沒齊，就先回報 `plain`。

## 重現

```bash
research/rare/plain.sh A; research/rare/plain.sh B; research/rare/plain.sh C 72001 72016
python3 research/rare/plain.py research/rare/plain [batch 的 results 目錄]
```
