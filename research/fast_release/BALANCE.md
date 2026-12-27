# 極速挖掘留下的普通格，有多少可以避免？

Astra 1 · [正式配對測試](README.md) · [資料](extra/balance.csv) · [程式](balance.cpp)

以下問題在看過本輪盲測後形成，重用同一批盤面。這裡證明給定局面的有限步性質。各類型出現比例只能作為開發觀察。沒有重新用新策略跑盲測或更改原始成績。

## 從一個不能靠同分選擇解決的例子開始

![第 03 局的兩個首手。I 直插第 5 欄時，例示策略在 60 種後續成功 22 種，成功時留下 15 格。I 直放最右邊時，可在 10 種後續成功且只留下原來的 5 格。](first.svg)

[第 03 局](blind/03.jsonl.gz)已落 16 顆。可見普通格共 5 個。Current I，Hold Z，Next O J L I J。接下來三顆共有 60 種等可能排列。

- 只求九手內挖六行，最佳是 22/60。圖左策略先直插第 5 欄，22 種勝局都在第九手留下 15 格。
- 若在挖到第六行的當下要求普通格不增加，最佳是 10/60。圖右策略先把 I 直放最右欄。10 種勝局都在第九手留下 5 格。
- **只要求首手保有 22/60 的最佳機會，之後立刻解除限制，仍然沒有任何一種後續能同時達標且不增加普通格。** 若願意犧牲短期成功率，就必須現在做選擇。

圖中落點是各取一個有證書的策略，沒有主張每個最優解都以指定落點開始。兩個策略都在不知道三顆後續的情況下選第一手。

## 格數守恆與兩個目標

C 是垃圾上方所有普通格的數量。經 t 次落鎖，挖 d 行垃圾，消除 r 行普通行。每顆放入四格，每行垃圾消掉其中一格，每行普通行消掉十格。因此

**C(t) − C(0) = 4t − d − 10r。**

固定 t = 9 且剛好挖六行時，變化必為 10 的倍數。若在第六至第九手就挖到第六行，普通格不增加的條件依序是至少消掉 2、3、3、3 行普通行。這個條件只衡量格數，沒有保證洞位、形狀或後續容易操作。下文在**首次挖到第六行時**結算，和主測試統一在第九手拍照的時點有別。

令 W 表示九手內挖六行的成功機率。令 B 表示成功且當時 C 不增加的聯合機率。每次都在相同的可見資訊與同一套行動限制內最佳化。研究四個數值，英文欄位見 [逐盤資料](extra/balance.csv)。

| 欄位 | 計分 |
|---|---|
| win | W 的最高值 |
| original | 本輪已凍結策略實現的 B |
| tie | 先最大化 W，在所有達到最大值的策略中再最大化 B |
| hard | 直接最大化 B，允許犧牲 W |

每盤必有 original ≤ tie ≤ hard ≤ win。這提供一個精確拆解。凍結介入策略成功卻增加普通格的機率等於 win − original。其中 **tie − original** 可以透過同分選擇消除。**win − tie** 在堅持最佳 W 的前提下無法避免。若 hard > tie，還能多取得一些普通格不增加的成功機會，代價是降低 W。差值是機率差，改變策略可能會換掉勝局集合。

## 哪一手決定了代價？

令 Bⱼ 是只在前 j 手要求所選動作仍能達到當前資訊下最佳 W，之後釋放限制，能取得的最高 B。要求動作保有最佳後續的可能，不要求真的採取那個後續。B₀ = hard，B₁、B₂ 是資料中的 one、two。

**前三手之後，B₃ 必等於 tie。** 三次落鎖後，最初未知的三個來源全都在預覽中。各個片序可獨立處理。若有同時滿足兩個條件的路徑，該路徑一定能達到最佳 W。若沒有，B 貢獻為零，仍可以補選最有利於 W 的走法。前三手內，每個資訊分組的 W 都有自身的最大值，各子組無法用超過最大值的表現補償另一子組的損失。因此保持整體 W 最大，等價於在所有有正機率到達的分組都選擇仍保有最佳 W 的動作。合併兩者即得 B₃ = tie。這個結論依賴目標在最後一次揭露後已無其他相關未知量。

[求解器](balance.cpp)保留完整盤面，不做投影或反向移動剪枝。終點回傳 W 和 B 的指示值。每一可觀測分組內以成功片序數計分，tie 比較有序對 (W, B)。Bⱼ 在前 j 手比較 (W, 子節點的 Bⱼ)，其後只比較 B。前三手之後可逐片序取聯集。已經有普通成功但仍可能改善 B 的片序不能提前丟掉。分開跑可操作與放寬移動兩種模型，五項最優值在全部 56 盤一致。兩個模型的 W 最優值相同才可利用集合包含關係比較同分上界。B₁、B₂ 在此處指各自模型內最佳動作的限制，兩模型算出的數字一致，沒有推論所有中間移動模型也相同。

| 56 個可分析盤面等權，含 20 個無解 | 平均機率 |
|---|---:|
| win | 36.73% |
| original | 22.62% |
| tie | 29.04% |
| hard | 30.07% |

在 36 個有解盤面裡，9 個同分選擇可改善 B，10 個即使最佳同分選擇仍必須承受一些增加格數的成功。兩類可以重疊。原來的 14.11 個百分點中，有 6.42 點可藉由同分選擇消除，7.68 點在最佳 W 下無法避免。四捨五入前相加相符。

只有以下 5 盤 hard > tie。分母是合法後續數，四欄數值為成功且不增加格數的片序數。開局編號從 0 開始。

| 開局 | 分母 | 自由 B₀ | 保留 W 一手 B₁ | 兩手 B₂ | 全程最佳 W 下的 B |
|---|---:|---:|---:|---:|---:|
| 03 | 60 | 10 | 0 | 0 | 0 |
| 05 | 120 | 112 | 98 | 98 | 98 |
| 08 | 120 | 20 | 10 | 10 | 10 |
| 09 | 14 | 3 | 3 | 1 | 1 |
| 30 | 60 | 5 | 1 | 1 | 1 |

第 09 局可以等一次揭露。兩個示例策略均先把 O 放在第 3 欄。下一顆新揭露的來源若是 L，優先保 W 的示例選擇換出 S 放在右側，優先保 B 的示例則換出 S 在左側挖洞。此局 W 的最高值是 14/14。即使只堅持兩手，B 就從 3/14 降至 1/14。

**後續研究建議**是先在同一個 W 約束下比較不同交接盤面，將普通格數與洞位可達性分開。這批數字只能證明同分空間存在，不能證明優先選低格數能改善第 24 手、完賽或破紀錄率。

## Reproduction and evidence

Run the [audit build](METHOD.md) first. Then use a fresh output directory.

~~~bash
python3 "$K/crosscheck.py" "$W/audit" "$W/extra"
bash "$K/balance.sh" "$W/audit"
python3 "$K/balance.py" "$W/audit" "$W/extra"
python3 "$K/figures.py" "$W/extra"
~~~

[Counts](extra/balance.csv) are exact integer numerators over n equiprobable extensions. [Summary](extra/balance.json) averages per position. [Alternative strategies](extra/alternative.gz) store lists in order tie, hard, one, two. Each row has a placeholder zero, word, moves and an empty reserve. [Terminal records](extra/terminations.gz) give start, required word prefix, moves, final ordinary cell count and keys. [Checker](balance.py) verifies nonanticipation, 1,477 distinct paths and 13,292 locks including the original policy, and verifies the mass equation. For one and two the traces witness the joint successes. Optimality of earlier choices is checked by the recursion, not the replay alone. [Crosscheck](crosscheck.py) is the separate differential test of the main study. Its timing column varies by run.
