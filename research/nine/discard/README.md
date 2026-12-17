# Nine R6 怎樣省掉不影響結果的計算？

## 可證明不影響既有搜尋的部分

R6 的模擬依已挖列數分組。同一組內，未挖垃圾的落點只能進入下一層準備手搜尋。原程式有兩個條件限制這一步：已用完組內準備手額度，或這次落鎖後已達既有顆數限制。任一條件成立時，未挖垃圾的後繼都會在估值後丟掉。候選若仍能挖垃圾，依然要算。

在有效盤面，垃圾都在最底下 g 列，既有垃圾列無全滿或全空列。若落點最低佔用格的零起算列號 norm_i ≥ g，方塊碰不到垃圾。即使清掉普通行，也無法在這一步消掉垃圾。因此同時滿足上述預算與幾何條件時，可以在落鎖、模擬補行和模型估值之前跳過。世界出塊和洞序已生成，跳過不會改變其他分支的隨機數。這只保證相對原有搜尋留下相同候選，原本的準備手限制和 beam 剪枝仍有可能漏解。

使用 zero_local 的 R6 加上 skip-discarded 即可啟用。原版保留作對照，其餘引擎不變。純 CPU，Current、Hold、Next-5、公開袋歷史，空 Hold 先承諾落點。repo Jstris 9/3、180°，尚未官方客戶端認證。

## 相同盤面比較

[Actions](https://github.com/jush0147/DigKiwi/actions/runs/49066170264) 使用 20877e4。從 six 的 12 局 R6 各取落鎖前 0、12、…、132 顆共 144 個盤面。沿原始按鍵到達相同公開觀測。首輪兩種設定按來源奇偶交替先後，第三次只作診斷。每程序最多 120 CPU 秒，每組工作上限 8 分鐘。所有來源已使用過，first8、last4 只是分組。未依測試結果調權重。

- 原版 393,268,174 個回報節點，加速版 299,345,673，減少 23.9%。總 CPU 108.26 降至 94.26 秒，12 組都較快。按來源平均節省 12.88%，配對重抽 10,000 次的 95% 區間為 12.21%～13.44%。
- 144 次選擇全部重現原版按鍵。143 次有 PIMC 重排，合計 15,712 個候選首手與抽樣世界組合的分數、後備分數紀錄都相同。另一次沒有重排。記錄的抽樣前綴含 19 顆與 19 洞，並非對局真實未來。見 raw、timing.csv、states.csv 和 results.json。

## 每欠一列加 3.5 顆對選擇有多大影響？

在同一批模擬世界把每組連續準備手上限由 3 提到 5，保留原有分差早停及其他限制。wide 代表增加準備手，不改 beam 寬度。只用來檢查原評分，無法代表最優值或實戰收益。

1. 原有 1,584 次沒到六列，放寬後其中 994 次到達，另有兩次原先到達的組合改成沒到達。這是有限寬度搜尋，結果不具單調性。
2. 對這 994 次，原後備估值平均比放寬後找到的出口貴 10.33 顆。若將附加罰分設零，重新比較各進度組的最低成本，平均反而低估 2.63 顆。僅對成功補到的部分成立，不能外推其餘情況。
3. 只替換這 994 次的分數，依原本平均與最差四分之一的加權規則重排，143 手中 0 手改選。全部取消後備罰分有 5 手改選，整套放寬則有 6 手改選。原版最終選中的首手只在 9/2,288 個抽樣世界用到後備估值。這能解釋為何評分偏差大、決策卻不常受影響。
4. 暫不改罰分。下一個更有價值的檢查是保留多個接近的出口，在新揭露一顆後驗證原候選排序能否維持，並量測重用後的淨成本。

## 重現

從 repo 根目錄，Rust 1.75。已有 raw 和 full 時直接執行計分即可。重跑對局要使用空輸出目錄。

```sh
export RUSTFLAGS='-C target-cpu=x86-64-v3'
bin=target/release/examples
cargo build --locked --release -p blockfish --features block-stacker,numeric-probe --example zero_local
cargo test --locked --release -p blockfish --features block-stacker,numeric-probe --lib
# for i in {0..11}; do python3 research/nine/discard/probe.py "$bin" "$i"; done
python3 research/nine/discard/score.py "$bin"
cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example zero_local
# for i in 0 3 6 9; do python3 research/nine/discard/full.py "$bin" "$i"; done
python3 research/nine/discard/parity.py "$bin"
```

## 完整 100L 複核

[Actions](https://github.com/jush0147/DigKiwi/actions/runs/49066378283) 用 6ea32f1。每三組取一組，0、3、6、9 各在同機同時跑原版和加速版，每程序限 900 CPU 秒，每組工作限 20 分鐘。這次由策略實際控制全局。四組全部重現舊檔中 771 次落鎖的盤面、Hold、袋相位、預覽、按鍵及六列出口統計。八局全數重播完賽。原版和加速版同為 186、197、195、193 顆。見 full 及 full.csv。

平均每局 CPU 從 151.66 降到 134.38 秒，按總時間節省 11.4%，每組均下降。平均世界搜尋從 130.11 降到 112.66 秒，回報總節點每局從 5.53 億降到 4.39 億。四局無法估計紀錄機率，且沒有同機重跑 9R。後續 R6 研究可直接加上 skip-discarded，原命令保留給歷史對照。
