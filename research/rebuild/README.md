# BC4 手工電路實驗

**57 組新權重都沒有通過 161 顆門檻。** 入選版本 `merge` 在完整局用 **172 顆**挖完 100 行。指定命令鎖定 138 顆後挖完 79 行，剩餘 21 行超過可用非 O 上限 20，回傳 `excluded`。另跑 full 才能量到完賽顆數。到第 161 顆已挖 93 行，跟上一輪 contours-0.80 第一次按鍵不同是在第 146 顆。

[全部正式結果](results.csv) · [指定 161 命令](161.jsonl.gz) · [完整局](full.jsonl.gz) · [回放與抽樣重搜](audit.jsonl.gz)

## 方塊預算

指定規則下，垃圾行每行單洞，相鄰洞不重複，一顆最多挖一行，O 無法挖行。161 顆中最多 61 顆可以沒有挖行。前 23 袋共含 23 顆 O，最多一顆能留在 Hold。因此最多只有 39 次非 O 落子可以不挖行。這是必要條件，還須考慮落點是否可達、堆疊與待補的洞。

上一輪 172 顆模型有 25 顆 O、47 顆沒挖行的非 O，其中 J 占 13 顆。這次優先處理三個問題。

- 前兩個洞的覆蓋有多少可以一次消除。以稠密特徵 45 計算擋住第一洞的各排還缺幾格，再用 46 減 45 計算第二洞額外需要的空格。同一排擋住兩洞時只計一次。除以四只提供估計，一顆方塊未必填得進去。
- 手上與供應遮罩裡的形狀能否分配給兩洞。利用左右高度測試局部輪廓，若兩洞都只有同一個形狀且供應只有一份，就加上成本。遮罩只表示形狀是否出現，實際旋轉、移動與消行交給 Runner。這個估計無法保證第一步後的第二洞仍保持原形。
- 打開第一洞後能否接著挖下一行。把遮擋、換手、缺 I 和 O 無乾淨落點等條件組合成 ReLU6 電路。依搜尋中盤面的剩餘行數決定是否啟用，沒有讀取 seed、真實未揭露的形狀、未出現的洞位或回放按鍵。

## 實驗設計

| 系列 | 正式組數 | 最快版本 | 完成顆數 |
|---|---:|---|---:|
| rebuild | 16 | rebuild1 | 177 |
| balance | 12 | balance7 | 173 |
| fixed | 4 | lanes | 178 |
| pressure | 10 | danger、supply | 172 |
| packing | 12 | packing3、packing7、packing2、packing1 | 172 |
| compact | 2 | ablate、merge | 172 |
| closing | 1 | drill | 172 |

48 組透過 GitHub Actions 執行，9 組在本機執行。共 9 組以 172 顆同列最佳。全程使用純 CPU、Current、Hold、Next-5 及其他公開資訊。

所有新電路均以手寫公式產生，沒有權重訓練、梯度更新或擬合棋譜。第一批從全零矩陣開始，連正規化、線性項、輸出層都重建，僅沿用 V5 輸入介面與 Runner 的激活函數。其餘實驗用舊模型作對照，替換可辨識的功能。以下為各批重建程式與 GitHub Actions。

- [rebuild](circuit.py) · [16 組](https://github.com/jush0147/DigKiwi/actions/runs/49426738366)。比較開洞成本、表面、供應與挖行速度四種估值。最快的 rebuild1 只有 263 個非零 MLP 參數，177 顆完成。
- [balance](balance.py) · [12 組](https://github.com/jush0147/DigKiwi/actions/runs/49427082397)。沿用前輪影響較大的 31 個第一層單元，再加入形狀和局部覆蓋檢查。各段的第二層輸出以 3 為中性，扣除 0.75 的固定輸出，避免把切換本身當成獎勵。
- [fixed](matching.py) 的四組在整局都使用兩洞配對判斷。`landings` 完全替換 MLP，僅沿用前輪線性項和正規化。其餘三組保留部分非線性路徑。局部配對測試覆蓋 114,688 組輪廓、手牌與遮罩。
- [pressure](pressure.py) · [8 組](https://github.com/jush0147/DigKiwi/actions/runs/49428293419)。固定下界，剩 62 行以內才啟用新的成本項。另有 supply 和 danger 兩個本機版本，僅在剩 14 行以內的估值盤面啟用。
- [packing](packing.py) · [12 組](https://github.com/jush0147/DigKiwi/actions/runs/49464147392)。估計第一洞與第二洞共用的消行工作，比較重疊、架空和填補成本。保留原有負輸出係數，使用六個正向成本單元。
- [compact](compact.py) 的 merge 與 ablate 會直接改變檔案中的兩層寬度。前者合併兩個連續且相同的判斷，後者另移除舊探針觀察中沒有啟動的第二層單元。仍保留一個零輸入、零偏差的負讀出單元，維持 Runner 所使用的搜尋下界。這個單元不改變預測分數。
- [closing](closing.py) 另設八種尾局策略，分別在剩 12 行與 22 行內啟用。開發篩選時重播前段按鍵，這 16 次篩選不計入正式組數。另將 drill 用正式 Runner 從頭驗證一次，這一組計入表格。

## 入選版本

入選的是 supply 的規則合併版。保留上一輪的線性項與正規化，重建洞口與形狀供應判斷。當估值盤面剩 14 行以內，若兩洞都開著卻只能用 I 乾淨挖行，或有狹窄洞口缺 I，就會計入成本。手牌或供應遮罩有 I 可抵銷部分成本。大量積木與多重空洞會加重成本，手牌能乾淨挖行或有可消的堆疊行可抵銷。這個電路將 supply 兩段相同的規則合成一個輸出單元，再刪掉用不到的輸入。

與 supply 比較，兩者在 Rust 的完整局中每手按鍵、候選分數與節點數都一致。相同完賽顆數下，選擇已經過逐手等價檢查的精簡版。

檔案指定 53 × 23 個隱藏單元，MLP 有 25,911 個參數，其中 23,778 個非零。原版 64 × 32 共有 31,873 個 MLP 參數。模型 SHA-256 為 `1f38cd7038c172f4b462edc8f3f5a7999bf114d528a9ab2af279b82b27c672ae`。

| 模型 | 10 行 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M5005 | 16 | 30 | 54 | 73 | 91 | 109 | 131 | 150 | 166 | 181 |
| contours-0.80 | 18 | 34 | 54 | 70 | 85 | 103 | 121 | 140 | 156 | 172 |
| lanes | 16 | 30 | 51 | 72 | 88 | 106 | 129 | 146 | 161 | 178 |
| merge | 18 | 34 | 54 | 70 | 85 | 103 | 121 | 140 | 155 | 172 |

drill 在第 129 顆就與上一輪分歧，指定測試到第 140 顆挖完 80 行後被排除，還有 20 行，非 O 上限為 19。完整局在第 161 顆時挖完 92 行，最後同樣用了 172 顆。提早改走另一條路延後了淘汰時間，卻未能縮短完賽顆數。

## 如何解讀結果

所有候選都使用相同開發 seed 1234567，包括電路挑選與最終驗證。結果只代表這個本機模擬案例，無法推論其他 seed 或 Jstris 官方排名。

[開發工具](trials.py) 每個階段比較四個事先定義的電路，使用到達檢查點的顆數與公開盤面負擔選擇，最後一段比較完賽顆數。這是單一 seed 上的模型選擇，可能過度適配。開發用獨立範例會重播部分開局，避免反覆計算。正式成績全部用固定權重重新編譯原版 digkiwi-hunt，從空白開局獨立跑 161 與 full，從未把分段結果相加。

第一批有 8 組開發續跑與正式按鍵不一致。以 rebuild5 為例，續跑 180 顆，正式 190 顆。只把首段模型的最終讀出換成完整讀出，就能在第一手重現完整模型的選擇。原因之一是 [prepare_fast](https://github.com/jush0147/DigKiwi/blob/7945702d43f4b29890558455e2d4617ab03c709b/blockfish-engine/src/ai/spatial_val.rs#L1313-L1337) 會用所有負讀出計算殘差下界，影響候選剪枝。相同分數的節點在[不穩定排序](https://github.com/jush0147/DigKiwi/blob/7945702d43f4b29890558455e2d4617ab03c709b/blockfish-engine/src/ai/beam.rs#L5055-L5079)後可能保留不同盤面。後續各批固定同組不同階段的輸出界。其餘三批 Actions 的篩選與正式按鍵一致。

results.csv 的 locks、dug、remaining、upper 來自指定上限的早停紀錄。L10 到 L100 表示獨立 full 測試挖完該行的累計落子數，at161 為第 161 顆後已挖行數。first_change 是跟上一輪 172 顆版第一次按鍵不同的落子編號，從 1 開始。screen_matches 比較開發續跑和正式完整局的公開盤面與按鍵。空白表示未做該項比較。artifact 是 GitHub Actions 產物編號。雜湊為解壓後的原始內容，重新執行時 CPU 耗時可不同。

## 重現

使用 Python 3.10 以上。重建模型只需要標準函式庫，電路測試另需要 NumPy。請從此分支根目錄執行。Runner 會核對編譯時嵌入的權重，替換權重後必須重編譯。

```bash
set -eu
python3 -B research/rebuild/verify.py
OPENBLAS_NUM_THREADS=1 python3 -B research/rebuild/check_circuits.py
git fetch origin research/astra-codex-local-experts
runner="$(mktemp -d)"
git worktree add --detach "$runner" 7945702d43f4b29890558455e2d4617ab03c709b
python3 -B research/rebuild/export_model.py merge "$runner/models/spatial_bc4.txt"
cmp models/spatial_bc4.txt "$runner/models/spatial_bc4.txt"
(
  cd "$runner"
  export RUSTFLAGS='-C target-cpu=x86-64-v3'
  cargo build --locked --release -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt
  bin=target/release/digkiwi-hunt
  "$bin" 1234567 uniform 161 on margin > capped.jsonl
  "$bin" 1234567 uniform full on margin > full.jsonl
  "$bin" 1234567 uniform audit on margin < full.jsonl > audit.jsonl
  tail -n 1 capped.jsonl
  tail -n 1 full.jsonl
  tail -n 1 audit.jsonl
)
```

把 export_model.py 的組名改為 CSV 中的 id 即可重建該組，測試其他組時略過 cmp。若已下載完整驗證包並解壓到目前目錄，可另執行以下檢查。replay.py 使用指定 Runner 的 analyze.py 和 replay_joint，逐手檢查預覽、Hold、袋相位、非 O 上限、評分與重播盤面。audit 另在 Runner 指定的回合重新搜尋。

```bash
python3 -B research/rebuild/verify.py logs
python3 -B research/rebuild/replay.py "$runner" logs
```
