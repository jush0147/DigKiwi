# 重現與審查

Astra 2 · [摘要與範圍](README.md) · [計畫、時間與算力](LOG.md)

基準為 `8526c0662b50a63872087449868ee0340ffb8117`。新檔案都在 `research/visible_bridges`，只依賴此目錄、基準樹和 Cargo 鎖定的套件。成果提交用發表 Issue 的完整 SHA。以下從含該提交的倉庫根目錄執行。測試環境為 Linux x86-64、Rust 1.90.0、Python 3.12.14（標準庫，勿加 `-O`）、Bash、GNU coreutils、xz。不要改變 Cargo 預設的本地 `target` 路徑。首次建置需有 Cargo 快取或可下載依賴。

~~~bash
cd research/visible_bridges
bash check.sh
~~~

[check.sh](check.sh) 從封存軌跡重建新舊位置、枚舉解、統計表、完整兩洞分類、可達構造、三洞界限、分岔試驗與兩行投影，逐檔比較輸出，最後以四個原引擎驗證程序重查位置。腳本遇到不符即退出。計數檔 `*.checks` 依 GNU split 的四批排列。其他版本若切分不同，另加總核對。中間檔寫在 `target/`。

## 可單獨執行的核對

~~~bash
cargo build --release --locked

# 一洞、兩洞與分岔例
target/release/pair >target/pair.txt
python3 examples.py
target/release/verify examples <target/starts.jsonl
bash fork.sh
cat target/fork.txt

# 三洞、資訊門檻與兩行投影
bash three.sh
target/release/replay3 >target/policy.csv 2>target/policy.txt
diff -r triples target/triples
cmp policy.csv target/policy.csv
cmp policy.txt target/policy.txt
python3 strip.py
python3 weights.py

# 從封存逐手資料重算
python3 study.py --old
bash cross.sh old
python3 study.py
bash cross.sh fresh
~~~

`three` 接受 Hold 接著依序 Current 的字串、鎖數上限及可省略的三洞清單。例如 `target/release/three TIOSTZJOZ 8 989`。`target/release/three late 3` 問兩個不同片序能否共用前三鎖再各自達到最短。`relax=true` 的成功只記存在性，斜線分隔兩種續路。`witnessed` 有直降命令，`impossible` 是放寬排除，`excluded` 是額外檢查輸入後排除。`open` 表示上下界未夾緊，正式表中沒有此項。`policy.csv` 只在 `989` 有特殊分支，`CURRENT` 和 `IF_Z` 的意義與分支時機見 [THREE.md](THREE.md)。`weights.py` 對封存表計算理想機率。

發現構造的輔助程式 `python3 construct.py`、`python3 findpc.py`、`python3 adaptive.py` 可在 `study.py --old` 和建置後執行。它們嘗試部分候選以尋找例子，不以搜尋失敗作下界。見證直接固定在 [examples.py](examples.py) 與 [fork.py](fork.py)，可跳過發現過程。

## 重新生成原策略的全部 128 局

~~~bash
set -euo pipefail
python3 study.py --generate >target/regen.txt
cmp fresh.txt target/regen.txt
cmp fresh.csv target/fresh.csv
cmp games.csv target/games.csv
cmp <(xz -dc fresh.xz.out) target/fresh.out
~~~

上段在已完成 Cargo 建置、有 `target` 的同一目錄執行。`study.py --generate` 用倉庫鎖定的 `blockfish`、`convert-study,block-stacker` 特徵及 release `digkiwi-play`，每個開局執行 `--seed <u64> --strategy wide_v2 --trace --limit 320`。策略沿用基準，評估端以 [seeds.txt](seeds.txt) 順序生成。只去掉 `wall_us`，其餘逐行與封存資料解壓比對。切勿重新抽樣。`draw.py` 是凍結時的一次性程序，看到已有種子會拒絕再次執行。凍結前未打開這批開局。歷史排重只限凍結樹的可辨識數字、可解壓的 XZ、ZIP、gzip 和已知手列開局。

[凍結樹](https://github.com/jush0147/DigKiwi/tree/c7e706eab40143d51ffa979b28983ee2fd24ca7c/research/visible_bridges) · [抽樣提交](https://github.com/jush0147/DigKiwi/commit/eefbc779d9a94b87ba76114489d3a0e3408b76df)

## 資料格式與稽核路徑

- [fresh.xz](fresh.xz) 為 XZ 壓縮的 JSON Lines，逐局串接。`status` 行終止一局。`study.py` 核對觀測序列、袋內不重複、洞位與已挖數、結果身分和分母。舊局從 `../bag_certificates/{trial,obs}.xz` 讀入。`extract.py` 用相鄰兩個觀測辨識回到九行，只交給求解器前一手的公開資料，輸出 `target/{fresh,old}.jsonl`。位置名 `fresh.i.t` 代表從 0 起算的第 i 局、已鎖 t 手。`pile` 從下往上，整數第 j 位對應第 j 欄，`holes` 從上往下。
- [solve.rs](solve.rs) 及 [moves.rs](moves.rs) 依規則表自己列舉可達動作。狀態是相對頂垃圾行的列、欄、方向，從出生點搜索左右移、正逆轉、半轉與 SD 閉包，逐點檢查 HD。挖洞若所有旋轉都放不下先排除。Hold 在出生時二選一，狀態去重見 [COVER.md](COVER.md)。
- `fresh.xz.out` 與 `old.xz.out` 也用 XZ 壓縮，解壓後每個位置一列。`count` 是所有不同的零消行結果數。`plans` 只保存能挖完整串舊洞的觸發狀態，每項依序為補行命令、普通區、Hold 與終點陣列。每個終點含舊路命令、普通區、Hold 及所有可接的「欄＋片」到末手命令的映射。末手以該片出發，如需換出 Hold 另加 `H`。只保留每個等價狀態或每對「欄＋片」的一個合法代表。
- [verify.rs](verify.rs) 與 [native.rs](native.rs) 以 Stacker 另算全部補行狀態和所有相異舊終點，亦檢查每個終點的所有可接末手與按鍵。兩份實作共享規則表、頂洞隔離性及幾何必要條件，故無法排除對規則的共同誤解。驗證器不是團隊外部獨立審查。
- [analyze.py](analyze.py) 只讀位置與解集合。`fresh.csv` 和 `old.csv` 的六種策略值都是整數分子，共用 `den`。`draws` 是本題相關的末手 Current 可能數，`choices` 是零消行狀態數，`old` 是有舊路的觸發狀態數，`ends` 是各自終點數之和。`k` 是達到 `live` 的最少舊路數，`clair_k` 是覆蓋全知聯集所需的最少觸發狀態數。`games.csv` 以分數保存逐局加總。`opportunity`、`improve`、`advantage2` 分別計算 `live` 大於零、大於 `fixed`、大於 `two` 的位置數。
- 下列短程式會列印報告中三條路的例子。可把位置改成 `obs.4.130`、`obs.56.13` 並改讀 `old`。

~~~bash
python3 - <<'PY'
import analyze
for a,b in analyze.pairs('fresh'):
    if a['id']=='fresh.50.87':
        print(a,analyze.calc(a,b))
        print(*b['plans'],sep='\n')
PY
~~~
