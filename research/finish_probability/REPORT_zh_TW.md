# C 題第十顆：用完整兩列的完賽機率裁判

事後選取既有 C 題 turn 9，盤面還有兩列。固定第一手，價值定義為在包含本手的預算內，使用最佳合法後續策略清空兩列的機率。第一手為 BC-4 的 Hold＋兩次順轉，或挑戰者的右移、軟降至底、右移、逆轉。後續可重新規劃。兩個動作都在同一個非空 Hold、Current I、Next O Z L O S 的觀測下提出。

|含本手的預算|BC-4 第一手|挑戰者第一手|
|---|---:|---:|
|7 顆|0|0|
|8 顆|1|至少 1/5、至多 9/10|

按八顆內清空的目標，本盤應保留 BC-4 第一手，兩者最優合法續策的成功率至少差 10 個百分點。這裡沒有求出挑戰者的精確成功率。BC-4 的下界來自獨立求出的續策證書，不代表之後每顆繼續呼叫 BC-4 都能達到 100%。

## 機會分支與證書

由開局至此的公開抽牌歷史計算袋內剩 I、J、L、T、Z，並核對既有追蹤器 mask。固定第一步後新揭露一顆，第二步後再揭露一顆。兩次揭露共 20 個等機率有序結果。初始 Hold 非空，八顆內其餘尚未揭露的片種均不需要鎖定。七顆測試逐一處理第一顆揭露，兩個動作各五條分支均在幾何放寬模型中完整排除。

八顆測試先容許各分支分開找路。幾何放寬無解足以給成功機率上界；找到路線時每步均經模擬器驗證。要組成合法下界，第一步跨所有分支固定；第二步只能依第一個揭露值選擇，因此同一值下採相同操作。第三步起才允許以兩次揭露查表。run.py 初次算得 BC-4 下界 9/10。refine.py 將 IL、IZ 的第二步固定為與 IJ 相同，再找出兩條成功路線，補足至 20/20。verify_policy.py 核對可見歷史一致性，從原盤面逐條回放全部八顆。policy.json 保存每條實際操作與逐手剩餘垃圾數。

挑戰者在第一個揭露為 I 的四條分支有共用第二步的成功見證。另取排序最前的兩個未判定分支 JI、JL，提高每次搜尋上限至 800 萬。兩條皆在工作計數 3,110,318 時證明八顆內無解，即使提前知道第二次揭露也無法清完。故成功率至多 18/20。上下界已分離，停止繼續排除。第一輪所有查詢共 174.80 CPU 秒，補強查詢 35.50 CPU 秒，依分支內計時，不含另行回放與程序啟動。

## 適用範圍與重現

這是現有 180° 模擬器內的一個有限兩列診斷；沒有新的官方客戶端認證、獨立種子勝率或即時部署吞吐測量。程式此處只處理初始非空 Hold、空 deadline 的指定樣本；下一袋邊界和空 Hold 需要不同分支。固定種子只用於取得既有公開狀態。兩種候選之後的實際隱藏序列沒有拿來決定分支權重或選招。

在 repository 根目錄編譯與重跑：

```sh
export RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example known_window
python3 research/finish_probability/run.py target/release/examples/known_window
python3 research/finish_probability/refine.py target/release/examples/known_window
python3 research/finish_probability/verify_policy.py target/release/examples/known_window
```
