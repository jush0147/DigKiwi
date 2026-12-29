# DigKiwi · Windows 實戰控制台

v0.4.0 只供站方授權的隱藏帳號測試私人 100L Cheese Race。目前有十二個策略選項，預設使用 **V2 Wide 48 Net**。v0.4.0 壓縮檔沒有這個選項，預設仍是 V2 Wide，要使用請[從原始碼建置](#從原始碼建置與離線示範)。[新版離線驗證與測速](V2-WINDOWS.md) · [原六策略測量](CHALLENGE.md) · [資訊隔離](INTEGRATION.md) · [v0.3.0 驗證](VERIFICATION.md) · [原版獨立審查](AUDIT_REPORT.md)

本機既有 Kite 最佳局在即時日誌留下 171 個鎖定事件。第 172 次硬降後盤面轉灰，官方回放顯示 **172 顆、46.287 秒、3.72 PPS**。舊日誌原封保留，回放核對結果另存。原有 [Flux 195 顆驗收](NEON.md)也保留。

## 開啟控制台

1. 在 Windows x64 安裝 Google Chrome。從 [v0.4.0 發布頁](https://github.com/jush0147/DigKiwi/releases/tag/v0.4.0) 下載 **DigKiwi-v0.4.0-windows-x64.zip** 和同名 .sha256，用 PowerShell 的 `Get-FileHash .\DigKiwi-v0.4.0-windows-x64.zip` 核對摘要。完整解壓至可寫入的新目錄，保留資料夾結構。已含 Node、相依套件與原生執行檔，無須另裝 Rust。只想離線試跑可直接開啟 **deploy\Offline.cmd**，選 7 和 O 測試 V2 Wide 開場。升級前請關閉舊控制台及專用視窗，備份舊版 deploy/local。要沿用紀錄時只在本機將它複製到新目錄的 deploy/local，勿覆蓋已有紀錄。
2. 雙擊根目錄的 **DigKiwi.cmd**。控制台在離線的臨時 Chrome 中開啟，只顯示設定與本機紀錄。首次使用按「設定帳號」，填核准的隱藏帳號名稱。按「專用登入」親自登入並關閉專用視窗。不要在控制台輸入密碼。舊版的 deploy/local 可在本機保留，切勿放上公開儲存庫。
3. 選擇策略、PPS 上限與 Bound。預設為 V2 Wide 48 Net、4 PPS、單局、Bound 關閉。已保存過設定的電腦會沿用上次選的策略。按啟動按鈕就會開始，不再每次勾選。首次開啟專用視窗會核對 Hidden account。以後在原分頁直接核對帳號、私人房、網址和焦點。進入單人網址可能直接倒數，請保持專用視窗在前景，避免視窗蓋住方塊區。若要同看控制台可用第二螢幕，切換遊戲焦點會急停。
4. 右側顯示已挖行數、已鎖定顆數、平均 PPS、操作次數、最新決策毫秒數與本機計時。**Esc、點擊遊戲頁、切換視窗、控制台的緊急停止或關閉控制台**都會阻止後續操作。
5. 在「實戰紀錄」篩選有 Replay 的局，按「逐手日誌」查閱每次觀測、落點、預定路徑、操作意圖與確認結果。可以打開原始 JSONL 或複製連結。「Replay ↗」只開啟網站提供的官方數字編號網址。回放視窗用完請關閉。沒有連結時需向站方紀錄核對。

專用 Chrome 預設使用 `--mute-audio`，不修改 Windows 系統音量。這版沒有連線更動遊戲內的 Sound 設定。若要持久停用遊戲音效，請在下次獲准測試時於遊戲設定關閉 Sound。

控制台會自動把上次選擇的策略、PPS、Bound、局數、時間、達標條件、重開與完賽頻率、重整選項及統計與紀錄篩選保存在本機的 `deploy/local/preferences.json`。重開後仍需按啟動才會開始。在策略旁按「恢復預設」即可重設這些選項，保留登入、歷史與 Replay。命令列的預設上限仍為 2 PPS。

控制台把每份日誌的摘要存在 `deploy/local/summaries.json`，再次開啟只讀新增或有變動的日誌。第一次開啟，或摘要格式隨更新改變時，會重讀全部日誌一次。這個檔可以隨時刪除，不影響原始日誌與統計。

## 停止、查看現場與重新啟動

- 按 **Esc** 或「緊急停止」後，控制台取消待執行的決策、按鍵、重開與重整，向原遊戲分頁釋放 Bot 按住的鍵。已送到遊戲的操作無法撤回。若無法確認放鍵成功，會要求先關閉該視窗。
- 停止、達標、完成指定局數或異常中止後保留已驗證的專用 Chrome，登入狀態由網站維持。**Jstris 仍會自行落下方塊**，停止 Bot 不會暫停遊戲。
- 到「實戰紀錄」選「有異常畫面」，按「異常畫面」可逐張查看出錯時最後取得的盤面、Hold、Next-5、手數和原因。即使後續恢復成功或已自動重開，仍可在整批停止後回看。畫面由 276 個可見格心重建，不含整個桌面或網站。還沒取得完整取樣時只保留已有日誌。
- 可改選策略、PPS、Bound 和挑戰模式後直接啟動。控制台會嘗試把原分頁帶到前景，確認安全後送一次 **F4 開新局**，重新建立決策器與盤面追蹤，清空當局計數及本批計時。歷史統計、最佳局與 Replay 連結保留。遇到未知視窗或失焦會停止。
- 要結束專用 Chrome，按「關閉遊戲視窗」或關閉控制台。這不會清除設定檔或日誌。若登入已過期，請重新使用「專用登入」。

## 同分頁連跑

控制台下排的 **Wide** 沿用原版策略及其歷史紀錄。**V2 Wide**、**V2 Wide 48**、**V2 Wide 48 Net**、**V2 Wide 48 Trial**、**V2 Wide 48 Luck** 和 **Convert** 各自統計，舊日誌不會改名。換策略時先停止，選好後再次啟動即可。

| 選項 | 使用建議 |
|---|---|
| V2 Wide 48 | 與 V2 Wide 同一套演算法，每手抽 48 組未來而不是 12 組，最多用 8 個執行緒，並留兩個給瀏覽器。離線平均約少 0.7 顆。 |
| V2 Wide 48 Net（預設） | V2 Wide 48 加上[自我對弈學來的盤面估值](https://github.com/jush0147/DigKiwi/issues/113)。3,000 局離線配對平均再少 1.09 顆，每手計算時間約 3 倍。i5-1135G7 上限 4 PPS 時實測 3.43 PPS，V2 Wide 48 為 3.71。實戰最佳 **166 顆、46.052 秒、3.60 PPS**，由測試者對照官方 Replay。 |
| V2 Wide 48 Trial | Neon 的版本。搜尋[越深越窄](https://github.com/jush0147/DigKiwi/issues/246)，省下的時間拿來替最好的兩手[各往下試打兩手](https://github.com/jush0147/DigKiwi/issues/284)。3,024 局離線配對，比沒有試打的同一個搜尋平均少 0.27 顆，95% 區間 0.07 至 0.47。對 V2 Wide 48 Net 估計少約 0.2 顆，沒有直接配對過。尚無實戰紀錄。 |
| V2 Wide 48 Luck | 平常和 V2 Wide 48 Net 相同。預期 177 顆以內的局才慢慢想，每手最多約 2.5 秒，挑[最能接住好運的一手](https://github.com/jush0147/DigKiwi/issues/285)。離線估計 156 顆以內的機會是 1.84 倍，95% 區間 1.32 至 2.43，仍約五千五百萬局一次。平均顆數不變好。尚無實戰紀錄。 |
| V2 Wide | 採用 Neon 修正的踢牆順序判定。配對評估中的平均顆數與穩定性較佳。 |
| Convert | 部分中盤局面會比較兩個合法候選走法。決策通常較慢，尚無證據顯示 ≤170 顆更有優勢。 |
| Wide | 原版，已有 **167 顆、45.329 秒、3.68 PPS** 的實戰紀錄。 |
| BC-4、Flux、Kite、Tilt、Pivot | 既有策略。BC-4 在本機無法穩定達到 4 PPS。 |

PPS 設定是硬降速度上限。設為 4 時，三套受測策略在同一個斷網 Chrome 合成開場都約為 3.77 PPS。V2 Wide 與 Convert 已有啟用 Bound 的實機紀錄，完整 100L 完賽與官方 Replay 仍待驗證。Pivot、PB 過渡與重整流程尚待實站驗證。

| 運行方式 | 停止條件 |
|---|---|
| 單局 | 一局結束即停，預設選項。 |
| 指定局數 | 以進場計次，含 Bound、頂出和操作異常。 |
| 指定時間 | 分鐘數從批次開始計算。到時完成當局，不再開新局。 |
| 持續挑戰 | 直到人工停止、達標或觸發保護。 |

**Bound 停損**決定何時放棄當局。**達標即停**決定完賽幾顆以內要結束整批。兩項獨立設定。例如選 Kite、上限 4 PPS、30 分鐘、Bound 175、達標 170，則 171 至 175 顆完賽後仍繼續，170 顆或更少就停止。關閉 Bound 也能連跑。

勾選 Bound 就會啟用 [Combo 停損](BOUND.md)，所有策略共用。先檢查非 O 供應，接近目標極限時再用袋內片種、Hold、可見洞序與堆疊排除無解。搜尋未定時繼續。以 167 顆為個人紀錄時，欲刷新可設 166，挑戰 sub-160 可設 159。統計中的「Bound 淘汰」已包含 Combo 次數，舊日誌仍可讀。從 Git 更新後需重新建置 Rust 決策器才能使用新版。

**希望不大就提早重開**（預設關閉）和 Bound 不同，它不是證明。引擎每手估計這局最後會用幾顆，超過門檻就重開，把時間留給新的一局。門檻由 Bound 的目標、PPS 上限和重開頻率算出來，改目標就跟著變。每小時的達標次數會變多，但也會丟掉一些本來能達標的局。限 V2 Wide 48 Net、Trial、Luck 連跑，Bound 設 150 至 180 顆。重開頻率上限照舊。沒打完的局在 Jstris 不留紀錄。離線驗證見 [研究紀錄](https://github.com/jush0147/DigKiwi/tree/research/opus/headroom/research/headroom/leave)。

連跑沿用同一專用分頁。普通完賽、可辨識的頂出、Bound 和可恢復的單局操作失敗都能接續下一局。前 9 行不再另設門檻。每次只送一次 F4，核對新倒數、100 行、空 Hold 和合法盤面。每局建立新引擎與 JSONL。

上一局有新紀錄時，先等待已辨識的結算字幕淡出。持續顯示且穩定的合法結算卡片可由 F4 關閉。重開後，若舊字幕與新倒數短暫重疊，程式會等到字幕清空、確認新倒數及兩次一致的開場後才操作。

**F4 未同步時，整批最多重整一次** 在控制台連跑模式預設勾選，可自行關閉。若 F4 已送出但 9 秒內仍無法同步，只有專用帳號、分頁、焦點和畫面再次核對通過才允許同分頁重整。效果等同 F5，會另計新局。剩餘時間、局數、頻率和達標條件都繼續生效。單局、失焦、未消失的未知畫面、驗證頁或站方限制都不會觸發重整。命令列連跑需另外傳入 `--reload-once` 才啟用。

「重開與完賽頻率」預設每分鐘最多 6 次進場、每小時最多 6 次完賽，均可在 1–12 之間設定。這是本機單批保護。以進場間隔及最近一小時完賽數計，長局結束後不加固定冷卻。達完賽上限時，暫緩下一局。請勿透過反覆手動啟動規避。使用範圍仍限經授權的私人測試，避免大量提交。

相同操作錯誤連續兩局，或不同操作錯誤連續三局時停止整批。失焦、意外輸入、頁面或帳號改變、驗證頁、未確認終局、未知錯誤直接停止。檢查紀錄再處理。若螢幕熄滅，Windows 仍須保留可用的前景桌面，詳見[離線檢查](CHALLENGE.md)。

## 卡在 Cloudflare 驗證時

以下按鈕適用於v0.4.0，原始 v0.3.0 壓縮包未包含這兩個按鈕。

1. 若控制台仍在等待帳號，先停止。有保留視窗時按「關閉遊戲視窗」，再關閉專用的登入及回放視窗。保留控制台。
2. 按「人工驗證 ↗」。一般 Chrome 會用專用設定檔開啟指定的帳號頁。請親自完成驗證，核對登入名稱及 **Hidden account**，再關閉該視窗。若未登入，使用「專用登入 ↗」。
3. 按「只檢查帳號」。控制台會以實戰相同的方式確認帳號頁網址、登入名稱、頁面標題和隱藏狀態，然後關閉專用視窗。可用 Esc 取消。這兩個按鈕不會開啟 100L、啟動決策器或寫入開局記帳。
4. 若控制台再次卡在驗證，請停止重試。可把發生時間與驗證頁顯示的 Ray ID 提供給站方，請站方確認支援的測試方式。請勿提供 Cookie 或登入資料。

控制台只觀察目前頁面，偵測到驗證頁時會提示，自帳號頁載入後最多等待約 12 秒。程式不會點擊驗證、重載或自動重開。記錄中只有帳號檢查就停止的項目顯示「未開局」。若已嘗試進入模式，仍保留開局記帳，即使沒有送鍵也一樣。

## 從原始碼建置與離線示範

在儲存庫根目錄開啟 PowerShell。新環境需 Windows x64、原生穩定版 Rust、Node.js 22.16 以上、npm、已安裝的 Google Chrome。本機測試使用 Rust GNU 1.100.1 及 Node 24.15.0。建置腳本也能找到此工作區 `target/tools` 裡的私有 Rust 工具鏈。

```powershell
.\deploy\build.ps1
node deploy/audit.mjs
```

建置完成後雙擊 [Offline.cmd](Offline.cmd)，選策略和開場、完整局或 Bound 161。預設只跑離線。命令列也可以指定速度。

```powershell
node deploy/demo.mjs --strategy wide_v2_48_net --opening
node deploy/demo.mjs --strategy wide_v2 --opening
node deploy/demo.mjs --strategy convert --opening
node deploy/demo.mjs --strategy flux --pps 2
node deploy/demo.mjs --strategy kite --opening
node deploy/demo.mjs --strategy tilt --pps 2 --bound 161
node deploy/demo.mjs --strategy wide --opening
node deploy/demo.mjs --strategy pivot --opening
node deploy/demo.mjs --strategy bc4 --opening
```

完整示範會先由離線模擬器產生同策略的對照紀錄，再經過另一個程序重做決策。BC-4 全局會很慢。每手引擎逾時為 10 秒，超過立即停止。設定 `--bound 161` 只在數學上已無法達標時停手，正常完賽測試請省略。Ctrl+C 可中止。進度列顯示已鎖定顆數、已挖行數與實際平均 PPS。

### Linux（X11）

需要 X11 桌面、Google Chrome、Rust、Node.js 22.16 以上，以及 X11 開發檔（Debian、Ubuntu 為 `libx11-dev`、`libxext-dev`）。Wayland 工作階段不能讀取桌面畫面，請改用 X11 登入。

```sh
deploy/build.sh      # 建置並執行全部離線測試
deploy/Offline.sh    # 離線示範，可接策略名與 --opening 或 --bound 161
deploy/DigKiwi.sh    # 控制台
```

畫面取樣改用 [sampler-x11.rs](sampler-x11.rs)，輸入、輸出與拒絕條件和 Windows 版相同。遊戲視窗不在最前面、被遮住、移動或縮放時立即停止。專用 Chrome 與進場紀錄放在 `~/.local/share/DigKiwi`。目前只做過離線測試，尚未連線驗收。

沒有螢幕的機器可以用虛擬桌面測試：

```sh
xvfb-run -a -s '-screen 0 1600x1000x24' node deploy/sample-check.mjs
xvfb-run -a -s '-screen 0 1600x1000x24' node deploy/speed-check.mjs 4 wide_v2_48 --paired --native
```

## 實機測試

1. 確認站方同意這個隱藏帳號、操作方式、局數、速度及單人 Replay，且不會進入一般排行榜。請勿使用個人帳號。只在本機將已獲准的帳號名以純文字存入 `deploy/local/account.txt`。該檔與所有私人紀錄由 Git 排除。空白或缺檔時不啟動。專用設定檔位於 `%LOCALAPPDATA%\DigKiwi\Chrome`。
2. 首次執行 `.\deploy\login.ps1`，親自登入專用 Chrome，確認 Hidden account 後關閉該視窗。維持英文版、標準純色方塊、五顆預覽、鬼影開啟、預設鍵位、Instant 軟降。此機校準時 DAS 133 ms、ARR 10 ms。建議關閉 Use WebGL。不要在未獲准時進入練習網址調整，該網址本身就可能啟動倒數。
3. 可先執行 `node deploy/check-replay.mjs`。它只開啟既有公開 Replay，比對暫停畫面的兩條取樣路徑。這項校準不會驗證即時遊戲的延遲。
4. 下列命令是控制台以外的單局入口。只在當次測試已獲授權時執行。請保持專用 Chrome 在前景，讓盤面、Hold 和預覽完整可見。

```powershell
node deploy/live.mjs --one-confirmed-game --strategy wide_v2 --pps 2
```

無啟動旗標只顯示說明。連跑可用 `--attempts 5`、`--attempts time --minutes 30` 或 `--attempts goal` 取代 `--one-confirmed-game`。可另加 `--bound 175`、`--target 170`、`--rate 6` 及 `--finish-rate 6`。策略接受 `wide_v2_48_net`（預設）、`wide_v2_48`、`wide_v2`、`convert`、`flux`、`kite`、`tilt`、`wide`、`pivot`、`bc4`。PPS 上限 0.25 至 4，預設 2。決策、移動與等待可以重疊，每次硬降送鍵完成後重新計時，不補發延誤的輸入。實際速度由決策、按鍵數和畫面回應速度決定。程式不會登入、發聊天訊息、填驗證碼或呼叫成績提交 API。

**命令列緊急停止** 可按 Esc、切換視窗、點擊頁面或在終端按 Ctrl+C。直接執行 live.mjs 時，命令結束會關閉專用瀏覽器。要在多批挑戰間保留視窗，請使用 DigKiwi.cmd。若程式當機留下 `session.lock`，會拒絕新局，應先核對日誌及程序。有任何異常請保留紀錄，不要清空計數。

同時只允許一局。即使進場後 0 鍵失敗也保留記帳。沒有固定冷卻或每日額度。請遵守站方限制，避免密集開局或大量提交。歷史工程模式已完成驗收，既有完賽鎖繼續保留，控制台不會啟用此模式。

## 讀取結果

`deploy/local/<UUID>.jsonl` 是本機逐手紀錄。依序檢查 session、start、spawn、request、decision、suggestion、input、key_ack、ack、lock、game 或 stop。request 是引擎實際接收的七個欄位。decision 包含落點、完整動作及耗時。input 是送鍵意圖，仍可能被最後的焦點或時限檢查擋下。key_ack 記錄畫面確認，lock 是下一次畫面確認的鎖定結果。終局遭遮擋時只記可見結果。失敗時若已有取樣，會保存最後 276 個格心。Replay 連結需由網站產生，只有到官方頁面驗證可播放後才算通過。

`deploy/evidence` 只包含去識別化的審查資料。不要公開 `local`、Chrome 設定檔、登入資訊或含帳號連結的私人日誌。既有驗收局另有本機 `.jsonl.review.json` 核對檔。只有原始日誌 SHA-256、官方連結及統計一致時才顯示核對結果。這是本機審查註記，不提供伺服器簽章驗證。其他場次不會僅憑取得網址自動標記已核對。

最後一手若為灰色盤面且剩餘行數消失，必須與預測占格完全吻合並有新官方 Replay 連結才計完賽，否則保持待核對、停止操作。實際播放核對會另行標示。關閉專用視窗後，可用 `node deploy/review-saved.mjs <日誌的 UUID>` 核對單一已存的官方回放。此指令會連線播放，檢查可見作者、100→0 及官方統計，不進入遊戲。重開控制台載入核對結果。

控制台開啟時從私人日誌重建歷史，逐局更新 `deploy/local/statistics.json`。可依策略篩選累計次數、顆數分布、門檻命中、PPS、運行時間及每小時速率。最佳局會複製至 `deploy/local/best/`，`best.json` 索引含日誌雜湊與站方 Replay 連結。未取得的連結留空。這是連結存檔，無法保證站方永久保存影片。
