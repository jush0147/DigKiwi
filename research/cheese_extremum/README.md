# 同一套七袋規則，100L 可以恰好要 115 鎖，也可以至少要 272 鎖

本研究把挖洞所需的方塊數拆成兩個問題。第一個問，容許挑選合法片序與洞序時，七袋供應下界能否真的達到。第二個問，固定洞序後，單靠洞的位置就能迫使玩家多花幾鎖。兩題都得到有逐鍵見證的精確答案。

| 已證結論 | 可以選擇的條件 | 證據 |
|---|---|---|
| 100L 最少 **115 鎖**，最後盤面全空 | 片序、洞序。只需一次 Hold | [下界與構造](EXTREMA.md) · [495 鍵](evidence/best100.jsonl) |
| 每種首袋都能接到 115 鎖 | 給定首袋後選前六洞。第七洞以後及第二袋以後對全部首袋固定 | [兩套落點](EXTREMA.md#任意首袋的共同接點) · [5,040 個前綴](evidence/openings.tsv) |
| 100 洞按 1、0 交替，最少 **272 鎖** | 僅能選片序。下界甚至容許全知、任意片種與不可達落點 | [53 個狀態的下界](DELETION.md) · [1,154 鍵](evidence/alternating100.jsonl) |
| 任何長度都有同時達到各前綴供應下界的無限序列 | 把 100 改為正整數，其他局部規則沿用 | [週期與空盤分類](EXTREMA.md) · [可串接區塊](evidence/blocks.txt) |

這些是合法輸入序列集合上的極值。兩條 100L 路徑都經原庫 `block-stacker` 逐鍵重播，採用指定片序與洞序。沒有找到對應的 PCG 或 Alea 種子，沒有連線遊玩，也沒有計入重力、鎖定延遲及真人輸入時間。272 是**該洞序**的最優值。尚無真實規則對全部洞序的 272 上界。

## 在隨機開局上有多難

一項互補的[全資訊實驗](SAMPLING.md)先保證第 17 袋的 O 夠晚，再抽 16,777,216 組獨立流模型的模擬輸入。即使放寬移動，能在前 12 洞維持每顆非 O 都挖洞的只剩 4,468 組，最遠 20 洞。兩百萬狀態上限及高度上限均無觸發。零通過不等於機率為零。構造還給出一個正機率事件，並可用只依賴公開資訊的規則執行。

## 從哪裡接續

基準為 [main 295e1c0b](https://github.com/jush0147/DigKiwi/tree/295e1c0b93d11b60bf6ba1d4696e2a8b4531af92)。這個目錄包含自己的程式、鎖檔與資料。沒有改寫原有研究、引擎、模型或部署流程。

* [Reserve 幾何研究](https://github.com/jush0147/DigKiwi/blob/baa14b1c/research/reserve/GEOMETRY.md)給出了 115 的必要條件、前五洞覆蓋及 Lift。這裡回答全局可達性。任意首袋構造用到 240 種六洞，沒有聲稱是最少組數。
* [Bag-cap 證明](https://github.com/jush0147/DigKiwi/blob/5e4c425e/research/bag_cap/PROOF_zh_TW.md)與 [Combo](../../deploy/BOUND.md)提供來源二選一、殘片及保守投影的背景。本研究的洞序下界把準備手完全移出狀態，只對消失的普通行逐格收費。
* [數學結構研究](https://github.com/jush0147/DigKiwi/blob/4a79cde3/research/math_structure/REPORT_zh_TW.md)列出十種挖洞朝向、柱阻與幾何鏡像限制。[First Principles](https://github.com/jush0147/DigKiwi/blob/c21080be/research/first_principles/REPORT.md)量測全資訊與有限預覽的差距。本研究分開處理構造、鬆弛下界及機率。
* [規則核對](../wp_jstris_rules/REPORT.md)、[公開觀測](../../docs/decision.md)、[Stacker](../../block-stacker/src/stacker.rs)、[隨機模型](../../block-stacker/src/random.rs)、[形狀](../../support/guideline.json)是實作依據。原有 [Flux 159](../neon_baseline/results/15818451016100473251.jsonl.gz) 用於測試狀態支配。其 100 個洞序前綴全部同值，展開數從 639,882 降到 17,367。該鬆弛在這局只給 107 鎖，弱於七袋供應界。

## 重現

從倉庫根目錄執行。使用 Bash、Python 3.10 以上標準庫、支援 128 位整數的 g++ 及穩定 Rust。實測 Linux x86-64、Python 3.12.14、g++ 14.2、Rust 1.90.0。首次 Cargo 建置需要已快取的依賴或 crates.io 連線。

```sh
cd research/cheese_extremum
bash verify.sh
bash verify.sh --full
```

第一條驗證指令會重建所有路線、窮舉首袋、重算三列模型、彙總封存抽樣、在 Rust 重播並逐檔比較，最後執行五項獨立檢查。加 `--full` 則重抽兩組各 128 批，每組四個 CPU 程序。兩種模式都寫進忽略追蹤的 `target/`，保留 `evidence/`。請依序執行，因為兩者共用編譯輸出。只查既有逐鍵證書可執行以下命令。

```sh
cargo run --release --locked -- evidence/*.jsonl evidence/openings.tsv
```

[重播摘要](evidence/verified.txt)記錄各局鎖數、按鍵數、普通消行數、殘格與最高普通堆疊。JSONL 第一列列出洞與完整袋，後面各列包含鎖前公開觀測、按鍵、落點、清行數及鎖後普通行。洞序按挖掘順序，盤面按從底到頂的順序。欄 0 在左，對應最低位元。

## 還有什麼不知道

1. 最壞洞序的真實最優值是否超過 272？三列鬆弛已達自身極限，繼續解這題需要保留準備手的形狀或可達性。
2. 能否讓首袋任意的共同接點同時容納更多第二袋，或讓更少六洞序列覆蓋全部首袋？
3. 在典型盤面上，能否以少量額外狀態保留準備手的跨行關係，並維持子集合支配？這會比單純加深現有鬆弛更有希望。現有結果沒有估計 159 或 161 鎖的成功率。
