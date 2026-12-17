# DigKiwi 經審查的共同模擬環境

後續研究從 `research/kiwi-neon-baseline` 分支開始。[Neon 的修正提交](https://github.com/jush0147/DigKiwi/commit/1462a11b915f158e1dcd6ebe337dd9105810854e)直接接在 [4 PPS 成果](https://github.com/jush0147/DigKiwi/commit/13032b3bca7cb21aea124cf44dc84d999ab0d776)之後。本分支沿用修正提交中的 Rust 程式碼、規則表、策略與權重。所有結果來自離線 CPU 模擬，Current、Hold、Next-5 的資訊限制不變。

**完整回歸測試重用了原有 300 個種子。** 三種策略合計 900 局，其中 863 局的終局狀態、鎖定顆數與挖掘行數完全相同。另有 36 局行數改變，1 局由頂出變為打滿 161 顆。這批資料用於量測修正的影響，不能當成新的盲測樣本。

[Neon 完整報告](../bounded_audit/REPORT.md) · [統計摘要](results/summary.json) · [逐局差異](results/paired.csv) · [物理重播](results/physics.json) · [修正版原始紀錄](results/corrected.zip)

## 採納的修正

| 範圍 | 修正與核對 |
| --- | --- |
| SRS | [搜尋器的形狀表](../../support/test/srs-shape-table.json)與[模擬器規則](../../support/guideline.json)把 I 順時針 1→2 的第 5 個踢牆統一為 `(dy, dx) = (-1, 2)`。修正前只有模擬器改對。Rust 測試檢查七種方塊、四個方向的正轉、反轉與 180°。 |
| [FinesseFinder](../../blockfish-engine/src/finesse.rs) | 從實際生成高度找路，生成格與第 19 列重疊時提高一列。同一狀態保留首次找到的回溯連結，避免被較長路徑覆蓋。 |
| [Stacker](../../block-stacker/src/stacker.rs) | 每次鎖定前只能 Hold 一次，頂出或無當前方塊時拒絕交換。`config()` 保留首袋及獨立亂數流設定。 |
| [Bound](../../blockfish-engine/examples/bounded.rs) | 保留原公式。單洞且相鄰洞位不同，每手最多挖一行，O 無法挖垃圾。剩 B 手至多取用 B+1 顆來源，假設殘袋非 O 優先，可得安全上界。獨立參考公式的 28,575 組邊界測試全部通過，重播也核對了實際 Rust 輸出的每手上界。 |

## 兩個控制案例

- **Flux** 在 `15818451016100473251 uniform 161 on margin` 仍以 159 顆完成。與[原紀錄](../flux/evidence/159.tsv)逐手核對，159 手盤面及選定落點完全一致。119 手按鍵路徑改變，總按鍵含 Hold 與 HD，由 1,011 降至 729，減少 27.9%。Neon 提到的 1 筆 `selected` 差異只在第 17 顆的評分，從 −447 到 −522。重播已通過原 Runner 的 audit。
- **Tilt** 在 `7458803121814958063` 的第 104 顆（`turn=103`），用 `Hold, CCW, Left, Left, Left, HD` 把 I 直放到第 0 欄，頂線保持空白。修正前第 109 顆後頂出，現在能打滿 161 顆，兩版都挖了 38 行。該異常發生在原本的 Bound 停損點之後。

## 修正前後的 4 PPS 比較

使用原有 `reject` 首袋設定及相同種子與順序。每策略 300 局都從頭重跑到第 161 顆或提前終止。每局開場 3 秒，鎖定間隔取 250 ms 與實測時間加觀測及按鍵成本的較大值。原時段固定 180 秒、最多五局、使用 Bound。

| 策略 | 平均行數，舊 → 新 | ≥90 行，舊 → 新 | 終局改變 | 完整時間預算，舊 → 新 | 修正後達標時段 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flux | 83.21 → 83.23 | 7 → 7 | 15/300 | 299 → 299 | 0/60 |
| Kite | 85.80 → 85.79 | 26 → 24 | 13/300 | 285 → 284 | 0/60 |
| Tilt | 85.34 → 85.31 | 23 → 24 | 9/300 | 282 → 283 | 0/60 |

Kite 平均仍比 Flux 多挖 2.57 行。單局行數最多相差 9 行。共 69 局的選定動作出現分歧，29 局的首次 Bound 停損點改變。修正後的 144,900 手以 Neon 的獨立物理重播核對，落點差異及被忽略的輸入均為 0。時段差異也受主機負載影響，減少按鍵不等於可以超過 4 PPS。三組仍無命中，不能推論極端成功率的優劣。

CSV 的 `seed` 請以文字匯入。`first_changed_choice` 是兩版選定的方塊、位置、旋轉或 Hold 第一次不同的零起算手次，排除單純的評分和按鍵差異。`old_bound` 和 `new_bound` 為第一次不可能達標時已鎖的顆數。壓縮檔的 `manifest.json` 內含引擎版本、兩個執行檔及各紀錄的 SHA-256。獨立物理重播使用 [jstris-replay-reconstructor](https://github.com/jush0147/jstris-replay-reconstructor/tree/35eb0f574f327bdd939210157088e146eb7af25b) 的方塊資料與 Neon 的重播器，本次由整合方執行。

## 已完成的配對試跑如何銜接

先前配對試跑已結束，沒有背景篩選工作要接續。我保留[原始試跑 ZIP](pilot/legacy-13032b3b.zip)，從乾淨的 `1462a11b` 副本重新建置同一套試跑工具，另存[修正版輸出](pilot/corrected-1462a11b.zip)與[版本比較及雜湊](pilot/version-comparison.json)。兩次皆用 `uniform`。

| 樣本 | 舊版本 | 修正版 | 交叉重跑 |
| --- | --- | --- | --- |
| 原第 0 批第 0 份，8,192 個連續開局 | 首關 Flux / Kite / Tilt 通過 669 / 740 / 740 | 671 / 742 / 742 | 兩版通過第 42 顆門檻的聯集是相同 13 局，39 次重跑中有 3 次挖掘行數不同。 |
| 舊 Flux 篩出的 245 局 | 第 112 顆門檻通過 245 / 14 / 14 | 237 / 14 / 14 | Kite 或 Tilt 通過的 21 局相同，兩者交集 7 局。63 次重跑有 2 次行數不同。 |

修正版的兩組交叉重跑均無達標。原 159 種子仍通過 Flux 全部門檻，Kite、Tilt 在第 15 顆止步。修正版試跑的 `summary.txt` 會顯示 `Flux match False`，這項比的是各關通過人數與舊批次是否一樣。抽樣雜湊仍全部相符。此試跑用來診斷落點與篩選差異，候選樣本無法估計一般開局勝率。

要核對試跑，先將舊 ZIP 解壓到獨立目錄。依內附 README 的重跑指令，在 `1462a11b` 副本內加入解壓出的兩個 Rust example，將五個 Python 檔複製到全新的工作目錄。最後的 `cmp` 應指向**修正版** ZIP 的 `comparison.csv` 和 `ref_check.csv`。原始兩種來源、兩個版本的資料都不能串接成同一批盲測。

## 如何重現與接續

從儲存庫根目錄執行。測試環境為 Linux x86-64、Rust 1.100.1、Python 3.12.14。建議分開建置舊版和修正版，避免誤用留下的執行檔。

```sh
git clone --single-branch --branch research/kiwi-neon-baseline https://github.com/jush0147/DigKiwi.git
cd DigKiwi
export CARGO_TARGET_DIR="$PWD/target/neon"
export RUSTFLAGS="-C target-cpu=native"
cargo build --release --locked -p blockfish --features bounded --bin digkiwi-hunt --example bounded
B="$CARGO_TARGET_DIR/release"
D=research/neon_baseline
python3 -B research/flux/recheck.py "$D/results" "$B/digkiwi-hunt" 15818451016100473251
python3 -B research/bounded_audit/reverify_after_fixes.py
python3 -B research/bounded/test_budget.py
cargo test --release --locked -p block-stacker
J1_DIR="$PWD/research/astra_joint/data" cargo test --release --locked -p blockfish --features split-study \
  --lib --bin digkiwi-hunt --example bounded --example split_study -- --include-ignored
```

[直接下載 729 鍵重播](results/15818451016100473251.jsonl.gz)。[原 1,011 鍵重播](../flux/evidence/15818451016100473251.jsonl.gz)需搭配原版程式才能逐鍵重現。Neon 原驗證的輸出保留在 [bounded_audit/results](../bounded_audit/results/)。兩支審查工具改用相對路徑和環境設定，可直接從其他機器執行。

以下指令先重算修正版存檔，之後可選擇用外部幾何資料驗證全部動作。

```sh
WORK=$(mktemp -d)
python3 -B "$D/verify.py" "$D/results/corrected.zip" "$WORK/tables"
cmp "$WORK/tables/paired.csv" "$D/results/paired.csv"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$WORK/reconstructor"
git -C "$WORK/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$WORK/reconstructor"
python3 -B "$D/verify.py" "$D/results/corrected.zip" "$WORK/tables" --independent
cmp "$WORK/tables/physics.json" "$D/results/physics.json"
```

[重新收集](collect.py)會先檢查 159 顆與 Tilt 高盤面，再以四個 CPU 程序重跑 900 局。計時會隨硬體與負載而變化。這一步不產生新種子。

```sh
python3 -B "$D/collect.py" "$B" "$WORK/repeat.zip"
python3 -B "$D/verify.py" "$WORK/repeat.zip" "$WORK/repeat" --independent
cmp "$WORK/repeat/paired.csv" "$D/results/paired.csv"
```

### 後續研究的版本邊界

1. 修正前的 4 PPS 盲測、粒子估計與時間統計均留在 [bounded/results](../bounded/results/)。只用舊版執行檔重播舊按鍵。修正後的同種子回歸只寫入新的 ZIP 與報表。這次沒有重估粒子模型，也沒有重跑 3,355 萬個開局。
2. 下一輪策略先凍結程式、權重與篩選規則，再從該提交乾淨建置兩個執行檔。正式使用 [run.py](../bounded/run.py) 抽取新種子，輸出至空目錄。新資料標為 `bounded-random-v2`，記錄提交、執行檔、規則表、物理、FinesseFinder 與時鐘雜湊。舊版的 [report.py](../bounded/report.py) 相容入口保留原歸檔，修正版抽樣必須與分析端環境吻合。每批使用獨立的輸出目錄。
3. `uniform` 與 `reject` 對相同 seed 可能產生不同出塊，禁止以數字相同就當作同一條軌跡。正式 4 PPS 試驗使用 `reject`。實戰限制仍包括不同 PRNG、重力、鎖定延遲、按鍵處理和平台規則。沒有連線操作或上傳 Jstris 成績。
