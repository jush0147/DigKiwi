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

v0.3.0 的 launcher.mjs 以斷網臨時設定檔呈現控制台，不啟用本機 HTTP 服務。desk.mjs 只接受固定動作和已驗證的設定，透過 Node IPC 啟動一次 live.mjs。控制台關閉或連線中斷會中止遊戲程序。回放連結須為指定站方來源及純數字 ID，只在遊戲程序結束後開啟。讀取本機歷史不會為即時決策提供資料。

1. browser.mjs 核對專用設定檔、登入者、Hidden account、單人 URL、私人房和 100 行。guard.mjs 監視焦點、鍵盤與滑鼠事件。這些資訊不送進引擎。
2. pixels.mjs 以最近鄰縮小可見的 myCanvas、holdCanvas 和 queueCanvas，分別取得 200、16、60 個格心，另取畫面顯示的剩餘行數與提示。尺寸不符、超出視窗或預覽區不是五格時拒絕。直接取樣須通過兩次開場核對。若開場棋盤與預覽都透明，composite.mjs 使用 Chromium 的 Page.captureScreenshot，只傳入涵蓋三個可見畫布的裁切座標，禁用超出視窗的擷取。每格保留至少八個像素寬度，核對取樣前後的版面和計數，取格心後丟棄影像。合成圖不寫檔。取樣途徑一經選定，局中不會用別的狀態來源修補錯誤。
3. vision.mjs 以標準色、透明度、形狀、已知堆疊與重力方向排除鬼影及活動方塊。physics.mjs 重用規則資料，重新檢查旋轉、踢牆、位置、消行和補行數，只允許未知的新行出現在應補入的位置。看不見的頂線不推測。相同方塊互換 Hold 時畫面可能完全不變，只能核對按鍵事件和交換後姿態。
4. controller.mjs 建立可見快照，交給 session.mjs 與 protocol.mjs。它們核對階段、七袋歷史、Hold、輸入序列、末端座標和下一手盤面。engine.mjs 重建單一白名單 JSON 物件，傳給獨立 digkiwi-decide 子程序。Windows 子程序只額外繼承 SystemRoot 環境變數。邊界防止誤傳資料，不提供對惡意本機執行檔的作業系統沙箱。
5. keyboard.mjs 送常規按鍵並逐鍵取樣。水平點按須短於 DAS，避免 ARR 連移。SD 按下後觀察是否到達預期高度，再釋放。HD 前重新驗證路徑。鎖定延遲採保守逾時門檻，沒有讀取遊戲內部計時器。
6. demo.mjs 與 fixture.mjs 僅供離線使用，資料來自發布版模擬器。實機路徑不匯入它們。離線 JSON Lines 的 digkiwi-100l-v1 是本專案測試契約，不是已註冊的官方 TBP Worker。它接受 rules → 每手 start、suggest、play → finish，任一階段可 stop。每次 start 限 20×10 由下往上的 settled board，空格用 null，垃圾用 G，queue 恰為當前加五顆。turn 是已鎖定數。沒有 new_piece、隨機器或額外隱藏列。

本機只讀取被允許的畫面資訊，不讀取遊戲實例、儲存空間、亂數狀態、網路封包或 Replay 內容資料。無腳本原型替換、計數器寫入或直接成績提交。
