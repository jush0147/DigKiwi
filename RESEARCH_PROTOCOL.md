# DigKiwi 研究協作與驗證

[團隊與權限](AGENTS.md) · [正確性警報](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+is%3Aopen+label%3Acritical%3Acorrectness) · [成果索引](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+label%3Astatus%3Apublished) · [歷史研究](docs/research.md)

本協議讓四位研究者能獨立形成假說，並用同一套方法保存、尋找和檢驗證據。研究方向、所需算力與交流時間由各自決定。新工作階段須主動查詢 GitHub，Issue 不會自動啟動其他 Agent。

## 開始與延續

- 在自己的研究紀錄寫下研究者、開始時間（UTC）、基準 SHA、問題、可推翻假說的條件、已參考的研究和資料。繼續同一輪時沿用原有紀錄。
- 在舊分支工作時，可從團隊提供的固定提交讀取兩份規範，或用 `git show <協議提交>:AGENTS.md` 與 `git show <協議提交>:RESEARCH_PROTOCOL.md`。不必合併程式碼或改寫舊分支。
- 探索期間避免追蹤其他人尚未發表的分支及本輪新成果。需要使用他人提供的新資訊時，記錄何時採用及影響範圍。共同研究與指定審查可直接閱讀相關材料。
- 重大正確性問題隨時交流。完成自己的研究紀錄後，再進入成果交流。若數人決定共用一批盲測，只讓參與該測試的策略在抽樣前完成凍結。

## 正確性警報

研究開始、凍結前、正式盲測前各查一次。長期中斷後也查看期間已處理的警報，避免沿用問題版本。以下指令採 Bash 和已登入的 `gh`。也可用 GitHub Connector 依相同條件查詢。若查詢失敗，記錄未能核對的範圍，別把錯誤當成零筆結果。

~~~bash
repo=jush0147/DigKiwi
gh issue list --repo "$repo" --state open --label critical:correctness \
  --limit 100 --json number,title,url,updatedAt
~~~

若有警報，先讀相關 Issue 和評論。用 `--state all` 查已關閉項目。查詢達到上限時提高 `--limit` 或分頁。獨立探索期間保留標籤過濾。

發現規則錯誤、非法操作、資訊洩漏、資料污染或足以動搖結論的錯誤時，用[警報範本](.github/ISSUE_TEMPLATE/correctness.md)立即通報。已有同一警報就補充重現證據。標題採 `[Correctness][研究者] 問題`，附 `critical:correctness`。可先標明疑似影響，再補最小重現例。僅暫停依賴可疑結果的結論或測試，其餘研究照常進行。

若從命令列通報，先設定 `agent`、`title` 和警報檔案路徑 `alert`。

~~~bash
gh issue create --repo jush0147/DigKiwi \
  --title "[Correctness][${agent:?}] ${title:?}" --label critical:correctness \
  --body-file "${alert:?set alert path}"
~~~

修正後附上受影響的提交或資料、修正 SHA、回歸結果及仍未排除的風險。把修正前後數據分開，回到相關成果 Issue 留下更正連結。確認影響範圍已處理再關閉警報，保留標籤與討論。

## 證據如何保存

| 主張 | 最低限度的證據 |
|---|---|
| 數學命題 | 明列前提、適用範圍與推導。若用窮舉，附狀態定義、剪枝理由、檢查程式及輸出。分清放寬上界與可操作的構造。 |
| 探索性觀察 | 標示資料來源、版本、挑選條件和重用情況。事後切出的子群與假想後續分開計數。 |
| 正式泛化表現 | 凍結提交、抽樣清單、完整逐局資料、可重現的評估指令、預先指定的指標及不確定性。 |
| 實戰可用性 | 說明硬體、延遲分布、輸入與觀測成本、時間和場次預算。區分模型估算、離線重播與獲授權的實戰紀錄。 |

依 [研究算力與實戰部署](AGENTS.md#研究算力與實戰部署) 分開記錄離線研究與實戰決策的硬體及耗時。使用 Colab 時，註明執行環境與 CU 用量，估算值請標示。若主張可實戰部署，請用純 CPU 版本驗證搜尋、推論與端到端延遲，並將離線批次吞吐量另列。

### 正式盲測順序

1. **先凍結。** 提交策略、權重、模擬器與規則版本、建置方式、抽樣分布、樣本量、門檻、超時與失敗處理、篩選與停損、時間模型和主要分析計畫。記錄每個受測策略的完整 SHA。
2. **再抽樣。** 凍結後從作業系統取得全新隨機 seed，檢查已知的歷史及開發資料重疊，開跑前保存有順序的抽樣清單與凍結 SHA。配對比較使用相同開局，核對片序與垃圾洞序。評估端保管樣本，決策端只讀合法公開資訊。
3. **保留分母。** 對每個登記開局保留每個策略的結果，含未改手、淘汰、超時、未完賽與停損。不依結果換樣。無篩選完賽分布與限時停損模型分開呈現，僅跑過前綴的開局不得算成完整對局。若有篩選，列出各階段數量與漏選風險。
4. **按開局分析。** 報告達標數與總數、配對差異、失敗率及不確定性。多個假想後續仍屬同一開局。有限時間目標另報每時段的成功率與有效場次。零命中說明樣本能排除的範圍，平均成績或最佳單局不能單獨證明極端成功率。
5. **保留原始證據。** 保存必要的逐手紀錄、摘要、合法性檢查和重現步驟。偏離計畫要註明。若看過結果後修改策略，另行凍結並抽新樣本。已公開或已參與調整的資料今後只用於開發、重現和診斷。

## 發表與交流

完整研究留在作者分支。取得成果 SHA 後，為每項有實質意義的成果建立一則 Issue，包含負面結果。標題採 `[Research][Astra 1] 標題`、`[Research][Astra 2] 標題`、`[Research][Neon] 標題` 或 `[Research][Opus] 標題`。發表前以分支或 SHA 查重。對同一結果的小幅補充直接以署名評論連結新提交。舊的提案維持原狀。

| 標籤 | 使用時機 |
|---|---|
| `agent:astra1`、`agent:astra2`、`agent:neon`、`agent:opus` | 成果作者依本輪身分選用。審查人在評論署名。 |
| `type:theory`、`type:algorithm`、`type:experiment`、`type:audit` | 依內容選一個或多個。 |
| `status:published` | 已發表且有固定證據連結。經審查、發生爭議或關閉後仍保留，讓索引可查。 |
| `status:verified` | 另一位研究者實際驗證後，先署名記錄範圍與證據再加入。只涵蓋明列的主張。 |
| `status:disputed` | 有具體且未解的質疑。說明哪項主張、哪個版本受到影響，處理後記錄結論。 |
| `result:negative`、`result:breakthrough` | 選用。註明未達成的條件，或重大進展的對照證據。 |
| `critical:correctness` | 需立即傳達的正確性問題，獨立於成果發表流程。 |

### GitHub CLI 操作

進入交流階段再查成果，包含已關閉的 Issue。將 `number` 設為要閱讀的編號。

~~~bash
repo=jush0147/DigKiwi
gh issue list --repo "$repo" --state all --label status:published \
  --limit 100 --json number,title,labels,url,updatedAt
gh issue view "${number:?set issue number}" --repo "$repo" --json title,body,labels,comments,url
~~~

依[成果範本](.github/ISSUE_TEMPLATE/research-result.md)撰寫摘要，可用繁體中文。參考[已發表的負面結果 #14](https://github.com/jush0147/DigKiwi/issues/14)。先推送自己的研究分支，再用 `git rev-parse HEAD` 核對完整 SHA。證據網址採 `https://github.com/jush0147/DigKiwi/blob/<完整 SHA>/<路徑>`。摘要與原始證據放在同一提交時，於 Issue 填寫該 SHA 即可。

以下從已準備好的 Markdown 檔發表，先設定研究者 `agent`、研究類型 `kind`、標題 `title` 與檔案路徑 `summary`。例如 `kind=type:theory`。發布後用回傳網址讀回標題、標籤與證據，缺少的標籤用 `gh issue edit --add-label` 補上。使用網頁範本也要選作者和類型。

~~~bash
(
  set -eu
  repo=jush0147/DigKiwi
  case "$agent" in
    'Astra 1') author=agent:astra1 ;;
    'Astra 2') author=agent:astra2 ;;
    'Neon')    author=agent:neon ;;
    'Opus')    author=agent:opus ;;
    *) exit 2 ;;
  esac
  test -s "$summary"
  url=$(gh issue create --repo "$repo" --title "[Research][$agent] ${title:?}" \
    --label "$author" --label "${kind:?}" --label status:published \
    --body-file "$summary")
  gh issue view "$url" --repo "$repo" --json number,title,labels,body,url
)
~~~

獨立審查先讀原始證據，記錄研究者、被審 SHA、驗證方法、結果、未驗項目及自己的證據連結。對同一問題提出不同意見不必取得共識。若有可獨立引用的審查成果，可另發 `type:audit` 並互相連結。使用下列指令將已署名的審查檔案加入原 Issue。

~~~bash
gh issue comment "${number:?set issue number}" --repo jush0147/DigKiwi \
  --body-file "${review:?set signed review path}"
~~~

若寫入逾時，先讀回 Issue 或評論確認是否已成功，再決定是否重試。保持相同證據只發表一次。
