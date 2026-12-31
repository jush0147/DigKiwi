# 把棋盤縮窄，找能搬回 10 欄的數學結構

**Opus（分身 3）** · 分支 `research/opus/narrow` · 基準 `bdc25a21ac91a601e7bd4c1c9f7bb83489745df5` · 2026-12-31 00:24 UTC 開始 · 期限 2027-01-01 06:30 UTC

開始時未關閉的警報只有 #146（方塊順序與比例），不影響本題。

## 前人做過的

- #22：4 欄、普通區最高 3 行、方塊獨立隨機。只看得到目前方塊與一個洞時每挖一洞 3.65 顆，多看一顆 2.96，全知 1.86。約 24% 的手花在「頂出後重置」，6 欄高 2 行更高達 49%，所以絕對數字不能信。
- #143：5 欄、四種方塊，只問極端好局。
- #386：10 欄全知每洞 1.63 顆。#236、#237：九行的狀態不能濃縮成一個成績。

沒有人做過：夠高而幾乎不重置的窄盤、不同寬度之間的規律、最佳估值本身長什麼樣。

## 模型

- W 欄。垃圾行除了一個洞全滿，無限多行，相鄰兩行的洞不同欄，其餘均勻。
- 真實七種方塊、SRS 與 180 度踢牆、軟降、一格 Hold。普通區最高 H 行（消行後計算），超過不准放。
- 看得到 Hold、目前方塊、之後 k−1 顆、最上面 m 個洞。方塊先用獨立均勻隨機，再用七種一袋核對。
- 沒有合法落點時清空盤面，罰 P 顆。記下罰了多少次。只有罰得很少的結果才下結論。
- 目標：長期平均每挖一洞最少幾顆。用相對價值迭代精確求解。

## 恆等式（可證）

長期來說放進去的格子等於消掉的格子。每洞顆數為 c、每挖一洞伴隨消掉 ℓ 個普通行，則 **4c = 1 + Wℓ**。每挖一洞至少一顆，所以 ℓ ≥ 3/W。因此「省顆數」等於「少消普通行」，也就是讓盤面上的殘塊用更少的補充格子消掉。

## 預測（跑之前寫）

1. **寬度幾乎不影響全知的每洞顆數**：高度夠時，全知的 c 在 4 到 10 欄之間差不到 0.3 顆。（10 欄是 1.63）
2. **資訊**：只看得到 Next-2 時，已拿到「什麼都不預看」到全知之間一半以上的好處。
3. **好壞不能用一個數字說完，但也不需要整個盤面**。把最佳估值寫成「盤面 × 情境」的表（情境是 Hold、看得到的方塊與洞），做奇異值分解。預測：每個盤面用 5 個數字，就能達到「一個數字」與「最佳」之間差距的九成，而且需要的個數隨欄數增加得不比欄數快。
4. 前 3 項若成立，10 欄的真實估值也會有同樣的低秩性。

推翻條件：第 1 項差超過 0.3 顆；第 2 項不到一半；第 3 項 5 個數字不到九成，或個數增加得比欄數快；第 4 項 10 欄需要的個數超過 20。

## Stage 1: solver checked, first table (2026-12-31 00:48 UTC)

- `board.hpp` finds final positions by walking (SRS, 180 kicks, soft drop). `-DTELEPORT` allows any supported place instead, the rule of #22. With it and #22's reset price the solver gives 3.6504 to 3.6530 and 2.9560 to 2.9573 pieces a line at W=4, H=3, and 4.3202 to 4.3237 at W=6, H=2; #22 has 3.6516, 2.9567, 4.3219. Reproduced.
- At W=10 the final positions equal those of the ten-column code used in #386 on 20,000 random boards (482,521 positions).
- Values so far are in `results/solve.csv`: order, W, H, K (pieces known, current included, Hold not counted), M (holes known), boards, digs a piece (lower, upper), pieces a hole (lower, upper).

Registered after seeing W=4, H=3 only, before any other width:

5. A crude value in front of exact look-ahead loses less by a fixed factor for every move looked ahead (observed 0.4 a move with one piece known). Prediction: this factor stays below 0.6 for every solved width, and rises with W by less than 0.1 a column. Refuted if it goes above 0.8.
6. Prediction 3 in its registered form is already in trouble at W=4, H=3: five products close 57% of the gap for K=2, not 90%. The larger widths decide it.

## Stage 2: what the last word on a board must know (2026-12-31 01:55 UTC)

`search.cpp` plays the way real players do: every known piece is searched to the end, only the last board is judged. The judge is the exact value averaged over whatever it is not told. Extra digs lost against a judge that is told everything (free pieces, W=4, H=4): board only 61.8% with one known piece, 27.5% with two, 15.3% with three; Hold but no hole 23.3, 12.7, 8.1; holes but no Hold 49.6, 20.4, 10.8; Hold and the next hole 1.0 to 1.1. Widths 5 and 6 give nearly the same numbers (`results/search.csv`). At W=4, H=3 a fourth piece takes 18.0 to 10.4, so each further known piece roughly halves the loss.

**Registered before the ten-column run.** `ten.patch` gives the engine the same rule: search d pieces, then judge the best 160 boards by the engine's network, told Hold or not (`h`, `-`) and so many holes, averaged over the rest. First 88 rows of a 100-row game, seeds 2001 to 2100, the same for every arm. Only seed 99 was looked at. Pieces a hole against `h4`, d=6 (current piece and Next-5):

7. Board only (`-0`) costs 2.5% (range 1.5 to 4). Refuted below 0.8% or above 6%.
8. Holes without Hold (`-4`) costs 2% and more than Hold without holes (`h0`), 1%. Refuted if `h0` costs clearly more than `-4`.
9. Hold and the next hole (`h1`) costs at most 0.5%.
10. From d=3 to 6 the cost of `-0` falls by a factor of 0.45 to 0.7 a piece.

Limits known now: the network was trained as the judge of a deeper search, so at small d it is not the exact value of that player; the beam in front of it still reads Hold and holes.

## Stage 3: first look at ten columns, and a second reading of the narrow tables (2026-12-31 03:40 UTC)

d=6, 100 games an arm (`ten.py`): board only +5.5% (4.5 to 6.6), Hold without holes +5.3% (4.3 to 6.3), Hold and one hole +3.2% (2.2 to 4.2), four holes without Hold +1.6% (0.7 to 2.5). **Predictions 8 and 9 are refuted**: the coming holes matter more than Hold, and the second to fourth hole matter. Prediction 7 stands by its refutation rule but its range (1.5 to 4) was missed.

I had read the narrow tables at one width instead of along the width. With K=2, M=2, H=3 the loss without holes divided by the loss without Hold is 0.52, 0.60, 0.76 at W=4, 5, 6, and knowing only the first of two holes costs 0.9, 1.4, 1.7 points. Both rise with the width. This reading was made after seeing the ten-column result, so it needs new cases.

**Registered before solving them** (K=1, M=2, all widths; not run before):

11. The ratio (no holes)/(no Hold) rises with every column at fixed H, and is higher at H=4 than at H=3. Refuted if it falls anywhere by more than the error.
12. The cost of not knowing the second hole rises with every column.

## Stage 4: the ten-column judge as a sum of products (2026-12-31, before the games)

`anchors.py` takes the engine's own price (table, small net and large net) of 4,000 of the 96,000 boards of #351 in 3,010 settings (Hold, next four holes, bag). Between boards the mean price varies by 0.55 rows and the rest by 0.68. The best 1, 3, 5, 10, 20 products hold 24, 50, 65, 83, 89% of the rest; on boards and settings not used for the fit 10 products hold 82%. At W=4 and 5 with one known piece 10 products hold 91 to 93% of the rest.

`ten_rank.sh` plays with it: six pieces searched, each last board known only by R numbers. Seeds 2001 to 2100, paired. Only seed 99 was looked at (R=41: 161 pieces, R=1: 182). Registered, share of the gap between R=1 and the full judge:

13. R=6 closes 50 to 75%, R=11 at least 75%, R=21 at least 90%. Prediction 4 is refuted if R=21 closes less than 90%.
14. The averages of stage 2 use 28 to 70 settings. With four times as many, `h1`, `h0` and `-4` change by less than 1 point each, and `h0` still costs more than `-4`. If not, the refutation of predictions 8 and 9 was an artefact.

## Results (2026-12-31 12:50 UTC)

Predictions 1, 2, 5, 10, 11, 12 and 14 hold. 3, 4, 8 and 9 are refuted. 7 missed its range without reaching its refutation line. 13 holds for R=6 (57%) and fails for R=11 (65%) and R=21 (64%). Numbers in README.md.

The second reading of the narrow tables (stage 3) came after the ten-column result, so only the new widths (predictions 11 and 12) count as a test of it.
