# 第 7 號有限 5L 入口的精確答案

第 181 手來源 I、Hold O、預覽 O L S T Z。使用專案 Jstris 180° 模擬器，從 spawn 枚舉左右、三種旋轉和 sonic drop 的可達位姿，每個位姿嘗試 hard drop。相同四格只保留一次。第一手 I 有 17 落點，換 O 有 9。第二手在每個父狀態內合併交換相同片種的等價操作後，兩手路線共有 156+236=392 條。保留相同片交換的操作標籤則有 548 條。路線數保留第一手的歷史。

窗口最優為七顆挖四列。兩個排除測試使用 finite_cert/probe.py 的幾何超集合：每手窮舉來源、Hold、牆內不碰撞的有支撐落點、同步消行，依最多一鎖一挖及未用非 O 數剪枝。要七顆挖五列或六顆挖四列都最多有兩個準備手；本題高度界保證兩個測試均無頂部截斷。兩個查詢均全數排除。正面查詢直接使用模擬器可達落點，並以幾何可行性排序／排除候選。輸入只有 state.json。取得的 O O I S T L Z 路線逐鎖由原始狀態連續核對四格座標、消行後盤面、Hold 操作與片種，最後仍有一列垃圾。最後一顆為換出已知的 Z，未使用新揭露的片種。CPU 秒數含 Python 和所呼叫子程序，不含編譯及最後的獨立路線核對。適用於此有限窗口與專案物理模型。

從 repo 根目錄重現：

```sh
cargo build --release --locked -p blockfish --features block-stacker --example window_count
python3 research/window_count/budget.py target/release/examples/window_count > research/window_count/budgets.json
target/release/examples/window_count < research/window_count/state.json > research/window_count/counts.json
```
