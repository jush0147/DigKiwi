# 影子猜想的第一次試探

**Opus** · 探索，不是登記的實驗 · 猜想寫在 [#111](https://github.com/jush0147/DigKiwi/issues/111)

盤面取自寬 16 搜尋的最後一層，不只選中的那一個，共 100 萬個，最後 6 萬個留作測試。「價值」是目前最好的網路（圖案表加 Colab 的 1024、512、512、512、64）給的分數，不是真正的最佳值。

```bash
cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example limit
mkdir teach   # TABLES、BIG、BEST 是 batch 分支的 nets-self/small.bin、nn-1024-256-64/net.bin、gpu-1024-512-512-512-64/net.bin
for i in 1 2 3 4 5; do
  seq $((100*i+1)) $((100*i+4)) | limit TABLES+BIG teach TABLES teach/a$i.log 50000 16 4 0.7
  echo | limit TABLES+BEST says teach/a$i.log
done
python3 ablate.py 900    # 只給一部分資訊，能解釋多少
python3 tropic.py 30     # 幾個範本取最小，能解釋多少
```
