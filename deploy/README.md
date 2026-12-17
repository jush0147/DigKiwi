# DigKiwi v0.3.0 · Windows 實戰控制台

只供經站方授權的隱藏帳號測試私人 100L Cheese Race。搜尋、權重及研究資料沿用 v0.2.0。[版本驗證](VERIFICATION.md) · [Neon 獨立審查](AUDIT_REPORT.md) · [實戰證據](NEON.md) · [資訊隔離](INTEGRATION.md)

**已完成一局實機驗收，工程模式已停機。** 官方回放從 100 行播放至 0 行，195 顆、2:43.872、1.19 PPS。最後一手結算時即時紀錄停在 194 個 lock 事件，已由終局格心與回放完成核對。去識別化分支不提供測試帳號或該局網址。

## 開啟控制台

1. 從 [GitHub Release](https://github.com/jush0147/DigKiwi/releases/tag/v0.3.0) 下載 Windows x64 ZIP，整包解壓到可寫入的資料夾。電腦需有 Google Chrome。壓縮包已附 Node.js、執行檔及相依套件。這台電腦的原始碼工作區也能直接使用。
2. 雙擊根目錄的 **DigKiwi.cmd**。控制台在離線的臨時 Chrome 中開啟，只顯示設定與本機紀錄。首次使用按「設定帳號」，填核准的隱藏帳號名稱。按「專用登入」親自登入並關閉專用視窗。不要在控制台輸入密碼。舊版的 deploy/local 可在本機保留，切勿放上公開儲存庫。
3. 選擇策略、PPS 上限與 Bound。建議先用 Flux、2 PPS、Bound 關閉。勾選本局授權後按「啟動一局」。單人網址可能直接觸發倒數，請保持專用視窗在前景。若要同看控制台可用第二螢幕，切換遊戲焦點會急停。
4. 右側顯示已挖行數、已鎖定顆數、平均 PPS、操作次數、最新決策毫秒數與本機計時。**Esc、點擊遊戲頁、切換視窗、控制台的緊急停止或關閉控制台**都會阻止後續操作。
5. 在「實戰紀錄」篩選有 Replay 的局，按「逐手日誌」查閱每次觀測、落點、預定路徑、操作意圖與確認結果。可以打開原始 JSONL 或複製連結。「Replay ↗」只開啟網站提供的官方數字編號網址。回放視窗用完請關閉。沒有連結時需向站方紀錄核對。

專用 Chrome 預設使用 `--mute-audio`，不修改 Windows 系統音量。這版沒有連線更動遊戲內的 Sound 設定。若要持久停用遊戲音效，請在下次獲准測試時於遊戲設定關閉 Sound。

## 從原始碼建置與離線示範

在儲存庫根目錄開啟 PowerShell。新環境需 Windows x64、原生穩定版 Rust、Node.js 22.16 以上、npm、已安裝的 Google Chrome。本機測試使用 Rust GNU 1.100.1 及 Node 24.15.0。建置腳本也能找到此工作區 `target/tools` 裡的私有 Rust 工具鏈。

```powershell
.\deploy\build.ps1
node deploy/audit.mjs
```

建置完成後雙擊 [Offline.cmd](Offline.cmd)，選策略和開場、完整局或 Bound 161。預設只跑離線。命令列也可以指定速度。

```powershell
node deploy/demo.mjs --strategy flux --pps 2
node deploy/demo.mjs --strategy kite --opening
node deploy/demo.mjs --strategy tilt --pps 2 --bound 161
node deploy/demo.mjs --strategy bc4 --opening
```

完整示範會先由離線模擬器產生同策略的對照紀錄，再經過另一個程序重做決策。BC-4 全局會很慢。每手引擎逾時為 10 秒，超過立即停止。設定 `--bound 161` 只在數學上已無法達標時停手，正常完賽測試請省略。Ctrl+C 可中止。進度列顯示已鎖定顆數、已挖行數與實際平均 PPS。

## 實機測試

1. 確認站方同意這個隱藏帳號、操作方式、局數、速度及單人 Replay，且不會進入一般排行榜。請勿使用個人帳號。只在本機將已獲准的帳號名以純文字存入 `deploy/local/account.txt`。該檔與所有私人紀錄由 Git 排除。空白或缺檔時不啟動。專用設定檔位於 `%LOCALAPPDATA%\DigKiwi\Chrome`。
2. 首次執行 `.\deploy\login.ps1`，親自登入專用 Chrome，確認 Hidden account 後關閉該視窗。維持英文版、標準純色方塊、五顆預覽、鬼影開啟、預設鍵位、Instant 軟降。此機校準時 DAS 133 ms、ARR 10 ms。建議關閉 Use WebGL。不要在未獲准時進入練習網址調整，該網址本身就可能啟動倒數。
3. 可先執行 `node deploy/check-replay.mjs`。它只開啟既有公開 Replay，比對暫停畫面的兩條取樣路徑。這項校準不會驗證即時遊戲的延遲。
4. 下列命令是控制台以外的單局入口。只在當次測試已獲授權時執行。請保持專用 Chrome 在前景，讓盤面、Hold 和預覽完整可見。

```powershell
node deploy/live.mjs --one-confirmed-game --strategy flux --pps 2
```

未指定單局旗標只會顯示說明。可選 `flux`、`kite`、`tilt`、`bc4`，PPS 的允許範圍為 0.25 至 4，預設 2，實際速度可更低。每次鎖定後重新計時，不會補發先前延誤的輸入。所有啟動只會導向單人私人房一次，沒有重開操作。程式不會登入、發聊天訊息、填驗證碼或呼叫成績提交 API。

**緊急停止** 可按 Esc、切換視窗、點擊頁面或在終端按 Ctrl+C。急停會阻止後續輸入並關閉專用瀏覽器。已送出的按鍵無法撤回。若程式當機留下 `session.lock`，會拒絕新局，應先核對日誌及程序。有任何異常請保留紀錄，不要清空計數。

每個遊戲程序只允許單局，禁止並行、排程及自動重開。即使 0 鍵失敗也保留記帳。一般模式取消舊版固定冷卻與每日額度。請遵守站方限制，避免密集開局或大量提交。異常先查清原因並離線驗證。歷史工程模式已完成驗收，既有完賽鎖繼續保留，控制台不會啟用此模式。

## 讀取結果

`deploy/local/<UUID>.jsonl` 是本機逐手紀錄。依序檢查 session、start、spawn、request、decision、suggestion、input、key_ack、ack、lock、game 或 stop。request 是引擎實際接收的七個欄位。decision 包含落點、完整動作及耗時。input 是送鍵意圖，仍可能被最後的焦點或時限檢查擋下。key_ack 記錄畫面確認，lock 是下一次畫面確認的鎖定結果。終局遭遮擋時只記可見結果。失敗時若已有取樣，會保存最後 276 個格心。Replay 連結需由網站產生，只有到官方頁面驗證可播放後才算通過。

`deploy/evidence` 只包含去識別化的審查資料。不要公開 `local`、Chrome 設定檔、登入資訊或含帳號連結的私人日誌。既有驗收局另有本機 `.jsonl.review.json` 核對檔。只有原始日誌 SHA-256、官方連結及統計一致時才顯示核對結果。這是本機審查註記，不提供伺服器簽章驗證。其他場次不會僅憑取得網址自動標記已核對。

網站有時在最後一次硬降後隱藏剩餘行數，將盤面轉為灰色。只有終局能接受這種顏色。若逐格吻合且計數已不可見，狀態為 `awaiting_replay`，程式停止送鍵。請以官方回放確認成績，保留原始日誌。
