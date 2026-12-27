# 整合評估與資訊邊界

## 為何選擇 Canvas

依測試者轉述，Jez 說單人 Cheese Race 沒有推薦的結構化介面，建議取樣 HTML Canvas 特定座標的顏色。本分支據此採用可見像素與一般鍵盤操作。此資訊只適用於已獲許可的隱藏帳號，不推論其他帳號、對戰房或排行榜也可使用。

| 來源 | 可核對的做法 | 對 100L 的影響 |
|---|---|---|
| [vanflux](https://github.com/vanflux/jstetris-bot/tree/78838edd13ba52e4db088b1e07a91224fbf8d1b2/src/page) | game-canvas.ts 和 next-pieces-canvas.ts 讀 2D 像素，auto-play.ts 依預覽變化操作。tweaks 另會覆寫原型。 | 可參考取樣方法。沒有引入其程式、遊戲物件攔截、強制焦點或 WebGL 攔截。 |
| [zxcl](https://github.com/muse918/zxcl-pc-jstris-tbp/tree/a4964a36a7cc5b1a54d83c080097b487c880fe48) | 站方註冊 Worker，JS 轉 WASM，TBP 以位置回覆。其 PC 流程開局要求六顆預覽。 | 保留座標概念。禁止擴充預覽或操作遊戲佇列。沒有替換任何內建 Bot。 |
| [MisaMinoTBP](https://github.com/jush0147/MisaMinoTBP/tree/610b7d18c9f1d39dbcb6833f3975eb69e0432cdd) | misaImport.js 序列化 Worker 訊息，Bot.cpp 讀取 start、play、new_piece，回傳含 run_id 的 suggestion。 | 借鑑一次一個待處理請求，另以程序隔離原生引擎。 |
| [TBP MVP](https://github.com/tetris-bot-protocol/tbp-spec/blob/31a589f4d1b53e4ce24c9fcc052865407d849457/text/0000-mvp.md) | 規格用 40 列棋盤、可變長 queue，依落點方塊推斷 Hold。 | 沒有逐手挖掘剩餘數、補行後盤面及實際按鍵確認。標準訊息無法區別同種方塊的 Hold。 |
| [Hognose 實戰](https://www.youtube.com/watch?v=ghSqDFPpPT4) | Kixenon 的影片說明記載 169 顆、取得許可、限制可見資訊以及軟降時序問題。 | 公開描述沒有交代取樣 API，無從推論可使用其他機制。 |

[Jstris 說明](https://jstris.jezevec10.com/about/versions)介紹 Bot 對戰、100L 規則與對戰回放。檢查目前新增及編輯表單時共 14 種內建選項，包含 Blockfish 和 zxcl，沒有自訂 Worker URL。[公開 API](https://jezevec10.github.io/jstris-api-docs/)亦未找到單人逐手介面。若未來站方要原生整合，需要註冊專用測試入口、限定可見資料、提供補行後的快照與每手回覆、明確標識非排名且保留單人 Replay。這些都不是現有連線程式的依賴。

## 資料流

launcher.mjs 以斷網臨時設定檔呈現控制台，不啟用本機 HTTP 服務。desk.mjs 只接受固定動作和已驗證的設定，透過 Node IPC 讓 live.mjs 管理專用視窗。停止挑戰後釋放輸入控制與搜尋資源，保留專用視窗。明確關閉遊戲視窗、控制台結束或控制連線中斷時才結束管理程序。回放連結須為指定站方來源及純數字 ID，只在挑戰停止後開啟。讀取本機歷史不會為即時決策提供資料。

window-session.mjs 只保留專用分頁、已核對的帳號、已見 Replay ID、結算卡片核對所需的結果與時間，以及按鍵釋放失敗標記。重新啟動時先確認原網址與唯一分頁，僅在使用者主動啟動時嘗試切回該分頁。重新綁定焦點保護，核對私人房與帳號，按 F4 後須看到合法新開場。每批建立獨立的取消信號，每局重建搜尋與盤面。上批的按鍵、轉入路徑與計時器都不能交給下一批。

held-keys.mjs 只追蹤 Bot 在該遊戲分頁按下的鍵。急停信號會中斷搜尋、取樣和等待，阻止後續按下，並等已派發的按下動作回覆後釋放該鍵。正常結束與中止共用清理流程，完成放鍵及解除監聽後才可重啟。若送出放鍵失敗，禁止在該視窗再次啟動。已派發的按鍵或導覽無法撤銷。

1. browser.mjs 核對專用設定檔、登入者、Hidden account、單人 URL、私人房和 100 行。guard.mjs 監視焦點、鍵盤與滑鼠事件。這些資訊不送進引擎。
2. pixels.mjs 讀取可見的 myCanvas、holdCanvas 和 queueCanvas，共 200、16、60 個格心，另取剩餘行數與提示。尺寸不符、超出視窗或預覽區不是五格時拒絕。直接取樣須通過兩次開場核對。若開場盤面與預覽均透明，本機實戰用 native.mjs 和 sampler.rs，避免每鍵要求 Chrome 縮放截圖。透過瀏覽器程序資訊只選取專用 Chrome 的 PID。Windows 助手核對前景程序、唯一可見渲染視窗、DPI、邊界及格心遮擋，使用 BitBlt 在記憶體複製格心外接矩形，僅傳回 276 個格心的 RGB（828 位元組）。不保存桌面影像。遇到可恢復錯誤，incident 與 resample 保存當時最後一組合法可見格心。中止時 last_visible_centres 保存末次取樣。停止後，控制台可在本機讀取含完整格心的事件重建現場。取樣前後重新核對視窗、帳號、房間、版面與計數。局中不切換來源。原有的 CDP 截圖僅用於回放校準與離線測試。
3. vision.mjs 以標準色、透明度、形狀、已知堆疊與重力方向排除鬼影及活動方塊。physics.mjs 重用規則資料，重新檢查旋轉、踢牆、位置、消行和補行數，只允許未知的新行出現在應補入的位置。看不見的頂線不推測。相同方塊互換 Hold 時畫面可能完全不變，只能核對按鍵事件和交換後姿態。
4. controller.mjs 建立可見快照，交給 session.mjs 與 protocol.mjs。它們核對階段、七袋歷史、Hold、輸入序列、末端座標和下一手盤面。engine.mjs 重建單一白名單 JSON 物件，傳給獨立 digkiwi-decide 子程序。Windows 子程序只額外繼承 SystemRoot 環境變數。邊界防止誤傳資料，不提供對惡意本機執行檔的作業系統沙箱。
5. keyboard.mjs 送常規按鍵。半空中的移動、旋轉與 Hold 可[連續送出後取樣一次](V2-WINDOWS.md#連按後一次確認)，其餘逐鍵取樣。水平點按須短於 DAS，避免 ARR 連移。SD 按下後觀察是否到達預期高度，再釋放。HD 前重新驗證路徑。鎖定延遲採保守逾時門檻，沒有讀取遊戲內部計時器。
6. demo.mjs 與 fixture.mjs 僅供離線使用，資料來自發布版模擬器。實機路徑不匯入它們。離線 JSON Lines 的 digkiwi-100l-v1 是本專案測試契約，不是已註冊的官方 TBP Worker。它接受 rules → 每手 start、suggest、play → finish，任一階段可 stop。每次 start 限 20×10 由下往上的 settled board，空格用 null，垃圾用 G，queue 恰為當前加五顆。turn 是已鎖定數。沒有 new_piece、隨機器或額外隱藏列。

本機只讀取被允許的畫面資訊，不讀取遊戲實例、儲存空間、亂數狀態、網路封包或 Replay 內容資料。無腳本原型替換、計數器寫入或直接成績提交。

## V2 Wide 與 Convert

新版以同一個 digkiwi-decide 執行檔處理八種策略。每個引擎實例依策略選定搜尋用的踢牆判定。僅 wide_v2 與 convert 啟用 Neon V2，包含 Convert 評估的 Flux 候選。舊版 wide 及其餘策略仍用原判定。未啟用 Ledge，實機按鍵白名單與逐鍵確認機制維持原樣。

Convert 在本機依可見盤面、七袋歷史和固定模型評估候選。內部抽樣產生假設續局，無法存取站方亂數、額外預覽或真實未來垃圾行。兩份凍結模型編入執行檔。離線模擬器的識別碼與預期結果只出現在 v2-fixture.mjs 和測試端。實戰沿用七欄觀測、Bound、前景保護、取消信號和放鍵流程。詳見[離線驗證](V2-WINDOWS.md)。

## 本機連跑修正

在兩次讀圖之間，若三塊畫布只作相同平移，視窗、捲動、DPI、格距及尺寸均相同，連續兩次量測穩定後可重新定位，記為 canvas_relocated。讀圖期間改變、各區位移不一致、縮放或改變預覽範圍都會停機。重新定位不會重送按鍵。

參考 [Jstris 官方鎖定延遲說明](https://github.com/jezevec10/jstris-guide/blob/master/guide.md#lock-delay)。第一次接地起保留 4 秒總期限，另外有 350 毫秒短期限。只有經過逐格核對的成功橫移才從該鍵派發時間更新短期限。S、Z 或 I 的 180 度踢牆若經規則計算四格完全相同，記錄 same_footprint，核對可信按鍵事件和四格，下一步照常驗證。占格相同時無法由畫面分辨內部朝向。

series.mjs 接受經確認的普通完賽、明確頂出、有效 Bound 和白名單內的單局操作失敗。F4 限批次控制器在同一專用分頁送出，搜尋器的按鍵白名單不含 F4。重開會清除上一局的歷史及搜尋程序。無法確認的結算、驗證頁、失焦、非預期輸入和未知錯誤會停機。詳見[挑戰版測量及恢復邊界](CHALLENGE.md)。舊版獨立審查僅涵蓋當時的單局程式。

斷網驗證時依序執行 `node deploy/sample-check.mjs`、`node deploy/ground-check.mjs --window --native` 和 `node deploy/speed-check.mjs`。三者只用臨時的本機頁面，需讓視窗保持前景。速度測試用固定的 159 顆參考軌跡和合成結算畫面，不代表官方實戰。

### 前一版本 02464153 的本機驗證紀錄（2026-12-18）

- 最近 19 次已進場日誌中有 8 次接地超時、2 次 180 度同格旋轉未確認、1 次版面變化、7 次正常 Bound 與 1 次待核對回放。按實際操作時間與最後一張格心資料重算，8 次接地和 2 次旋轉的已觀察部分都符合修正後的條件。沒有推斷未執行的後續動作。舊日誌缺少版面位移量，無法認定該次可自動恢復。
- Windows 前景測試核對 24 張合成圖，每張 276 格。取樣中位數 33.2 ms、P95 39.0 ms。整體平移後核對成功，單區位移拒收。舊版第 19 手接地動作離線測試 10 次，均在 230 至 265 ms 內準備好硬降。
- 斷網 Chrome 接收一次 F4 後，在相同分頁顯示新倒數與合成開場。Flux 設定 4 PPS，159 顆、729 鍵、46.969 秒、平均 3.385 PPS。最短相鄰硬降意圖間隔 256.731 ms。計時從辨識開場開始，不含倒數。沒有實際提交或產生官方回放。
- 63 項 Node 與離線 Chrome 測試通過，既有 `audit.mjs` 證據核對通過。未對新版進行連線驗收，真實刷新延遲、F4 倒數與觀看時是否仍閃爍有待確認。
