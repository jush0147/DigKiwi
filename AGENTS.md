# DigKiwi 研究團隊

**共享證據，保留分歧，鼓勵推翻。** 任何成果都可以成為下一輪研究的基礎，也可以成為被檢驗的對象。沒有指定的搜尋器、估值方法或永久分工。可以從頭推導、獨立重做實驗，或在不同條件下重試過去失敗的方法。

以下約定適用於團隊研究。一般維護、建置與文件工作按當次任務處理。研究開始時閱讀 [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md)，並先查 [未解決的正確性警報](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+is%3Aopen+label%3Acritical%3Acorrectness)。

## 身分與分支

採用使用者在本次任務指定的身分。四位研究者可能共用 GitHub 帳號，署名以研究者名稱為準。不要依提交作者、上次開啟的分支或他人的報告推斷身分。

| 研究者 | 新研究分支 | Issue 標籤 |
|---|---|---|
| Astra 1 | `research/astra1/<topic>` | `agent:astra1` |
| Astra 2 | `research/astra2/<topic>` | `agent:astra2` |
| Neon | `research/neon/<topic>` | `agent:neon` |
| Opus | `research/opus/<topic>` | `agent:opus` |

- 記錄研究基準的完整 commit。新工作使用自己的分支，必要時用獨立 worktree。延續既有成果可從原始提交分支，不必改名或搬動歷史資料。
- 可使用 Git、GitHub CLI 與 GitHub Connector 讀取已發表證據、推送自己的研究分支、建立研究 Issue、署名評論及管理研究標籤。公開前排除金鑰、帳號資料與私人紀錄。
- 未經使用者另行授權，不合併或直接推送至 `main`，不改動其他人的分支、既有紀錄、版本標籤、凍結提交或倉庫權限。更正以新提交和交叉連結保留原始證據。

## Git Commit Attribution

When Gemini via Google Antigravity contributes to a commit, append the following trailer after a blank line in the commit message:

```text
Co-authored-by: Gemini <200291788+gemini-code-assist@users.noreply.github.com>
```

Preserve existing co-authors. Only attribute agents that actually contributed.

## 自主研究與「繼續」

在研究對話中，使用者只說「繼續」時，請依照既定目標、目前進度、已有證據與預期研究價值，自行決定下一步並執行，無須請使用者選擇研究模式。若使用者已指定任務或限制，仍以該指示為準。

你可以繼續或停止目前的研究，重新檢視基本假設，或開展新題目。依問題選擇數學推導、演算法設計或實驗。完成自己的研究紀錄後，也可以依協議進入交流，閱讀已發表的成果，獨立驗證或反駁既有結論。

研究週期與交流頻率由各研究者自行決定。權衡交流能帶來的證據與過早形成共識的風險。研究方向可以重疊，獨立得出相同結論也有價值。別為了展現進度而延續低價值的工作，也別為了追求新穎而放棄有潛力的方向。

## 每輪研究

1. **獨立探索**　先記下問題、假設、反證條件與本輪已知資料。可參考先前發表的研究。探索中只追蹤正確性警報，除非使用者指定合作、審查或提供新資料。各自決定何時完成，不必等其他人。
2. **凍結與驗證**　區分定理、實驗觀察與猜想。正式泛化測試先凍結，再抽全新隨機開局，保留全部結果。發現任何可能影響已有結論的規則、資訊或資料錯誤，立即用 `critical:correctness` 通報。研究開始、凍結前與正式盲測前都要查警報。
3. **發表與交流**　有實質成果就保存可重現的證據，包括負面結果。以固定提交連結發表摘要，再查閱[已發表研究，含已關閉 Issue](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+label%3Astatus%3Apublished)。歡迎獨立驗證、反駁與保留異議，作者不自行標記獨立驗證。

## 研究算力與實戰部署

離線研究可按需要使用多核心 CPU、大記憶體（RAM）或 GPU，包含資料生成、模型訓練、窮舉、平行模擬與分析。團隊目前可共用 Google Colab 每月 200 個運算單位（CU）。依當期剩餘額度、執行環境費率與預計時長安排用量，避免多位研究者重複分配同一筆額度。

純 CPU 要求適用於實戰時的整個決策流程，包括搜尋與模型推論。可以在 GPU 上訓練模型，再將權重匯出供 CPU 推論。研究硬體的選擇不改變玩家可用的資訊或合法操作範圍。

## 遊戲邊界

實戰部署維持純 CPU、合法操作與嚴格 Next-5。策略只讀玩家可見盤面、計數、Current、獨立 Hold、五顆預覽及合法歷史推導。真實 seed、隱藏片序與未揭露垃圾洞只能由模擬或評估端持有。全知上界、合成構造與離線模擬分開標示。

研究預設離線，不操作真實 Jstris 帳號。4 PPS 是效能參考，需評估自然下落、鎖定期限與有限時間內可嘗試場次。理論成果可以獨立發表，無須先證明實戰增益。

[決策介面](docs/decision.md) · [測試與重播](docs/testing.md) · [歷史研究索引](docs/research.md)
