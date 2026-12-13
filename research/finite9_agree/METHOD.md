# 資料、模型與合法性

[主方案](PLAN.md)在 4230e65 記錄，含樣本與 CPU 停止規則。到 6eb84b7 已凍結線性權重、介入門檻、搜尋與評量程式，再開始獨立來源對局。沒有依驗證結果選超參數或重訓 BC-4。

## 一個入口怎麼變成一個標籤

- S 是原 BC-4 screen，主寬 80、每根 16、根部 PIMC 4 世界 H8 B18。C 是 [覆蓋成本搜尋](../finite9_cover/REPORT.md) 的 all，已知主寬 256、每根最多 48，覆蓋分排序後取最多四個根，用四組模擬後續、寬 32 搜完或到達上限。兩者皆無專用殘局分支。
- 舊入口只用 [finite9_cross](../finite9_cross/REPORT.md) 最初 24 題，沒有把後來為三道精選題追加的發牌拿來訓練。新開發集另造 12 題。各來源從實際完整九列起步，開局與挖過至少 10、40 或 60 列後首次滿九列循環，後三種由共同 known80 造局。每個來源一個入口，保留普通堆疊、袋相位、Hold、Current 與預覽。
- 在兩套策略第一次不同的物理落點、片型或 Hold 選擇處，先固定兩個動作，再依當前觀測袋遮罩抽四個共同後續。每個動作分別交給 S 與 C 逐手重新規劃到原九列清完。保留共同前綴，沒有切段或重設盤面。未見發牌由模擬器管理，實際決策只用當前揭露。詳見[前輪交叉方法](../finite9_cross/METHOD.md)。
- 對每個續局策略各算四次平均的 C 動作顆數減 S 動作顆數，記為 dS、dC。兩值嚴格同號才收為標籤，目標 y = sign(dS) × min(|dS|, |dC|, 2)。負數支持改用 C，正數支持 S。其餘不當作 S 勝。另把四次拆成前二與後二，只作穩定性診斷。前後兩批都支持並非訓練收樣條件。

## 六個合法特徵

[特徵程式](../../blockfish-engine/examples/support/finite9_agree.rs)以同一公開盤面分別強制 S、C 的動作。每個候選單獨分配已知部分每層最多 48 個狀態，沒有兩手互搶 beam 名額。空 Hold 會多耗一顆佇列。已知搜尋只用六顆、Hold，以及七袋最後一顆可確定時的延伸，從提案算起五至七手。只有完整清空才提前結束。

|特徵|定義|
|---|---|
|landing|落地四格最低列減當前垃圾列數|
|dug|當手挖掉的垃圾列數|
|immediate_rank|落地消行後，以 C 的覆蓋評分計算全剩餘盤|
|visible_best|已知部分末層最佳覆蓋分|
|visible_top8|末層前八名覆蓋均分，不足時全取|
|sample_mean|由已知末層前 32 個狀態延伸八個假想後續的平均完成顆數|

已知部分若在第 n 手完成，末層兩個分數改為 100 × (n − 已知深度 − 1)，八次完成顆數均為 n。若耗盡，末層記 2700。八次後續由可見隊列、袋遮罩及另一固定常數生成，兩候選共用，不讀取實局、交叉標籤或選手 C 內部的四組發牌。各自用寬 32 繼續到清完，從提案算起第 26 手仍未找到完成路徑或耗盡時記 27。模擬世界可以各自選擇後續，因此平均值可能樂觀。找不到路徑不能用來證明無解。

## 訓練和測試

對每題取 C 特徵減 S 特徵。按各欄訓練集均方根正規化，不置中，分母最小 1e−9。最小化殘差平方和加 n/2 倍權重平方和，不設截距，n 為有標籤的來源數。儲存時把正規化折回權重。兩手對調則預測反號。留一來源的診斷也重新計算尺度。預測小於等於 −0.10 才選 C。這是一個外掛選擇器，係數衡量小樣本聯合關係，不能當作因果代價。

最終驗證將完整模型帶進[對局程式](../../blockfish-engine/examples/support/finite9_cross.rs)。每個新來源一局，四種政策分別在真實發牌下從同一完整入口走完。S、C 獨立執行。once 在第一個分歧依模型選一次，無論選哪一手都交回 S。repeat 每次分歧重新選擇，可能遇到訓練時未收錄的後續狀態。模型只用自身分支的新觀測，不用其他分支的得分或實際結局。相同動作沿用 S。分歧與否由片型、Hold 和四格決定。新來源不參與擬合，按來源成對重抽一萬次求百分位 95% 區間。

實局為純 CPU、模擬器 Jstris 180°。有限盤停止補行，另以相同按鍵同步投影至 9/3 持續盤核對落地、上蓋、消行、Hold 和後續。每手最多看 Current、Hold、Next-5 與公開牌袋歷史。空 Hold 預先承諾本手按鍵，揭露後立即更新袋，供下一手使用。不使用真實未來選動作。未經官方客戶端、PRNG、時序認證。快取只在每個來源內按政策與公開觀測共用。路線 CPU 按每手所需兩個提案或單策略加上評分搜尋估算，重用時仍計首次成本。程序 CPU 另計，含造局、快取與模擬。不是等算力比較，亦無完整 100L 成績主張。

## 追加拆解

看到開發集的方向命中數及驗證前 12 局後，在 e0e9772 預先固定追加比較。原始八次模擬均值不需要擬合。首次分歧使用此均值差和同門檻，隨後全交回 S。若選 S，整條路線和 S 完全相同。若選 C 且 once 也選 C，整條路線和 once 相同。其他情況重新跑同一題，核對原生兩臂按鍵及兩手特徵。分別記為 S、once、rerun，並未比較實局勝負後再挑路線。此比較只能判斷首次挑選的效果，沒有比較原始均值每手挑選的效果。所有事後分析只用來診斷，不修改模型。

## 重現

使用 Linux、Rust release、Python 3.12、NumPy 2.3.5、prlimit。從倉庫根目錄執行。

```sh
sha256sum -c research/finite9_agree/data/SHA256SUMS
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export OPENBLAS_NUM_THREADS=1
cargo build --locked --release -p blockfish --features block-stacker,research-profile --example full_cheese
cargo test --locked --release -p blockfish --features block-stacker,research-profile --lib --example full_cheese
cd research/finite9_agree
python3 test_agree.py
python3 assess.py | diff -u data/results.json -
python3 diagnose.py | diff -u data/diagnostics.json -
python3 raw.py | diff -u data/raw.json -
python3 verify.py
```

data/dev*.jsonl.gz 保存新開發交叉軌跡，舊資料引用 ../finite9_cross/data/batch*.jsonl.gz。train.json 保存實際訓練觀測、落點、六個特徵及兩套續局標籤，fit.json 保存模型與留出結果。test*.jsonl.gz 中 request 有種子、造局按鍵和權重，roll 為造局軌跡，game.arms 各臂 turns 依 id 查 decisions 中的盤面、落點、搜尋及實際成本。proposals 是兩個提案的編號，comparison 連至 comparisons 的成對特徵、模擬顆數、預測和採用決定。另有逐手空 Hold、實際按鍵、消行和補行投影量、出口盤面。raw*.json.gz 是追加需要實算的入口。

若要重新生成，使用獨立乾淨副本的空白 finite9_agree/data 目錄，保留前輪 finite9_cross/data。CPU 門檻依主機可能跑出不同批數。如只重訓既定樣本，保留原始 dev 檔單獨執行 train.py。時間、記憶體與壓縮檔雜湊會改變。

```sh
set -eo pipefail
python3 collect.py | tee data/dev_cpu.txt
python3 train.py
python3 evaluate.py | tee data/test_cpu.txt
python3 raw.py run | tee data/raw_cpu.txt
python3 assess.py >data/results.json
python3 diagnose.py >data/diagnostics.json
python3 raw.py >data/raw.json
python3 verify.py | tee data/verify.txt
```
