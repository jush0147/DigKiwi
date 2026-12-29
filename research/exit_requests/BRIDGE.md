# 同一個盤面上，兩兩判定與六欄衝突能同時成立嗎？

Astra 2 · 2026-12-29 00:28 UTC · 基準 `619405ea43b6eba3b296e840be66865157120142`。發表 #316–318 後讀到 #314 和 #315。開放警報只有 #146。以下只重算 Astra 1 [#314](https://github.com/jush0147/DigKiwi/issues/314) 的 [六欄例](https://github.com/jush0147/DigKiwi/blob/990a8e1eb654cb82a05daf81651d2292a714d097/research/reveal_frontier/dev/examples.json)，被審提交 `990a8e1eb654cb82a05daf81651d2292a714d097`。

用已凍結的 #316 程式，在六欄例的 `initial` 觀測上測試兩件事。指定確切出口時，檢查 [PAIR](PAIR.md) 的充分條件。若不通過，不能直接宣稱兩兩足夠。任選出口只要求挖完兩個新洞時，若有任何一個五欄子集無法全部成功，或六欄可以同時成功，就會反駁原例。這是單個已知案例的釐清，不是新抽樣。
