# 完整 9L 的替代落點穩定性

前一輪的局面排序器在新入口平均多用 0.625 顆，兩個退步個案只改第二手就各多用四顆。本輪先量替代手本身在獨立未知後續中的價值，結果用來決定這類經驗能否當訓練訊號。[前輪完整對照](../finite9_divergence/REPORT.md)

## 固定候選，再驗證

每組八個完整九列入口，fresh9 和 cap9 各半。複驗組沿用前輪獨立診斷的局面與四條篩選後續。每個入口可能有多個局面，先以篩選平均顆數差挑一個替代手。新入口組先用有界全資訊見證挑分歧局面，優先選最早出現且進入原搜尋第 2、3 位的落點；缺少合適見證時，走固定的一般局面規則。每個新入口在該局面比較 BC-4 原首選與最多兩個次選，各用四條條件式七袋後續。候選按平均完賽顆數差挑定，篩選時至少平均省 0.5 顆才算達門檻。

序列取樣、局面、先前按鍵與固定的兩個候選都可追溯。凍結清單之後，每個可用的入口在 24 條未參與篩選的後續中做成對驗證，包括未達篩選門檻的候選。固定該手後，雙方都交給相同的合法 BC-4，從當下觀測重新規劃，直到原九列全清。每個樣本共用相同後續，保留空 Hold 的新曝光。這項測試估的是該局面改一手、同一合法續局策略下的條件效果。

預先設定的研究門檻要求平均至少省 0.5 顆、95% 配對 bootstrap 區間上端低於零、完賽率無下降，且 24 條中多用至少三顆的次數至多兩次。另外列出單尾符號檢定與 Holm 校正。信賴區間描述所測的條件後續和抽樣不確定性。固定局面的區間不等同完整入口的泛化，尾端率另列精確單側 95% 上界。

## 結果

16 個入口均產生一個可測候選，384 組成對續局的兩臂均完成九列。下表只列通過四條後續初篩的候選，負值表示省顆。

| 組別 | 初篩達標 | 篩選平均顆數差 | 獨立驗證平均顆數差 | 同時通過驗證 |
| --- | ---: | ---: | ---: | ---: |
| 舊入口複驗 | 4／8 | −1.188 | −0.094 | 1／4 |
| 全新入口 | 1／8 | −0.500 | +0.042 | 0／1 |

複驗組四個過初篩的候選，在新後續的平均顆數差是 −0.094，按入口與後續分層重抽的區間為 [−0.542, +0.375]。初篩多數高估收益。新入口唯一過篩的 cap9 候選在另外 24 條變成平均多用 0.042 顆，其中 8 勝、5 平、11 負。把未過篩候選也計入，新入口的候選平均多用 1.563 顆。這個平均描述把每個固定候選都試走一遍，實際篩選政策只會在開門檻時用它。

舊入口的 fresh9 `9396201789` 通過原先完整門檻，第二手平均省 0.583 顆，12 勝、9 平、3 負。另一個 cap9 `9418726361` 被四條初篩漏掉，原先只量到省 0.25 顆。相同第三手在 24 條新後續平均省 1.208 顆，17 勝、6 平、1 負，95% 配對區間 [−1.667, −0.708]，Holm 校正後的單尾符號檢定 `p = 0.00116`。兩個候選均未觀察到多用三顆以上，但在 24 條零事件下，這種退步概率的精確單側 95% 上界仍是 11.7%。

探索性分析把同一批 24 條驗證後續重新分成篩選與互不重疊的驗證子集。四條通過篩選的分割，有 51.4% 在其餘後續仍平均省至少半顆。八條與十二條的比例分別是 60.7% 和 68.7%。這使用固定候選與同一批有限後續，重分割並非新的獨立局面。結果可作為選擇下輪篩選成本的參考。

### 再獨立複驗兩手

主驗證完成後，按入口類型各選一個達到平均收益、區間、完賽與退步次數條件的候選。這次承認四條初篩的漏網候選。第二份清單凍結同樣兩手，使用另一批各 24 條互不重疊的後續。

| 固定局面 | 第一批 24 條差值 | 再一批 24 條差值與 95% 區間 | 再複驗勝／平／負 | 再複驗通過半顆門檻 |
| --- | ---: | ---: | ---: | --- |
| fresh9 `9396201789` 第二手 | −0.583 | −0.458 [−0.792, −0.167] | 9／14／1 | 否 |
| cap9 `9418726361` 第三手 | −1.208 | −0.708 [−1.292, −0.125] | 14／4／6 | 是 |

兩手在再複驗仍平均省顆，48 組配對均完賽，且兩手各自皆無多用至少三顆的樣本。fresh9 的平均收益落在半顆門檻附近。cap9 兩批均達驗證條件，雖然四條初篩未選中。再複驗的 Holm 校正符號檢定分別為 0.0215 與 0.0577；cap9 的顆數差區間支持平均收益，勝負次數的檢定則較弱。兩者都只在已固定的局面與續局策略下檢驗。

本輪找得到可跨後續複驗的單手改善，也看得到短篩選的誤判。新的八個入口尚未產生通過完整門檻的替代落點。後續可用這兩個正向局面及高代價負例校準候選，再用較大的未見來源組檢查發現率。擴充低顆數路徑時應保留原首選、獨立配對差與退步幅度。這輪的條件驗證尚未建立完整 9L 策略的收益。

## 重現

Rust 1.85、Python 3 和 NumPy，純 CPU，最多四個 worker。每個驗證局面分四批，每批六條後續，候選清單的 SHA-256 記在每批。所有資料皆經 DigKiwi 模擬器的合法性稽核，官方網頁客戶端仍未認證。

```sh
RUSTFLAGS='-C target-cpu=x86-64-v3' cargo build --release --locked -p blockfish \
  --features block-stacker,research-profile --example full_cheese
export OPENBLAS_NUM_THREADS=1
python3 research/finite9_stability/study.py teacher /tmp/9l-stability-teachers --jobs 4
python3 research/finite9_stability/study.py screen /tmp/9l-stability-teachers /tmp/9l-stability-screen --jobs 4
python3 research/finite9_stability/study.py freeze /tmp/9l-stability-screen /tmp/9l-stability-selection.json
python3 research/finite9_stability/study.py validate /tmp/9l-stability-selection.json /tmp/9l-stability-validation --jobs 4
python3 research/finite9_stability/study.py summarize /tmp/9l-stability-selection.json \
  /tmp/9l-stability-validation > /tmp/9l-stability-summary.json
python3 research/finite9_stability/study.py freeze-confirmation /tmp/9l-stability-selection.json \
  /tmp/9l-stability-summary.json /tmp/9l-stability-confirmation.json
python3 research/finite9_stability/study.py validate /tmp/9l-stability-confirmation.json \
  /tmp/9l-stability-confirmation --confirmation --jobs 4
python3 research/finite9_stability/study.py summarize /tmp/9l-stability-confirmation.json \
  /tmp/9l-stability-confirmation --confirmation
```

教師、初篩、主驗證、追加複驗分別使用 189.68、92.54、815.45 與 70.74 CPU 秒。74 項 Rust 測試通過，開關分析功能的範例均通過編譯。重算可直接讀取壓縮 JSONL。固定來源、資源上限、選擇與驗證門檻均在設定檔。[設定](plan.json) · [資料](data)
