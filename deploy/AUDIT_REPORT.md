> **v0.3.0 編者註**　以下為 Neon 對 07085df0 的歷史審查，來源提交 54dc954cea8677c5a167d401cea5d9c4bb1b4452。本版移除帳號、回放連結和編號、對局識別值與絕對時間。文中的檔案行號、測試結果及政策指受審版本。後續改動與重驗請見 [v0.3.0 驗證紀錄](VERIFICATION.md)。

# DigKiwi Windows / Jstris 實戰部署 — 獨立對抗性審查報告

- **審查對象**：`jush0147/DigKiwi` 部署分支 `codex/windows-jstris-deploy`（`07085df04625c9586c8ddafdcff37376a7e1f052`）
- **基準版本**：`v0.2.0`（`840ae2dde21363cc6f8b27b1a434ef9723385c58`）
- **官方 Replay**：〔私人連結省略〕
- **審查原則**：全程唯讀檢視與離線對抗驗證，未登入測試帳號、未啟動在線對局、未覆寫原始部署分支或實驗證據。

---

## 一、明確判定總覽

| 審查項目 | 判定 | 核心依據 |
|---|---|---|
| **1. 實戰成果是否成立** | **成立** | 官方 Replay `[private]`（帳號 `[hidden]`、Cheese Race 100L、195 顆、2:43.872、1.19 PPS、4.48 KPP）經獨立二進位解碼與物理重構後，與 [evidence/field-100l.jsonl](evidence/field-100l.jsonl) 在全 195 手盤面、Hold、Next-5、917 筆操作、4 格落點及終局盤面 **100% 逐手吻合**，且全 195 手均可由冷凍 `v0.2.0` Flux 決策程序重現。 |
| **2. 嚴格 Next-5 是否成立** | **成立** | 完整資料流（Canvas 格心 → `vision.mjs` → `protocol.mjs` → `engine.mjs` → `digkiwi-decide`）均採白名單重建，Rust 端以 `#[serde(deny_unknown_fields)]` 與僅用 6 顆可見序列推算部分 7-bag 的 [`Observation::bag_mask`](../blockfish-engine/src/decision.rs#L67-L87) 把關；對抗性注入測試全數攔截，無任何 seed / PRNG / 隱藏列 / 第六預覽通道。 |
| **3. 操作方式是否符合已知授權範圍** | **符合（附 1 項環境限制）** | 僅取樣可見 Canvas 像素並透過 Playwright 派發常規信任鍵盤事件；官方 Replay 全 1,141 筆事件不含任何 `ARR_MOVE`、`AUX`、`MOVE_TO`、`MATRIX_MOD` 等異常碼；平均 1.19 PPS、最短 HD 間隔 611 ms（遠低於 2 PPS 上限）；單程序單局、無自動重開、完賽後鎖定工程模式。**限制**：`/u/[hidden]` 帳號頁觸發 Cloudflare 驗證（HTTP 403），審查沙盒無法目視確認頁面上「Hidden account」字樣（但 [browser.mjs](browser.mjs#L31) 執行期強制驗證）。 |
| **4. 是否存在阻礙正式部署的問題** | **無阻礙性（Blocker）缺陷** | 未發現資訊洩漏、非法操作或會導致失控送鍵的安全漏洞；僅識別出 4 項非阻塞性邊界/工程改善點，且 `07085df0` 新增的終局灰色畫面處理僅經離線回歸，尚未經實機驗證。 |
| **5. 是否建議合併至 `main`** | **建議合併** | 所有變更嚴格隔離於 `deploy/`（`git diff --name-status 840ae2dd..07085df0` 確認 0 筆外部修改），完全保留 `v0.2.0` 四套策略、權重與研究證據。可直接合併至 `main`，並將非阻塞改善項列為後續修補。 |

---

## 二、逐項審查結果

### 1. 資訊合法性與完整資料流

- **變更範圍與靜態安全掃描**：
  - 核對 `840ae2dd..07085df0` 僅新增 39 個位於 `deploy/` 的檔案，未觸及任何 Rust 搜尋、權重或歷史研究檔案。
  - 對所有 `deploy/*.mjs` 進行靜態關鍵字掃描，確認實機路徑（[live.mjs](live.mjs)、[browser.mjs](browser.mjs)、[guard.mjs](guard.mjs)、[pixels.mjs](pixels.mjs)、[composite.mjs](composite.mjs)、[vision.mjs](vision.mjs)、[controller.mjs](controller.mjs)、[session.mjs](session.mjs)、[protocol.mjs](protocol.mjs)、[engine.mjs](engine.mjs)、[keyboard.mjs](keyboard.mjs)、[physics.mjs](physics.mjs)、[safety.mjs](safety.mjs)）**零出現** `localStorage`、`sessionStorage`、`indexedDB`、`cookie`、`WebSocket`、`fetch(`、`route(`、`addInitScript`、`prototype`、`eval(`、`Game`、`Replayer`、`seed`、`fixture` 或 `digkiwi-play`。
- **資料流邊界檢查**：
  1. **Canvas 取樣**：[`pixels`](pixels.mjs#L3-L47) 僅讀取可見的 `myCanvas`（10×20）、`queueCanvas`（4×15，嚴格限 5 顆預覽，高度變動即拒收）、`holdCanvas`（4×4）與 `#lrem` / `#stage .gCapt`。WebGL 緩衝清空時改走 [`compositor`](composite.mjs#L95-L129) 的 `Page.captureScreenshot`（`captureBeyondViewport: false`、嚴格裁切至三個畫布可見區、前後二次檢查幾何版面與 `#lrem`）。
  2. **視覺辨識**：[`decode`](vision.mjs#L58-L84) 與 [`track`](vision.mjs#L88-L120) 採精確標準調色盤與重力投影驗證；不透明半亮鬼影僅限於棋盤 7 色 `Math.abs(2 * rgb[i] - n) <= 1`（數學上與 7 色本體、`G` `153,153,153` 及終局灰 `106,106,106` 均無重疊），且禁用於 Hold/Next 區。
  3. **BagTracker 與 JSON Lines**：[`History`](protocol.mjs#L76-L113) 僅記錄已揭示的出塊歷史；[`observation`](engine.mjs#L12-L33) 重建純白名單 7 欄位物件（`current`、`hold`、`next`、`locked`、`remaining`、`garbage_rows`、`rows`）並防禦 `toJSON` 夾帶；Rust 端 [`Observation`](../blockfish-engine/src/decision.rs#L40-L52) 標記 `#[serde(deny_unknown_fields)]`，[`bag_mask`](../blockfish-engine/src/decision.rs#L67-L87) 僅以 `(locked + hold.is_some()) % 7` 與 6 顆可見序列合法推導當前 7-bag 剩餘遮罩。
- **獨立對抗性測試**（見 [adversarial.test.mjs](adversarial.test.mjs)）：
  - 直接繞過 JS 層對 `digkiwi-decide` stdin 注入 13 種違規載荷（`seed`、`rng`、`bag_mask`、`next_bag_mask`、`deadline`、6 顆預覽、21 列盤面、7-bag 重複、第 0 手非空 Hold、`remaining=0`、`garbage_rows=10`、未消滿行 `1023`、相鄰同洞垃圾）：**13/13 全數回傳 `action: "error"`**。
  - JS 層測試 `toJSON` 夾帶第 6 預覽/第 21 列、稀疏陣列、負數/浮點數、對局中混入終局灰 `106,106,106,255`、懸空垃圾行、半透明垃圾行：**全數攔截失敗關閉**。

---

### 2. 實戰操作合法性與安全停機

- **純常規輸入與零異常事件**：
  - 官方 Replay `[private]` 全部 **1,141 筆二進位事件**分布如下：
    - 玩家輸入：`MOVE_RIGHT: 250`、`MOVE_LEFT: 176`、`HARD_DROP: 195`、`HOLD_BLOCK: 90`、`SOFT_DROP_BEGIN_END: 88`（恰為 44 組按下/放開，與日誌 44 次 `SD` 吻合）、`ROTATE_RIGHT: 69`、`ROTATE_LEFT: 68`、`ROTATE_180: 25`（合計 917 次操作；非 SD 鍵 `873 / 195 = 4.4769 → 4.48 KPP`）。
    - 遊戲引擎自身事件：`GARBAGE_ADD: 100`、`GRAVITY_STEP: 80`。
    - **零筆** `ARR_MOVE`（未發生 DAS/ARR 連移）、`MOVE_TO`、`MATRIX_MOD`、`BLOCK_SET`、`RANDOMIZER` 或 `AUX` 事件。
- **PPS 與時序控制**：
  - [`Pace`](safety.mjs#L14-L29) 限制 0.25–4 PPS，每次鎖定後重新計時，不可囤積延遲。
  - 實戰設 2 PPS 上限（間隔 ≥ 500 ms），因逐鍵等待畫面確認（中位 60.1 ms/鍵），實際平均 **1.19 PPS**；相鄰 HD 間隔於 [evidence/field-100l.jsonl](evidence/field-100l.jsonl) 最短 **610.242 ms**，於官方 Replay 最短 **611 ms**（最長 1,115 ms，平均 839.31 ms）。
- **物理、重力、鎖定延遲與安全機制**：
  - 實戰完整涵蓋 90 次 Hold（1 次空 Hold、4 次同種方塊 Hold、85 次異種 Hold）、44 次 Instant SD、162 次旋轉/踢牆與 80 次重力下降，全數逐手對齊。
  - 接地鎖定延遲採嚴格保守策略（[`controller.mjs`](controller.mjs#L54-L55) 由首次接地起算 `< 350 ms` 且不重置，低於 Jstris 500 ms 鎖定延遲），超時即於派發前中止。
  - [`guard.mjs`](guard.mjs#L1-L50) 監控 `blur`、`visibilitychange`、`pointerdown`、非預期鍵/重複鍵/修飾鍵、`isTrusted`、焦點元素、帳號名稱、私人房文字及設定視窗；[`safety.mjs`](safety.mjs#L30-L77) 以 `session.lock` 防並行開局、記帳先扣後進、一般模式 24 小時 1 次 + 10 分鐘冷卻、工程模式限定 Flux/2 PPS/無 Bound 且完賽即寫入 `engineeringComplete: true` 永久鎖止。
  - 註：[`physics.mjs`](physics.mjs#L100-L101) 的 `assert(digs <= 1)` 經幾何驗證成立——因 Cheese 垃圾行每列恰 9 格實心且相鄰兩列洞位必異，較低垃圾行的單洞上方必被上列實心格封死，單顆方塊在數學上不可能同時消除兩行垃圾。

---

### 3. 官方 Replay `[private]` 獨立驗證

1. **官方頁面與二進位解碼核對**：
   - 透過瀏覽器唯讀開啟 `〔私人連結省略〕`（無登入、無操作對局），以 10× 播放至完賽並擷取官方 Replay Code（4,706 字元），再以獨立純 Python 重構工具 `jstris-replay-reconstructor` 完整解碼與物理模擬：
     - **帳號**：`[hidden]`
     - **模式**：`Cheese Race 100L`（`m = 196611` → `pmode = 3, subMode = 3`，`target_lines = 100`）
     - **版本 / Seed**：`v3.3` / `[removed]`
     - **時間戳**：`〔時間省略〕` – `〔時間省略〕`（總長 `163.873 s`；最後事件時鐘 `163872 ms` = **2:43.872**，與 `gameEnd - gameStart` 差 1 ms 屬 Jstris `Date.now()` 正常四捨五入差異）
     - **設定**：`Soft Drop = Instant (4)`、`DAS = 133 ms`、`ARR = 10 ms`、`Previews = 5`、`Hold = true`、`Ruleset = Default`、`Block Skin = 0`
     - **結算數據**：**195 顆**、**0 剩餘行**（100/100 垃圾全清、總消 167 行）、**2:43.872**、**1.19 PPS**、**4.48 KPP**、**97 Attack**、**223 Finesse**（與 [evidence/playback.json](evidence/playback.json) 終點數據完全一致）。
2. **全 195 手逐手交叉比對**：
   - 官方 Replay 重構快照 vs. [evidence/field-100l.jsonl](evidence/field-100l.jsonl)：
     - 觀測狀態（`current`、`hold`、`next[0..5]`、`garbage_rows`、`remaining`、20×10 `rows` 位元遮罩）：**0 / 195 偏差**。
     - 按鍵序列（正規化 `GRAVITY_STEP` 與 `SOFT_DROP_BEGIN_END` 成對事件後）：**0 / 195 偏差**。
     - 實際鎖定 4 格座標：**0 / 195 偏差**。
   - **冷凍 Flux 獨立重現**：直接將官方 Replay 解碼出的 195 組 `observable_at_turn_start`（僅含合法可見 7 欄位）餵入重新編譯的 `v0.2.0` `digkiwi-decide --strategy flux`，輸出之 `piece`、`row`、`column`、`rotation` 及完整 `inputs` 與實戰紀錄 **195 / 195 完全一致（0 偏差）**。
3. **第 195 手缺少即時 `lock` 紀錄之專項審查**：
   - 原始實戰日誌 [evidence/field-100l.jsonl](evidence/field-100l.jsonl) 記錄第 195 手（`turn: 194`，`remaining: 1`）依序送出 `Hold`（`Z` 換 `T`）、`CW`、`HD`（`171617.515 ms`）並寫入 `terminal_attempt`；接著站方結算隱藏 `#lrem` 並將盤面轉灰，觸發 `changed while sampling`，安全停止送鍵並保存 `last_visible_centres`（灰色格心 `106,106,106,255` 解碼為底列 `959`、次列 `16`、其餘 18 列全 `0`）。
   - 官方 Replay 第 195 手（`HOLD_BLOCK` `163765 ms`、`ROTATE_RIGHT` `163827 ms`、`HARD_DROP` `163872 ms`）以 `T` 消除第 100 行垃圾後，重構之 `final_board` 與官方回放終局畫面均精確為 `[959, 16, 0, ...]`，與 `last_visible_centres` **逐格 100% 吻合**，足以充分支持 195 顆完賽結論。
4. **原始實戰證據 vs. 事後離線補充區分**：
   - **原始實戰證據**：官方 Replay `[private]`、[evidence/field-100l.jsonl](evidence/field-100l.jsonl)（原始 194 筆 `lock` 與 `stop: changed while sampling` 未經回寫補造）、[evidence/ground-stop.jsonl](evidence/ground-stop.jsonl)、[evidence/opaque-stop.jsonl](evidence/opaque-stop.jsonl)、[evidence/opening-stop.jsonl](evidence/opening-stop.jsonl)。
   - **事後離線修正與驗證**：commit `07085df0` 新增的 [`terminalRows`](vision.mjs#L146-L156)、`hiddenAtEnd` 與 `awaiting_replay` 狀態機，以及 [canvas.test.mjs](canvas.test.mjs)、[audit.mjs](audit.mjs)、[evidence/ground-check.json](evidence/ground-check.json)。

---

## 三、工程品質、測試結果與問題分級

### 實際執行之驗證
- `cargo build --locked --release -p blockfish --features decision,block-stacker --bins`：通過
- `cargo test --locked --release -p blockfish --features decision --lib`：**71/71 通過**
- `node deploy/audit.mjs`：通過
- `node --test deploy/adapter.test.mjs deploy/canvas.test.mjs deploy/adversarial.test.mjs`：**43/43 通過**（既有 36 項 + 獨立對抗性測試 7 項）
- 獨立官方 Replay 重構 + 195 手 Flux 決策重現：**195/195 全數吻合**
- 實戰決策延遲（[evidence/field-100l.jsonl](evidence/field-100l.jsonl)）：min `0.389 ms`、P50 `4.651 ms`、P95 `74.957 ms`、max `316.575 ms`。

### 問題分級
- **必須修正的阻礙性缺陷（Blocker）**：**無**。
- **非阻塞性改善建議（Non-blocking）**：
  1. [`keyboard.mjs`](keyboard.mjs#L41-L42) 的 `hiddenAtEnd` 要求 `!after.caption`：若站方在最後一手隱藏 `#lrem` 的同一幀同時顯示完賽字幕（如 `Finished!`），仍會觸發 `changed while sampling`（安全停機並進入 `collectResult`，但可改為允許合法 `won` 字幕）。
  2. [`controller.mjs`](controller.mjs#L87-L129) 在終局同時出現 `greyRows` 與可見 `remaining === 0` 時，於第 111 行檢查 `if (nextFrame.grid)` 為 `false`，會記錄 `result screen: final cells unavailable` 並跳過 `session.receive({ type: 'finish' })`，即使 `greyRows` 已通過逐格核對。
  3. [`live.mjs`](live.mjs#L36) 開啟 `deploy/local/<UUID>.jsonl` 前未呼叫 `mkdirSync(..., { recursive: true })`（隱含假設 `deploy/local/account.txt` 已存在）。
  4. [`live.mjs`](live.mjs#L154) 與 [`safety.mjs`](safety.mjs#L66)：若對局期間發生系統牆鐘回撥（`Date.now() < now`），`release()` 會在 `finally` 拋出例外，導致跳過 `closeSync(fd)` 並殘留 `session.lock`（屬安全失敗關閉，但可將 `closeSync(fd)` 獨立保護）。
- **尚未經實機驗證的功能**：
  - commit `07085df0` 新增的終局灰色盤面自動確認（`terminalRows` / `hiddenAtEnd` / `awaiting_replay`）僅經離線回歸測試，未在線上實機對局再次驗證。
  - 一般模式（`--one-confirmed-game`）的 24 小時額度與 10 分鐘冷卻，以及 Kite / Tilt / BC-4 三套策略之線上實機執行，均僅經單元/離線測試。

---

## 四、審查環境限制（未宣稱通過之項目）

1. **無 Windows 實機環境**：本次審查於 Linux 沙盒執行，無法實測 [build.ps1](build.ps1)、[login.ps1](login.ps1)、[Offline.cmd](Offline.cmd)、[browser.test.mjs](browser.test.mjs)、[ground-check.mjs](ground-check.mjs)，亦無法於 i5-1135G7 / Windows GNU 重測 [evidence/windows.json](evidence/windows.json) 的 636 筆延遲分位數。
2. **私人未去識別化日誌未提供**：`deploy/local/<UUID>.jsonl` 依設計未入庫，未納入本次檢視。
3. **帳號頁 Hidden 狀態受 Cloudflare 阻擋**：唯讀開啟 `〔私人連結省略〕` 時觸發 Cloudflare 安全驗證（HTTP 403），依規範立即中止，未能於瀏覽器中直接目視確認「Hidden account」標記。
