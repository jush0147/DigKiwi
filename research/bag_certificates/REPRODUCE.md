# 重現與資料字典

所有指令從成果提交的 `research/bag_certificates` 執行，Bash、Linux x86-64、Python 3.12.14 標準庫、rustc 1.90.0、Cargo、g++ 14.2。需能建置本倉庫的 blockfish 及 block-stacker 依賴，並取得各 Cargo.lock 鎖定的套件。`python3 make.py` 讀取倉庫內固定基準的 [blind_inc_srs.rs](../bound_frontier/probe/src/bin/blind_inc_srs.rs)，逐處檢查替換位置唯一，將產生的引擎放進 `target/`，保留原檔。請照下列次序建置具名執行檔，事後檢查的兩支程式另需產生各自的引擎。保留 Python assert。

## 96 局正式測試

四個版本與取樣分析計畫同在 `530e1cd0797e10e23d53717bb9305e2ad7d27423`，全部策略、模擬器、原權重及依賴均由該樹取得。抽樣清單提交 `05c766ebfc3f1190421ce7acfb6138d6d52837e7`。[draw.py](draw.py) 是抽樣當時的一次性程式，已有樣本時會拒絕重抽。重現一律讀 [seeds.txt](seeds.txt) 的原順序。註冊計畫見 [LOG.md](LOG.md)。

~~~bash
set -euo pipefail
mkdir -p target
python3 blind.py --score >target/score.txt
cmp trial.txt target/score.txt
python3 inspect_games.py >target/sample.txt
cmp sample.txt target/sample.txt
python3 blind.py --archive >target/from-archive.txt
# 另從登記開局生成所有真實動作與盤面，耗時較長
python3 blind.py >target/from-seeds.txt
~~~

`--score` 只用第一次的計時。另兩種模式都會重新測量時間，強制核對軌跡及 CSV 所有非計時欄位，輸出覆寫 `target/` 下的暫存。`--archive` 直接讀 [trial.xz](trial.xz)，完整生成則重新執行 `digkiwi-play --seed "$s" --strategy wide_v2 --trace --limit 320`。兩者都檢查同一局公開預覽和垃圾洞重疊、順序及袋。`inspect_games.py` 另用普通格變化核對兩個觀測間的消行數和補行，提取文中案例及延遲分位（排序後取第 ⌈np⌉ 項）。

- `trial.xz` 是依開局順序串接的 JSON Lines，每手含公開觀測與動作，刪除每手 wall_us。每局以帶 status 的評估摘要結束，seed 為十進位字串。禁止試算表轉浮點。評估程式讀取摘要，搜尋只收到當手觀測、設定的顆數目標和同局先前的快取。實際片序與洞序由模擬端持有。
- `trial.csv` 每局 × 目標 × 臂一列。`prod` 是 Combo 首停，`stop` 是加入證書後的首停，單位是已鎖數，該手尚未決策。若無停點就取軌跡長度。`order` 為同組執行順序。`calls,nodes,cpu_ns,peak_ns` 是該臂的查詢數、展開總數、證書執行緒 CPU 總奈秒與單次最大值。`saved_ns` 是區間 [stop, prod) 重算的原決策 CPU 總和。`target=0` 僅代表評估用實際完賽顆數，查完所有合資格觀測，記錄 `checks,false_stops`。
- `calls.csv` 保留每次證書查詢。`target=-1` 是另外重播的原決策，每局相同手只計一次，核對完整落點及命令。`Exhausted` 代表額度不足。`SurvDugAll` 表示挖完可見段，`SurvOther` 含到達界限或無法處理的高度，三者都不准停。只有 `ProvedFalse` 才可否決。
- 計時程式在 [trial.rs](trial.rs)。四臂共用同一個可選分支引擎，`Stock` 的邏輯等同原版，編譯後耗時不保證與原版二進位相同。無直接讀取摘要資料的落點策略。共同 Combo、建表與銷毀、載入、第一次配置、I/O 不在差分內。`Both` 對 `Stock` 的主判準是兩個 CPU 差上界都為負、兩對相同鍵的軌跡檢查全等、自目標零誤停。重現時間受機器和負載影響，請分別報告。

## 事後拆解與定理三

~~~bash
python3 post.py >target/gate.txt
for name in gate.txt gate.csv gate_calls.csv; do cmp "$name" "target/$name"; done
python3 check.py >target/filter.txt
cmp filter.csv target/filter.csv
cmp filter.txt target/filter.txt
~~~

[post.py](post.py) 先產生 `target/gate.rs` 與分局檔，[gate.rs](src/bin/gate.rs) 使用原物理。`gate.csv` 每局每目標七種方式，`hit_ret,hit_other` 是兩類時機中曾經有額外命中的查詢數，`at_return` 表示由證書觸發的首停是否正好在補滿當手。`gate_calls.csv` 中 `epoch` 是至今真正補滿的次數，含無查詢的回合。`extra_hits` 是單次查詢內原鍵沒找到、對齊鍵找到的次數。`probe` 只在事後指定的兩個查詢上由複製的表獨立放大限額重跑，其他記為零。`filter.csv` 記錄六種對照與 always 共同觸及的每次查詢。核對時另建立各次完整展開鍵序列，在記憶體逐一比對，落盤保存其長度、刪除量、保留量與新寫入的相異五欄鍵數。`filter.rs` 的 once 或 cut 也會清除物理快取，輸出順序不受影響，逐次交叉比對兩個執行器。

## 128 局舊樣本、有限核對與對照

~~~bash
python3 make.py
cargo build --locked --release --bin test_bags --bin sanity
target/release/test_bags --edges >target/edges.txt
cmp edges.txt target/edges.txt
target/release/sanity >target/sanity.txt
cmp sanity.txt target/sanity.txt
python3 replay.py restore
python3 replay.py run
cmp events.csv target/events.csv
python3 summary.py events.csv >target/summary.txt
cmp summary.txt target/summary.txt
python3 refill.py >target/refill.txt
cmp refill.txt target/refill.txt
python3 verify.py stock.csv >target/recheck.txt
cmp recheck.txt target/recheck.txt
python3 cost.py timed.csv direct.csv >target/cost.txt
cmp cost.txt target/cost.txt
~~~

`obs.xz` 與新檔同格式。`events.csv` 是 [driver.rs](driver.rs) 每次查詢的彙總，含合資格且已由 Combo 直接否決的終止列。`Physics` 只保留物理快取，`Joint` 每手先 161 再 159，失敗表只接受來自不小於所問目標的證明。`local` 表示本次重用，`cross` 表示同目標跨手，`other` 表示跨目標，`checked` 是實際冷查數，`interrupted` 是冷查超限數。`refill` 表示證明產生後已揭露的總垃圾行數增加，可能跨過多手，與 `refill.py` 直接從相鄰觀測重建的補滿當手不同。`hyp_to_known` 是插入時後續已知長度為零、使用時大於零。`different` 是舊鍵至少有一欄不同。`expand` 數新物理展開，`nodes` 數搜尋節點。

若要重新取得原版回放，另執行下列命令。先重新出帶 wall_us 的完整軌跡供原版計時使用。壓縮版本不同可比較解壓內容。

~~~bash
bash traces.sh
python3 replay.py compact
cmp <(xz -dc obs.xz) <(xz -dc target/obs.xz)
cargo build --locked --release --manifest-path ../bound_frontier/probe/Cargo.toml --bin blind_inc_srs --target-dir target
target/release/blind_inc_srs target/stock.csv target/traces/*.jsonl >target/stock.txt
python3 verify.py target/stock.csv
bash timed.sh
bash direct.sh
python3 cost.py target/timed.csv target/direct.csv
~~~

第一輪計時有不留任何表的 Cold、僅保留物理的 Physics、原鍵 Stock、還原餘袋 Aligned。第二輪另試 Aligned 加入直降後存物理表 Cached、成功時直接繞過物理表 Bypass。`peak_pair_ns` 是證書加該手仍須執行的原決策之和的最大值。上述 128 局曾參與設計與選擇，兩輪計時皆作開發資料。

## 資源

本輪本機 Linux，Xeon Platinum 8573C，4 CPU 配額、16 GiB 記憶體上限，未用 GPU，Colab 0 CU。下表列主要批次，包含相應腳本內的檢查或建置，CPU 為使用者與系統加總。數字取最初執行的約值，不含開發重跑。離線批次時間和逐次呼叫的執行緒計時分開計算。

|離線批次|經過秒|CPU 秒|
|---|---:|---:|
|舊 128 局生成|228.2|815.7|
|舊逐次冷查|16.4|47.3|
|舊計時第一輪|74.2|76.4|
|舊計時第二輪|55.4|57.7|
|正式 96 局含生成、四臂與動作核對|158.6|570.9|
|直接從封存重算四臂|17.2|19.4|
|事後六組展開序列核對|24.9|26.5|

第二次完整重跑的計時另留在 [repeat](repeat)，同樣的樣本沒有加入主分析。重算這次統計可用下列指令。

~~~bash
python3 -c 'import blind; blind.analyze(blind.Path("repeat"),blind.Path("seeds.txt").read_text().splitlines())'
~~~
