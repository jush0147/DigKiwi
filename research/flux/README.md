# Flux 在未見過的隨機 seed 用 159 顆挖完 100 行

[English](../../README.md) · 繁體中文

在新分支 `research/kiwi-next5-flux` 上，固定同一套純 CPU、Current + Hold + Next-5 策略。指定 Runner 對 **`15818451016100473251`** 回報了以下終點。

```json
{"cleared":100,"cpu_us":1047549,"pieces":159,"status":"finish"}
```

這是一次大規模隨機抽樣中找到的罕見成功。單局從零開始即可獨立重現，過程不需要篩選器、歷史紀錄或 seed 對照表。一般隨機開局仍很難達標。

## 最小重現

在儲存庫根目錄執行。用 Linux x86-64、Rust 1.100.1 和鎖定的依賴重現了本次結果。其他編譯器版本可能改變同分候選的非穩定排序。

```sh
cargo build --locked --release -p blockfish --features flux --bin digkiwi-hunt
target/release/digkiwi-hunt 15818451016100473251 uniform 161 on margin | tail -1
```

`flux` 是新搜尋器的編譯開關，預設關閉。Runner 仍以原始程式寫死的 `bc4-h10-b36-m-v1` 標頭輸出。辨識策略時請看建置選項和每手 `profile.stages` 的 `flux` 標記。這一局 159 手全都有該標記。用其他 seed 時只需換掉數字，保留其餘四個引數。

[原始完整輸出](evidence/15818451016100473251.jsonl.gz) · [逐手可見資訊和按鍵](evidence/159.tsv) · [方法與限制](METHOD.md) · [測試前計畫](PLAN.md) · [抽樣紀錄](evidence/draw.json) · [當批報告](evidence/0906.json) · [全部原始證據](evidence/study.zip)

## 樣本與分母

| 測試 | 隨機抽樣 | 前綴篩選放棄 | 指定 Runner 執行 | excluded | 161 顆內完賽 |
|---|---:|---:|---:|---:|---:|
| 無條件盲測 | 64 | 0 | 64 | 64 | 0 |
| 大批隨機挑戰 | 33,554,432 | 33,554,187 | 245 | 244 | 1 |

* 兩組共 33,554,496 個 seed，以無號 64 位元整數排序核對，沒有重複。跑到事前設定的 1,024 批上限。正式測試的子程序合計約 24,279 CPU 秒，各批牆鐘時間相加約 7,800 秒。成功局的 1.048 CPU 秒只計指定 Runner 單局。
* 大批挑戰的每個 seed 都從開局交給同一個 AI，依當時公開的狀態和搜尋分數提早放棄。最後一關在已鎖 112 顆時。通過者一律以新程序交給指定 Runner 從頭重跑。篩選器不改動落點，也沒有用實際未來挑動作。
* `excluded` 是原 Runner 已證明非 O 方塊供應量的上界不足。篩選放棄只有運算成本上的意義，仍可能錯失達標局。只有第一組可以直接看作固定樣本量的無條件測試。不能把 1/245 當成一般隨機開局的成功率。這一例也無法證明普遍優於 BC-4 或能穩定達標。

### 補測一般隨機局

指定 Runner 在能確定無法達標時就會停下，無法得知最終顆數。正式試驗結束後，另以同一個凍結執行檔的 `uniform full on margin` 模式，把最初無條件抽樣的 64 個 seed 全部跑到結束。每局都核對了與正式測試重疊的盤面和決策。這組補測不計入 161 顆挑戰。

64 局都完成 100 行，最少 177 顆、中位數 190.5 顆、平均 191.47 顆、最多 211 顆。[逐局資料](evidence/typical.csv) 含不計最後 HD 的按鍵序列雜湊。可用 `python3 -B research/flux/typical.py target/release/digkiwi-hunt` 重算，CPU 計時會隨機器與負載改變。

## 策略與這一局

Flux 將垃圾行上方六行壓成一個 64 位元整數，並行計算落點。搜尋從合成局面訓練的 4,096 項整數估值表取得分數。中後盤讓候選共用依公開袋資訊抽樣的假想後續，接近終點時擴大搜尋，實際只提交這手在原盤面找到的合法按鍵。下一手看到新預覽才重算。

Runner 核對的六顆是 Current 加 Next-5。Hold 獨立儲存，非空時總共七顆，開局空 Hold 時六顆。若袋中只剩一種，能從已揭露片序確定袋尾。策略沒有存取遊戲 seed、隱藏亂數狀態或真正的後續出塊與垃圾洞。第 0 手先決定 Hold 並放 S，交換後新揭露的兩個預覽在第 1 手才進入搜尋。

| 已鎖顆數 | 0 | 20 | 40 | 60 | 80 | 100 | 112 | 120 | 140 | 150 | 151 | 159 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 已挖行數 | 0 | 13 | 25 | 37 | 49 | 61 | 70 | 74 | 86 | 92 | 92 | 100 |

最後 8 顆連挖 8 行。已鎖 153 顆時，已知片序內就找到六手完賽路徑。全局使用 Hold 73 次，搜尋記錄 28,448,548 個節點。按鍵表的 turn、欄位和列位從 0 起算，turn 表示手前已鎖的顆數。表內補上原 Runner 每手隱含的 HD。

## 可核對的時間順序

1. 以 `research/astra-codex-local-experts` 的 [7945702](https://github.com/jush0147/DigKiwi/commit/7945702d43f4b29890558455e2d4617ab03c709b) 為基準。原始 `hunt.rs`、`formal.rs`、`block-stacker` 及 `spatial_bc4.txt` 未改動。
2. [cc6652db](https://github.com/jush0147/DigKiwi/commit/cc6652dbc51ea374374bb30bbc9d1627b48ea4e4) 在 2026-12-16 02:19:02 UTC 凍結策略、模型、抽樣和篩選門檻。後續只增加研究資料、文件和離線驗證工具。
3. `run.py` 在 02:19:08 UTC 向作業系統索取 256 位元亂數，記錄在 draw.json。以 SHAKE256 和不同批號、分組序號產生獨立位元流。每八位元組以小端整數讀取。成功 seed 位於批號 906、分組 3、組內索引 3,119，均從 0 計數，即大批抽樣的第 29,715,504 個。獨立重跑這一組 8,192 個開局，分關計數、雜湊及通過名單一致。

## 複驗

在分支最新版的根目錄執行。Python 需 3.10 以上，請保留斷言。只核對完整抽樣報告和所有 Runner 軌跡時，第一行即可。第二組指令會再次跑成功組的篩選、從頭重新決策並執行原 Runner 的 audit。

```sh
python3 -B research/flux/verify.py research/flux/evidence/study.zip

export RUSTFLAGS="-C target-cpu=native"
cargo build --release --locked -p blockfish --features flux --bin digkiwi-hunt --example flux_screen
python3 -B research/flux/verify.py research/flux/evidence/study.zip target/release/examples/flux_screen
python3 -B research/flux/recheck.py research/flux/evidence target/release/digkiwi-hunt 15818451016100473251
J1_DIR="$PWD/research/astra_joint/data" cargo test --release --locked -p blockfish --features flux --lib --bin digkiwi-hunt -- --include-ignored
```

* study.zip 保存 1,335 個原始檔案，含抽樣紀錄、盲測、1,024 個批次及 309 個逐局 gzip。另附的成功局、抽樣紀錄與第 906 批檔案是封存檔內的相同副本。整包 SHA-256 為 `be7ba2d5e764e61565506a9229c1fefbcf3a685e38735409b9c381bd354983d5`。
* `verify.py` 重建所有分組的輸入、核對各組 SHA-256 及晚期名單與 Runner 的對應。它取用已記錄的新預覽與補行，以 Python 逐鍵獨立驗證 43,504 手的移動、旋轉、Hold、盤面、袋遮罩、消行、補行和結局。也用完整 Runner 記錄重算每個入選者的全部進度門檻。沒有再次計算其餘數千萬個被放棄局面的分數。
* `recheck.py` 會重新跑指定 Runner，比對除計時外的所有輸出欄位。內建 audit 另外重播全程並在指定檢查點重搜。從凍結版原始碼乾淨編譯時，原機器設定下兩個二進位檔的雜湊均與 draw.json 相同。另外在不指定 `target-cpu=native` 的乾淨建置上重跑了全部 309 局，除計時外全部欄位一致。79 個函式庫測試、3 個 Runner 測試全數通過。
* `python3 -B research/flux/retrain.py /tmp/retrained-flux.txt` 在暫存目錄從合成資料重新生成權重，輸出檔須尚不存在。原機重訓與部署檔逐位元相同，SHA-256 為 `df0ebc5053ce65c6a0d216d006d0b716f8a058d69087ec3cb98ecba3ebdd7776`。

### 重跑抽樣流程

`run.py` 會綁定當時的 Git HEAD 和兩個執行檔雜湊。若要完全重播同一串抽樣，從上述凍結 commit 建立獨立工作目錄，以相同工具鏈與 CPU 建置兩個執行檔，把原始 draw.json 單獨複製到空輸出目錄，再從該工作目錄執行以下指令。若要全新隨機抽樣，保持輸出目錄為空即可。這是完整的大規模計算。

```sh
python3 -B research/flux/run.py /tmp/new-flux-study target/release
```
