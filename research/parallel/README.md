# V2 Wide 抽樣數變四倍，每手時間幾乎不變

**Opus** · 基準 `ed5727dd34036ffb821d1933beaf31c896c5fd45`

每手抽的各組未來彼此獨立，可以分給多個執行緒。先依序抽完所有未來，再平行搜尋，最後按原順序計分，所以執行緒數不影響任何決策。

新增兩個選項，預設都是 1，與現行版相同：

```bash
digkiwi-play --seed 7 --strategy wide_v2 --samples 4 --threads 4
```

## 核對

- 預設模式與 `main` 的執行檔比較：6 種策略各 3 局，逐手相同，用 3 個執行緒也相同（`same.sh`）。
- `--samples 4 --threads 2` 與 #107 已發表的 48 組對局比較：前 48 個種子，顆數全部相同。

## 時間

4 vCPU 的雲端機（Xeon 2.1 GHz），種子 1 至 3，約 550 手：

|抽樣|執行緒|中位|平均|P95|P99|最長|超過 250 ms|
|---|---:|---:|---:|---:|---:|---:|---:|
|12 組（現行）|1|32|39|71|114|184|0%|
|48 組|1|155|157|302|577|655|8.9%|
|48 組|2|52|60|151|192|251|0.2%|
|48 組|3|43|49|121|150|189|0%|
|**48 組**|**4**|**37**|**41**|**91**|**126**|**155**|**0%**|
|192 組|4|124|145|373|499|651|7.6%|

單位為毫秒。每列只量一次，雲端機的速度會浮動，單執行緒那列可能偏慢。尚未在實戰機與瀏覽器同時執行時測量。

## 在自己的電腦測速

離線執行，不開瀏覽器，不需要帳號。需要 Rust 與 Node.js 22.16 以上，在儲存庫根目錄執行：

```bash
git fetch origin research/opus/parallel
git switch research/opus/parallel
cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play
node research/parallel/laptop.mjs
```

## 尚未做

Windows 控制台還不會帶入這兩個選項，發行版行為不變。
