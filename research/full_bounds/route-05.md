# 開發題 5 的兩條完整路線

同一個 9L 開局，seed 16301827696366168254。每格依序列出實際落鎖的片種、落鎖後剩餘垃圾列數、按鍵。每串按鍵結尾再按一次硬降。SD 是降到碰到支撐，CW 與 CCW 是順時針與逆時針旋轉。

|第幾顆|正式 BC-4|12 顆解|
|---:|---|---|
|1|I｜8｜[Hold, CW, CW, CW, Left, Left, Left, Rot180, Left, Rot180]|I｜9｜[Hold, Right]|
|2|Z｜7｜[Hold, CW, CW, Left, CW]|J｜9｜[Right, Right, Right, Right, CCW, Right]|
|3|T｜6｜[CW, CW, Right, CW, Right, Rot180]|T｜8｜[Left, Left, Left, CW, Left]|
|4|S｜5｜[CW]|Z｜7｜[Hold, Left, CCW]|
|5|O｜5｜[Right, Right, Right, Right]|O｜7｜[Right, Right, Right, Right]|
|6|L｜5｜[CW, CW, Right, Right, Right, CCW, Rot180, Right, Right]|L｜6｜[Right, Right, Rot180, SD, Right]|
|7|Z｜5｜[Right, SD, Right, Right, CW]|S｜5｜[Hold, CW]|
|8|J｜4｜[Hold, CW, CW, Left, CW, Left, Rot180, Left]|Z｜4｜[Hold, CW, CW, Left, Left, CW]|
|9|T｜4｜[CW, CW, Right]|I｜3｜[Hold, Left, SD, CCW]|
|10|J｜3｜[CW, CW, Left, Left]|T｜2｜[Hold, Right, SD, Right, SD, Right, CW]|
|11|I｜2｜[Hold, CW, SD, Right, Right]|J｜1｜[Hold, Left, SD, Left, Left, CW]|
|12|L｜1｜[CW, CW, Left, Left]|L｜0｜[CW, CW, Right, CW]|
|13|S｜0｜[CW]|已完成|

原版前四顆挖四列，接下來連三顆沒有挖行。另一條路前兩顆都在準備，第六顆起連挖七列。

前六手是用已知第一袋規劃，規劃時假設下一袋順序重複。後六手依照實際揭露的預覽，用寬度 12 的 BC-4 逐手重新搜尋。該假設只用於選擇開局。事後以實際序列另驗下界，9、10、11 顆都無解。這個最短性結論只適用這一道題及模擬器規則。

[原版回放](../paired_training/dev/005-base.gz) · [12 顆回放](dev-05.gz) · [排除更短路線的計算紀錄](no_roof.json)
