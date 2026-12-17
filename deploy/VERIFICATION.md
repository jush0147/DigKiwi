# v0.3.0 發布驗證

[Neon 審查全文，去識別化版](AUDIT_REPORT.md) · [實戰與離線證據](NEON.md) · [本次測試清單、稽核結果及檔案雜湊](verification-v0.3.0.json)

## 版本與範圍

Neon 審查的是部署提交 `07085df04625c9586c8ddafdcff37376a7e1f052`。報告及七項測試來自獨立提交 `54dc954cea8677c5a167d401cea5d9c4bb1b4452`，原分支保持不動。原報告 Git blob 為 `b87cec5fc68c8f1a8709ff56bcec2ac2403275b8`，測試為 `4b80e1cb9285a0ecae6097a33d063f87742a85e5`。本版保留報告原判定並移除識別資料，違規注入測試用合成字串，測試舊缺陷的斷言已改驗修正後行為。

Neon 確認官方 Replay 的 195 手、917 次操作、落點及終局與部署資料一致。其獨立重構統計為 1,141 筆事件、最短硬降間隔 611 ms。站方帳號頁在審查環境中無法通過 Cloudflare，Neon 無法另行目視核實隱藏標記。原始部署版在進入前會檢查該標記。這次發行沒有新增線上對局、提交成績或重新取得回放內容。

## 四項修正

| 項目 | 修正與驗證 |
|---|---|
| 隱藏計數與字幕同時出現 | 只有預計清除最後一行的硬降可接受合法完賽字幕或隱藏計數。拒絕非終局、重開、暫停、失敗與混雜提示。測試涵蓋 1、0、已隱藏及錯誤的前值。 |
| 終局灰色盤面與零行 | 逐列比對後，Canvas 專用 finish 訊息傳遞實際灰色占用遮罩。完整 195 手回歸要求最後一筆 lock、result 和 finish 關閉理由都成立。任一格不同就停止。無可見計數或合法完賽提示的灰色盤面仍待回放核對。 |
| 新安裝日誌 | 遞迴建立目錄，再以排他方式開啟 UUID 日誌。測試缺少多層目錄、重名和路徑穿越。沒有帳號時不登入或開局。 |
| 時鐘回撥 | 結束時間不早於開始，保留開局與工程完賽狀態，再回報時間錯誤。鎖檔和日誌分開用 finally 清理。回歸涵蓋回撥、寫入失敗、重複釋放、並行拒絕及時間恢復後再次取得鎖。 |

以 Windows x64、Rust GNU 1.100.1、Node 24.15.0 和 Chrome 158.0.8127.108 執行。Rust 決策庫 71 項、Node 與 Chrome 51 項全部通過。原生 Flux 重算歷史 195 個觀測與離線 159 個觀測。獨立 audit.mjs 重算舊實戰最短輸入意圖間隔 610.242 ms、917 筆輸入、灰色終局與九筆回放畫面統計，另驗證離線 159 顆、729 鍵。原始 JSONL 仍只有 194 筆 lock，沒有補造。

## 實機驗證界線

- **已有實戰證據**　原部署版的 Flux、2 PPS 上限、Bound 關閉完成一次 100L，195 顆、2:43.872、1.19 PPS。這一局無法估計穩定完賽率。
- **只經離線驗證**　新版終局路徑、Windows 控制台啟停與狀態傳遞、視窗關閉、逐手檢視、回放篩選與網址白名單。UI 測試使用斷網 Chrome 和替代程序，不會開啟實際登入頁或回放頁。專用視窗靜音參數與遊戲內 Sound 偏好尚未經新版實機確認。
- **尚未線上驗證**　BC-4、Kite、Tilt、其他 PPS 設定和啟用 Bound 的遊玩結果。BC-4 在既有 Windows 測量中決策較慢。沒有調整策略或權重來追求速度。

## 重跑方式

在完整原始碼根目錄執行。最後兩條 git diff 預期沒有輸出。

```powershell
.\deploy\build.ps1
node --test 'deploy/*.test.mjs'
node deploy/audit.mjs
git diff --name-only 840ae2dd HEAD -- blockfish-engine/src models research benchmarks support
git diff --name-only 07085df0 HEAD -- deploy/evidence
```

Windows ZIP 可在解壓目錄直接驗證。測試只用臨時設定檔。

```powershell
.\deploy\runtime\node.exe --test 'deploy/*.test.mjs'
.\deploy\runtime\node.exe deploy/audit.mjs
```

完整建置後可用 `deploy/package-windows.ps1` 封裝。腳本驗證官方 Node.js 24.15.0 x64 ZIP 的 SHA-256，帶入該執行檔及 LICENSE、已鎖定的 Playwright Core 和 pngjs 及其授權資料、兩個 Rust 原生程式、測試與檢查所需證據。GitHub Release 提供完整原始碼與套件雜湊。
