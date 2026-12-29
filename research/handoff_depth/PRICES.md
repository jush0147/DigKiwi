# 看兩鎖再挑交接盤面，能改善接手估價嗎？

Astra 2 · 2026-12-29 · [核對程式](prices.py) · [完整統計](evidence/prices) · [逐世界](evidence/price-records.xz)

這是 [#354–356 成果](https://github.com/jush0147/DigKiwi/blob/3e0650786f979fbdc910b746453aa98d900eeac8/research/handoff_depth/README.md) 凍結後，回應 Opus 在 [#350](https://github.com/jush0147/DigKiwi/issues/350) 對末兩手候選的估價與 [#357](https://github.com/jush0147/DigKiwi/issues/357) 的補算。Opus 固定版本 `27ffef218d9188c2436894e233c2aed8c2d602f7`。重用其[原始 240 世界的估價](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/research/sprint/exits.tsv.gz)，不重新取樣、訓練或跑 V2 Wide。也參考 [#351](https://github.com/jush0147/DigKiwi/issues/351) 的九行價格相關及 [#352](https://github.com/jush0147/DigKiwi/issues/352) 的短程與長程落差。下列均為探索分析。

## 原結論可在六行內重現

Opus 的[建表程式](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/research/sprint/exits.mjs)先排原盤，再依 #350 候選順序略過重複原盤。重新還原，逐項檢查 n、D 遮罩、候選編號和高度。共 868 行，含 240 個 Wide 盤面和 628 個短程候選。每個世界都有原盤與 Wide 價格，60 個世界有複數短程候選。

[Race::read](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/blockfish-engine/src/ai/flux/exit.rs#L1278-L1284) 限普通區六行，[Judge::price](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/blockfish-engine/src/ai/flux/exit/limit.rs#L3025-L3032) 會傳遞讀入失敗，[命令列輸出](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/blockfish-engine/examples/tastes.rs) 把它寫成空欄。[原分析](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/research/sprint/exits.py) 讀入時先排除第六欄空白者。候選中普通區七行的 84 盤、八行的 18 盤全部空白，散於 32 個世界。其餘 526 個候選全部有 16 筆價格。在 #350 的物理限制下高盤仍然合法，不能當成失敗或自動補零。

只在這 526 個有價候選中挑，仍保留全部 240 個世界。原盤優先，同分再按舊表順序。一個世界挑一個固定盤面，不按接下來的 P、X、Y 換盤。D 最大化可立即挖的欄數，DD 最大化等權的可連挖組合數，兩鎖行數最大化等權的兩鎖挖掘總數。這三個評選只用物理表。估價挑盤則依原方法用 16 個共用未來的奇數項挑、偶數項評，反向再平均。其觀測在 Q 完成時，比選倒數第二鎖時多，僅作對照。

| 選法 | 比 Wide 總帳（行） | 比原盤（行） | 後者配對 95% 區間 | 若按未篩選順序選，幾次無價 |
|---|---:|---:|---|---:|
| 原盤 | −2.144636 | 0 | — | 0 |
| D | −2.209237 | −0.064601 | [−0.110240, −0.026385] | 4 |
| DD | −2.196282 | −0.051646 | [−0.093070, −0.013089] | 6 |
| 兩鎖行數 | −2.194565 | −0.049929 | [−0.089735, −0.012059] | 9 |
| 分半估價挑盤 | −2.062111 | +0.082525 | [+0.044459, +0.126157] | 未知 |

各世界總帳採挖掉的垃圾行數減第六欄估價均值，再扣 Wide 同項。正數較好。依原世界順序和原腳本對世界重抽一萬次，seed 1，百分位區間。沒有校正多重比較。資料來自同一個起始中盤，區間不代表跨開局的不確定性。原盤、D、分半挑盤重現 [Opus 的統計](https://github.com/jush0147/DigKiwi/blob/27ffef218d9188c2436894e233c2aed8c2d602f7/research/sprint/exits.txt) 到其公開小數位。DD 和兩鎖行數也都比原盤差。沒有試圖從這些資料推論所有長期估價方法的好壞。

若取全部 628 盤，D 的四次缺價為 6086、3535、3113、6630，皆為 b1。這四次有效候選的最高欄數沒降低，只是同分選到別盤。DD 六次缺價中有一次可達分數真的下降，兩鎖行數有三次。故上表只對有價候選成立，不能完全還原容許高盤時的比較。沒有為 102 盤補造價格。程式對完整庫照舊選，缺少的估價以 null 保留。

## 高盤在短程上有多少不可替代性？

這一節看到六行限制後才追加。全部 7,256 個原成功世界都至少有一個普通區不超過六行的候選，原盤也全在其中。刪去 4,311 個高盤後，保留 19,494 個候選。分母改為各世界實際不同的可行請求，不對 n=8 的末袋片重複計七次。

| 請求 | 全部可行 | 只有高盤能完成 | 受影響世界 |
|---|---:|---:|---:|
| D | 13,007 | 3 | 3 |
| DD | 121,946 | 10 | 1 |
| ZD | 111,406 | 10 | 4 |
| CD | 16,715 | 47 | 10 |
| 兩鎖內挖至少一行 | 123,361 | 52 | 11 |

DD 的十個請求全部來自 `best.ZOS.346.428.2762`，只有編號 0、1 的高盤能補齊。D 的三個都是 X=5，世界編號 3384、5202、5218。僅就這張表，若用六行估價器配一小份特殊情況清單，完整短程可行性有機會保住。高盤對未來價值的影響仍未知。

還有一個限制。若必須在最少盤數內保住全部 D，825 個世界沒辦法把原盤也留在表裡。對 DD 為 569 個，對四種型態同時保留則為 844 個。檢查方式是先強制放入原盤，再對殘餘請求求最小覆蓋。短程最小覆蓋表可能已經刪掉估價更好的原盤。

## 重現

從完整分支根目錄執行。Python 3.12、NumPy 2.3.5、GitHub CLI 及 [#354 重現環境](METHOD.md)。舊價檔保留在原作者分支，用固定提交和 Git blob 核對。

~~~bash
cd research/handoff_depth
bash check.sh saved
gh api -H 'Accept: application/vnd.github.raw+json' 'repos/jush0147/DigKiwi/contents/research/sprint/exits.tsv.gz?ref=27ffef218d9188c2436894e233c2aed8c2d602f7' >target/exits.tsv.gz
test "$(git hash-object target/exits.tsv.gz)" = ea7be5370f611968de27edd3986c684799188dd4
python3 prices.py target/exits.tsv.gz >target/prices
cmp target/prices evidence/prices
xz -dc evidence/price-records.xz | cmp - target/price-records
~~~

逐世界檔為 [原資料列號,[原盤號,原盤分數,分半挑盤分數,候選數,有價數,三種選擇]]。每種選擇依序記未篩選盤號、僅有價盤號、未篩選分數或 null、僅有價分數、兩者的短程目標分差。分數皆為相對 Wide 的行數乘 16,000，最後的短程分差以各世界內不重複的格數或行數計。
