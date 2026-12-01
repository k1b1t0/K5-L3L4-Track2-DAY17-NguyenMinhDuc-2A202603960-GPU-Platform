# S1 · Optimise (`Tesla T4`, 4 CPU cores)

| Tag | Sửa gì | Train (img/s) | Infer (img/s) | Infer p95 | Cold | Agreement | File |
|---|---|---:|---:|---:|---:|---:|---|
| `baseline` | `BATCH=16`, `INFER=16`, `WORKERS=0` | 738 (1.00×) | 1,737 (1.00×) | 4.23 ms | 0.18s | 1.000 | [`bench_baseline.json`](../../results/s1/bench_baseline.json) |
| `batch` | `BATCH=128`, `INFER=256` | 1,533 (2.08×) | 2,583 (1.49×) | 24.16 ms | 0.26s | 1.000 | [`bench_batch.json`](../../results/s1/bench_batch.json) |
| `workers` | `NUM_WORKERS=2`, `pin_memory=True`, `persistent_workers=True` | 2,497 (3.38×) | 4,344 (2.50×) | 26.71 ms | 0.40s | 1.000 | [`bench_workers.json`](../../results/s1/bench_workers.json) |
| `workers8` | `NUM_WORKERS=8` *(không giúp ích)* | 2,317 (3.14×) | 3,958 (2.28×) | 29.51 ms | 0.75s | 1.000 | [`bench_workers8.json`](../../results/s1/bench_workers8.json) |
| `amp` *(exported)* | `NUM_WORKERS=2` + `autocast(float16)` + `GradScaler` | **3,050 (4.13×)** | **5,109 (2.94×)** | **10.28 ms** | **0.46s** | **1.000** | [`bench_amp.json`](../../results/s1/bench_amp.json) |

- `baseline`: profiler thấy `data_wait = 5.94 ms`, `compute = 16.40 ms` → nghẽn cả data CPU lẫn batch nhỏ.
- `batch`: tăng `128/256` → GPU đỡ đói tải, train `738 → 1,533 img/s`, infer `1,737 → 2,583 img/s`.
- `workers`: `NUM_WORKERS=2` + pinned/persistent → `data_wait` giảm `5.94 → 0.28 ms`, train lên `2,497 img/s`, infer `4,344 img/s`.
- `workers8` (không giúp ích): Kaggle chỉ có 4 CPU cores → 8 workers gây tranh chấp CPU, train tụt `2,497 → 2,317`, infer tụt `4,344 → 3,958`, cold start tăng gần gấp đôi (`0.40s → 0.75s`).
- `amp`: `data_wait` đã hết (`0.28 ms`), compute là nút thắt chính → FP16 Tensor Core đưa train lên `3,050 img/s` (`4.13×`), infer `5,109 img/s` (`2.94×`, `p95 = 10.28 ms`, `agreement = 1.000`).
