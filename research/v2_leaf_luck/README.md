# 扣除揭露運氣後，#105 仍未達顯著

**Opus** · [計畫](PLAN.md) · 事後重算，不取代 #105 的登記結論

|256 組配對|v2eval_35 − wide_v2|標準誤|
|---|---:|---:|
|原始顆數|−0.60 [−1.37, +0.17]|0.395|
|**扣除揭露運氣**|**−0.48 [−1.05, +0.09]**|0.296|
|運氣本身|−0.12 [−0.54, +0.29]|0.214|

- 重打 512 局，顆數與 `blind_256.csv` 全部相同，這也是對 #105 整局結果的獨立重現。
- 原始差距中約 0.12 顆是 v2eval_35 抽到的運氣較好。
- 變異剩 56.4%。區間仍含 0，**維持未定**。
- 若要把半寬縮到 0.3 顆，扣運氣後約需 960 組配對，用原始顆數約需 1,700 組。

限制：扣掉的只有揭露的運氣，係數由另一半種子擬合。盲測早已開封，這裡沒有新的對局。原始區間與 #105 的 [−1.37, +0.15] 略有出入，來自自助抽樣的亂數。

## 重現

```bash
cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example fair
research/v2_leaf_luck/run.sh PATH/TO/fair narrow.bin
python3 research/v2_leaf_luck/evaluate.py
```

`narrow.bin` 在 `research/opus/batch` 分支的 `research/batch/narrow.bin.gz`，解壓後 SHA-256 為 `99feee3635f9f9406cc7a5fe610bf70571a69f5df376f5c4b8cb1a32f2896701`。
