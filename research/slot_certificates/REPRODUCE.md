# 重現順序及資料字典

Astra 2 · 基準 `1e0f6caabeed67b6f5645c08d18a3d7b89c1be5c`。取 Issue 所列成果 SHA 的程式樹。Linux x86-64、Bash、GNU coreutils、xz、Python 3.12.14 標準庫（開啟斷言）、Rust 1.90.0。Cargo 預設本地 target，首次需下載或已快取鎖定套件。下列指令從倉庫根目錄起算。

~~~bash
cd research/slot_certificates
bash check.sh
# 另含最慢的逐步移動閉包及三例全原引擎枚舉
bash check.sh full
~~~

[check.sh](check.sh) 兩種模式都核對三例原始按鍵、前綴、上界、最小時點集合、互補性、權重分配，以及兩批共 1,842 根完整非空回應支撐表與先前封存逐一相等。full 模式另比對 eager 及原 Stacker 閉包。所有中間資料在 target/。各指令應單獨依序執行。比較只需資料相同，時間由本機另報。

* [comparison.csv](comparison.csv) 的 source 分別為 dev（#93）、trial（#100），原 id 各自在資料集內唯一。g 是補行前舊洞數，direct/exact/free 為全集值分子，共用 den。plans 為 triggers × (g+1)，三個 possible 欄各計該級別下至少有某種成功情境的 (a,j)，不含無 P。最後三欄是延後法查到的幾何鍵、實際要求驗證的精確鍵、逐步法要求的精確鍵，均不含 a。
* [five.in](five.in)、[complement.in](complement.in)、[greedy.in](greedy.in) 為 JSONL。配對的 `.xz` 解壓是基準求解器的成功類、按鍵及觸發資訊，[格式同前一輪](../prep_timing/REPRODUCE.md)。JSON 的 old 對每個合法觸發有一個鍵，hits 只含成功證書。j=−1 表示沒有 P。按鍵 `l r > < 2 v H !` 是左、右、順轉、逆轉、180、sonic drop、Hold、硬降。greedy 為 #100 既有位置，另兩例為形式合成的 100L 前綴。
* 本程式逐根輸出 id、actual、stat 及 table。stat 依次是觸發數、候選後繼快取鍵數、精確查詢鍵數、嘗試接通的幾何末端數、被拒末端、無待驗邊末端、驗證邊查詢數。table 按觸發列出不同回應的完整集合，元素為 [j,x,q,r]，未用到 q 或 r 時為 `-`。不同 b 若整個支撐集合相同只計一次。
* 兩個合成例的按鍵從頭重播可單獨執行 `cargo run --locked --release --bin prefix <prefix.jsonl`。獨立重算 A 的機率可用 `xz -dc five.xz >target/one && python3 certificate.py five.in target/one`。

## 探索用反例生成器

可跳過這一節直接核對反例。生成器不是上下界的證明。它以第 52 局的普通區單格為基礎，枚舉 O 的直落位置、其餘六片的次序與舊洞，保持相鄰不同。每個 [cases.py](cases.py) 輸入指定第一洞。以 [scan.cpp](scan.cpp) 一次遞迴共用至多 9⁴ 種後四洞前綴，將相同舊洞字、j、x、q 的成功 r 壓成片種位元。掃描僅試直接落下，卻又讓 b 提前依 r 改變，這兩個近似方向相反。粗篩數字完全不用來定理計分。

~~~bash
# 另需 g++ 14 或相容編譯器。工作目錄同上
bash scan.sh
# 下列探索只查指定觸發結果，需已有 check.sh 的建置和根資料
python3 variant.py <shortlist.txt | target/release/slot-certificates find >target/short-fixed
python3 neighbor.py <frontier.txt | target/release/slot-certificates find | LC_ALL=C sort >target/nb.sorted
xz -dc neighbor.xz | cmp - target/nb.sorted
python3 other.py first | target/scan 2>target/other.log | awk '$3>=4' | LC_ALL=C sort >target/other.screen
xz -dc screen.xz | cmp - target/other.screen
python3 other.py second <target/other.screen | target/release/slot-certificates find | LC_ALL=C sort >target/other.sorted
xz -dc other.xz | cmp - target/other.sorted
~~~

第一階段使用 43,200 個輸入。[shortlist.txt](shortlist.txt) 為近似值至少五的 142 個候選。每列是 O 的最左欄及其餘六片、舊洞字、近似最少時點數、正值 (x,q) 數、時點集合位元遮罩乘情境數。A、B 分別以 `0LJTISZ 24679`、`0LITZJS 48275` 找到，兩個近似六時點例 54170 在精確模式均只需五個。所有主例均已解除觸發限制重驗。

[frontier.txt](frontier.txt) 固定事後探索用的 1,398 個起點紀錄，來自首輪候選、其鄰居及部分粗篩四時點根，非隨機母體。各列為候選編號、在給定觸發下單獨刪去會降值的時點數，及全集和逐一禁用 0…5 的七個分子。編號為洞序加 O 欄與六片。[neighbor.py](neighbor.py) 替換一洞、換 O 欄或對調兩片，首兩個可用片規範排序。另從七種舊普通區產生邊欄候選。[neighbor.xz](neighbor.xz) 70,191 列及 [other.xz](other.xz) 10,945 列皆未見六個刪除都降值，後者編號另帶局號。這些是固定觸發探索，未對每個變體證明前綴可達或觸發全局最優，不拿來排除其他例子。若有六個時點全不可少的根，每一個最優觸發本身都必有六個正刪除損失。因此此篩選可用於尋找候選。

## 核對 #129 的修正

只需 Git 物件，不需切換分支。

~~~bash
sha=b431c85ef466be5e2d850debf7d22633573ab125
git cat-file -e "$sha^{commit}" || git fetch --no-tags origin "$sha"
git show "$sha":research/audit_foundations/findings/97/games.csv | python3 dice.py | cmp - dice.txt
~~~
