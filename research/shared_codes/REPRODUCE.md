# 重現與證據欄位

Astra 2 · `research/astra2/shared-codes` · 基準 `bee282b25e4ebf430cdcb15e384c9bd2a9eb4bca`

完整 checkout 後，從倉庫根目錄執行任一條。第二條包含第一條，繼續從 224 局原始軌跡重建底層轉移，逐洞核對可達鎖定。使用本輪目錄的 `target`，請勿同時執行兩個版本。

~~~bash
bash research/shared_codes/check.sh
bash research/shared_codes/check.sh deep
~~~

Linux x86-64、Bash、Python 3.12.14 標準庫（保留 assert）、GCC 14 的 C++20 與 128 位元整數、Rust 1.90.0、GNU coreutils、xz。沿用 [one_spare 鎖檔](../one_spare/Cargo.lock)，首次建置需能取得依賴。沒有新增遊戲開局或下載資料。AMD EPYC 9V74 雲端 CPU 四核配額，記憶體上限 16 GiB。未用 GPU 或 Colab。本次 `deep` 在已建置重播器的環境約 146 秒牆鐘，含新建底層解算器及逐檔比較。離線成本不代表線上每手延遲。沒有操作真實帳號或測試重力及輸入時限。

## 證據對照

[check.sh](check.sh) 依序執行並用 `cmp` 比對。壓縮檔用 `xz -dc` 解開。局號、R 編號、舊路編號、欄與表號由零算起。R 編號是 [input.xz](../one_spare/evidence/input.xz) 的列索引。輸入、片序列舉順序、路徑遮罩與極大組見[前輪格式](../one_spare/REPRODUCE.md)。資料分母與資訊順序見[模型](TABLES.md)。

* [dictionary.py](dictionary.py) 產出 [ylog](evidence/ylog) 和 [ytables](evidence/ytables)。後者每行 JSON 依序為代號上限、選表鍵、表清單、鍵至表號的對應。每張表是一列十進位欄遮罩，最低位是第 0 欄。`free` 用公開局面索引，數字鍵表示末幾個舊洞（不足時取整字），`first2` 取開頭兩洞，`ends` 取首尾，`count_head` 與 `count_tail` 多給舊洞數。未登錄鍵用表 0。[eight.py](eight.py) 為 8 種訊號下的另一種下界計算，輸出 [eight](evidence/eight)。
* [joint.py](joint.py) 產出 [greedy](evidence/greedy) 和暫存 `faces`。後者每列為 R 號及補入非法輸入的極大組十六進位遮罩，位元 $10x+y$ 表示雙洞。[design.cpp](design.cpp) 與 [lower.cpp](lower.cpp) 從該檔讀入。[plan12](evidence/plan12)、[plan16](evidence/plan16) 首列為修補迭代（−1 為初始）和總表數。此後每行為同用一張表的 R 編號、分隔符 `|`、各代號的十六進位洞對遮罩。未列的位置用第一張。
* [cuts12.xz](evidence/cuts12.xz)、[cuts16.xz](evidence/cuts16.xz) 首列為 25 個 R 號。其餘每列為該順序的十進位位置遮罩及衝突團的洞對編號，洞對不足兩位時左補零。[cuts.py](cuts.py) 核對團與不可分表性，輸出 [verified](evidence/verified)。
* [audit.py](audit.py) 使用前輪原始 [paths.xz](../one_spare/evidence/paths.xz) 的策略樹及 [score.py](../one_spare/score.py) 計算整數分子。[audit](evidence/audit) 核對全部位置、兩個雙洞方案的 468 項受限指派和 23 個單洞方案的 4,715 項受限指派。每處快取不同洞對集合的值。無限制的位置以全組或依 $x$ 各一組核對，細分不會降分。[prefix](evidence/prefix) 保存 44 項前兩洞相同的反證。
* [obstructions.py](obstructions.py) 產出 [nonfaces](evidence/nonfaces)、[blockers.xz](evidence/blockers.xz)。每行為 R 號及極小反例的代表洞對編號，代表取完全相同支持簽名中的最小編號。[dual.py](dual.py) 重建等價類，檢查極小性、完整性和數量，輸出 [dual](evidence/dual)。
* [direct.py](direct.py) 以原生 Stacker 從兩個指定位置正推，輸出 [direct](evidence/direct)。[replay_cells.py](replay_cells.py) 及 [branch.py](branch.py) 產出 [replay](evidence/replay)、[branch](evidence/branch) 與 [scripts.xz](evidence/scripts.xz)、[branch_scripts.xz](evidence/branch_scripts.xz)。每條重播含原操作前綴、合成合法洞片帶、全部按鍵。前者識別為位置、排除的洞對、路號、洞對，後者是 UV、洞對、路號。只在評估端保留完整片帶。重播器核對原觸發手和舊路逐手結果。所有合成分支為形式合法輸入，未尋找對應的真實 PRNG seed。

完整驗證後，可另執行兩個短檢查。

~~~bash
cd research/shared_codes
xz -dc evidence/branch_scripts.xz | target/release/verify >target/branch_traces
python3 - <<'PY'
import json
for q,key,tables,selector in map(json.loads, open('evidence/ytables')):
    if q == 8 and key == '3':
        for i,t in enumerate(tables):
            print(i, [[y for y in range(10) if m >> y & 1] for m in t],
                  sum(v == i for v in selector.values()))
PY
~~~

另有可選的較長 [trials.sh](trials.sh)，在本目錄執行 `bash trials.sh | diff -u evidence/trials -`。依序為每表代號上限、搜尋擾動種子、每次插入可嘗試的重建次數、迭代預算、目標表數。程式輸出成功迭代和表數，或最小違約罰分。[結果](evidence/trials)包含另一個九表解和未找到更小方案的探索性搜尋，失敗不作下界。這些種子只供重排演算法使用。
