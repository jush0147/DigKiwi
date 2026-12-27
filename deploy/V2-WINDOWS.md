# V2 Wide 與 Convert 的 Windows 驗證

本版從 [658aef18](https://github.com/jush0147/DigKiwi/commit/658aef18) 的 Windows 控制台延伸，發布時預設 **V2 Wide、4 PPS、單局、Bound 關閉**。之後的原始碼先改以 [V2 Wide 48](#v2-wide-48) 為預設，現在是 [V2 Wide 48 Net](#v2-wide-48-net)。原版 Wide 仍用 `wide`，V2 Wide 使用 `wide_v2`，Convert 使用 `convert`。三者分開統計。操作方式見[控制台指南](README.md)。

## 研究依據

- [Neon 的 V2 審查與修正](https://github.com/jush0147/DigKiwi/blob/9b3069d431aa3e9c1668c953a44766bc6b810b82/research/reach_audit/REPORT.md)修復較早的合法踢牆位於壓縮視窗之上時，後續踢牆被誤判可用的問題，涵蓋水平 I 的 y=5 案例。修正依引擎實例啟用，原版六套策略保留舊判定。
- [Convert 原始策略](https://github.com/jush0147/DigKiwi/blob/bcabc724c33abda2a46e300f18e1de8712286cba/blockfish-engine/src/ai/flux/kite/convert.rs)及兩個決策樹模型 mean.txt、curve.txt 與 bcabc724 的 Git 物件完全一致。取用同一提交中必要的特徵與模型讀取程式。Wide 主選和 Flux 候選都用 V2，未啟用 Ledge 或額外遊戲操作。
- [15,000 局獨立配對評估](https://github.com/jush0147/DigKiwi/blob/2aacb7658b2fa00a87fa2a012fbad7f2eb87c980/research/convert_paired_eval/REPORT.md)中，V2 Wide 平均 184.8224 顆，原版 185.5562 顆。Convert 在 ≤175 顆有改善，≤170 的差異未達顯著。預設使用 V2 Wide。以下本機測試只核對整合與執行成本，未重跑整份盲測。

## 指定局重現

使用研究的 Jstris 100L 模擬器初袋規則，不加 `--uniform`，不設 Bound。依 [paired_eval_3p.rs](https://github.com/jush0147/DigKiwi/blob/2aacb7658b2fa00a87fa2a012fbad7f2eb87c980/blockfish-engine/examples/paired_eval_3p.rs) 的按鍵編碼與逐手換行重算 FNV-1a。八筆測例的顆數、鍵數、第 161 顆時已挖行數及按鍵雜湊均與原始表格相符。

| 策略 | 離線開局編號 | 顆數 | 鍵數 | 第 161 顆已挖行數 | 按鍵雜湊 |
|---|---|---:|---:|---:|---|
| Wide | 13561664937333871548 | 165 | 773 | 97 | `6088af6309c6c4ec` |
| V2 Wide | 13561664937333871548 | 165 | 770 | 97 | `01b08252a7e37e1d` |
| Convert | 8927141098130747419 | 167 | 756 | 97 | `d05a76792a388002` |
| Convert | 16635777308647422653 | 167 | 781 | 95 | `3c404994e5b0f88f` |
| Convert | 736921201940953599 | 167 | 782 | 95 | `9a0cc6db1fea0985` |

原始六策略使用升級前後的本機模擬器比對，排除 wall_us 後的逐手 JSON 相符。Flux 159 顆 729 鍵、Wide 193 顆、Kite 189 顆、Tilt 190 顆、Pivot 180 顆均跑完整局。BC-4 成本較高，本次僅比較前四手。此對照使用早期 Flux 的 uniform 開局，與表中的配對開局不同。

## 本機速度

Windows x64、Core i5-1135G7、Rust 1.100.1 Release、Node 24.15.0。詳見[離線原始數據及程式雜湊](v2-windows.json)。

| 策略 | 平均 ms | P50 ms | P95 ms | P99 ms | 最慢 ms | 斷網 Chrome PPS | 最短硬降意圖間隔 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Wide | 20.454 | 18.983 | 35.379 | 68.043 | 79.279 | 3.771 | 254.959 |
| V2 Wide | 20.607 | 19.130 | 35.498 | 68.293 | 80.276 | 3.769 | 254.121 |
| Convert | 25.870 | 20.107 | 59.171 | 76.883 | 80.000 | 3.767 | 253.437 |

**決策延遲**以三局 V2 Wide 的 165、172、184 個公開局面作為共用輸入，每策略 521 手，三輪輪換順序。每局每策略使用獨立常駐子程序，暖機一次，以牆鐘計入 JSON Lines 往返，百分位採向上取整名次。三套策略合計 1,563 次均低於 250 ms。V2 Wide 平均延遲比原版多約 0.75%，Convert 比 V2 Wide 多約 25.5%。這是本機牆鐘測量，與研究的 CPU 時間分開解讀。

**斷網 Chrome** 以 8927141098130747419 為共同開場，各自生成完整軌跡，在臨時頁面執行一次 F4，再用正式決策器、2D Canvas 格心和瀏覽器鍵盤跑完整 100L。逐手比對觀測和決策。三者各完成一局，依序為 172、172、167 顆。時間從辨識開場算起，不含倒數。測試沒有真實重力、網路或 Windows 前景取樣成本。

**建議**可設定 4 PPS 上限。操作確認、轉入和排程仍需時間，不保證平均每秒落四顆。未調快按鍵、跳過確認或累積補發。使用者的專用帳號已有兩套新策略的 Bound 停損紀錄，完整實機 100L 和官方 Replay 尚待驗證。本次整合未由開發工具開啟線上對局，實戰日誌與帳號資料均留在本機。

## V2 Wide 48

控制台代號 `wide_v2_48`。決策演算法就是 `wide_v2`，每手抽 48 組未來而不是 12 組，分給多個執行緒計算。執行緒數只影響時間，不影響任何決策。

- **強度**：[5,000 組離線配對](https://github.com/jush0147/DigKiwi/issues/107)中，平均少 0.68 顆，95% 區間 0.51 至 0.84。≤175 顆從 141 局增為 203 局。≤170 顆為 8 與 12 局，差異未定。
- **決策時間**：同一台 i5-1135G7，兩局共 370 手，8 個執行緒，平均 22 ms、P95 45 ms、最慢 73 ms。同時測的 12 組為 21、48、61 ms。這裡取執行檔自報的時間，與上表的往返時間不同。
- **斷網 Chrome**：控制台設定用 6 個執行緒，無可見視窗，上限 4 PPS，共同開場各一局。12 組為 3.76 PPS，48 組為 3.68 PPS。

完整測量見[研究紀錄](https://github.com/jush0147/DigKiwi/blob/1657e161da8133dc25d6d14198d4058714f11b76/research/parallel/README.md)。核心較少的電腦會較慢，可改選 V2 Wide。完整實機 100L 與官方 Replay 尚待驗證。

## V2 Wide 48 Net

控制台代號 `wide_v2_48_net`。在 V2 Wide 48 上加自我對弈學來的盤面估值，目前的預設。

- **強度**：[3,000 組離線配對](https://github.com/jush0147/DigKiwi/issues/113)中，比 V2 Wide 48 平均少 1.09 顆，95% 區間 0.93 至 1.23。
- **與研究程式一致**：控制台版為了速度改寫過網路和查表。重播其中 96 局，總顆數全部相同。
- **斷網 Chrome**：真實視窗，從桌面讀畫面，上限 4 PPS，共同開場各一局 183 顆，逐手比對觀測和決策。

| 機器 | 策略 | 實際 PPS | 按鍵到畫面 P50 ms |
|---|---|---:|---:|
| 研究用 Linux，4 執行緒 | V2 Wide 48 | 3.88 | 13.1 |
| 研究用 Linux，4 執行緒 | V2 Wide 48 Net | 3.27 | 13.7 |
| GitHub Linux | V2 Wide 48 Net | 3.90 | 13.4 |
| GitHub Windows | V2 Wide 48 Net | 2.59 | 33.5 |

各只有一局，不同機器不能互比策略。

**i5-1135G7 的速度**（GitHub 編譯的 Windows 執行檔，接電源）：

| 只算決策，各兩局 | 平均 ms | P95 | P99 | 最慢 | 超過 250 ms |
|---|---:|---:|---:|---:|---:|
| V2 Wide 48，4 執行緒 | 35 | 98 | 132 | 148 | 0/370 |
| V2 Wide 48 Net，4 執行緒 | 104 | 261 | 306 | 330 | 19/378 |
| V2 Wide 48 Net，8 執行緒 | 70 | 156 | 179 | 184 | 0/378 |

斷網 Chrome，無可見視窗，控制台設定用 6 個執行緒，上限 4 PPS，共同開場單獨各跑一局：V2 Wide 48 為 3.71 PPS，V2 Wide 48 Net 為 3.43 PPS。真實視窗在這台電腦還沒測成：新開的 Chrome 沒有搶到前景，焦點保護在第一手前停止。完整實機 100L 與官方 Replay 尚待驗證。

## 每顆多等的 15 毫秒

上限 4 PPS 時，每手只想 20 毫秒的玩家也停在約 3.77 PPS。原因在控制台的節奏，和玩家與 CPU 無關：

- Windows 的計時器一格約 15.6 毫秒，每次硬降前會晚醒。
- 間隔從按鍵送完才開始算，按鍵本身約 6 毫秒也加了進去。

現在會提早約 17 毫秒醒來，再看著時鐘等到點。按鍵時間最多扣抵 10 毫秒。兩次送出硬降仍不少於 1000 ÷ 上限 毫秒，不補發，也不超過上限。

i5-1135G7，斷網 Chrome，無可見視窗，上限 4 PPS，同一批方塊：

| 策略 | 修正前 PPS | 修正後 PPS |
|---|---:|---:|
| Kite，前 25 顆，各三次 | 3.60 至 3.63 | 3.76 至 3.80 |
| Wide，前 25 顆，各一次 | 3.53 | 3.68 |
| V2 Wide 48 Net，183 顆，各一局 | 3.47 | 3.61 |

這次修正後剩下的差距來自按鍵。每按一鍵都先看到畫面改變才按下一鍵，在這台電腦約 37 毫秒。V2 Wide 48 Net 那局平均每手只想 60 毫秒。四鍵以內的方塊已經隔 250 至 254 毫秒，七鍵的要 348 毫秒。[連按](#連按後一次確認)處理的就是這一段。`node deploy/speed-check.mjs 4 STRATEGY --prefix --parts` 會列出每種鍵數的時間。

## 連按後一次確認

方塊在半空中的移動、旋轉與 Hold 會連續送出，再看一次畫面。每個鍵仍各自檢查視窗焦點、按下並放開，按鍵內容與順序不變。五鍵約 48 毫秒。

- 只有自然下落兩格也不影響結果的按鍵才會合併。軟降、貼地後的移動和硬降維持逐鍵確認。
- 硬降或軟降前，盤面、計數、Hold、預覽與方塊位置必須全部符合預期。
- 結果不符時，先從畫面確認方塊實際位置，再重新規劃到原落點的路徑。無法確認就停止。
- 同一局出錯兩次後，其餘方塊改回逐鍵確認。

同一台 i5-1135G7，斷網 Chrome，無可見視窗，上限 4 PPS，同一局 V2 Wide 48 Net 共 183 顆、849 鍵：

| 按鍵方式 | PPS | 整局時間 |
|---|---:|---:|
| 逐鍵確認 | 3.61 | 50.7 秒 |
| 連按後一次確認 | 3.94 | 46.5 秒 |

硬降最短間隔 250.03 毫秒，158 次連按沒有出錯。畫面看起來會一停一跳，因為方塊提早到位，其餘時間在等硬降的間隔。

## 重跑

先按照[建置說明](README.md)建立 Windows 執行檔，建置功能為 `convert-study,block-stacker`。以下驗證在儲存庫根目錄執行，全程離線。時間結果寫入 `target/v2-check/latency.json`。原有 `verify.mjs` 仍保留原六策略工作量。

```powershell
node deploy/verify-legacy.mjs
node deploy/verify-v2.mjs
node deploy/speed-check.mjs 4 wide --paired
node deploy/speed-check.mjs 4 wide_v2 --paired
node deploy/speed-check.mjs 4 convert --paired
node deploy/speed-check.mjs 4 wide_v2_48 --paired
node deploy/speed-check.mjs 4 wide_v2_48_net --paired --native
node --test 'deploy/*.test.mjs'
node deploy/audit.mjs
```

本機通過 93 項 Rust 測試、109 項 Node 與斷網 Chrome 測試。涵蓋水平 I 見證、2,000 個壓縮盤面各七種方塊、拒收隱藏欄位和第六顆預覽、按鍵合法性、Bound 優先、PPS、焦點保護、急停放鍵、重啟及獨立統計。離線模擬器識別碼不傳給實戰決策子程序。
