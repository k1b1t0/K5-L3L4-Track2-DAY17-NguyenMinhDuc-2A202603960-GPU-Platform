# S2 · Findings (`results/s2.json`, 8 CPU cores)

## 1. Dự đoán vs thực tế (`n_workers = 8`)

| Workload | `threads` (Dự đoán / Thực tế) | `processes` (Dự đoán / Thực tế) | `async` (Dự đoán / Thực tế) |
|---|---:|---:|---:|
| W1 (Python thuần) | 1.0 / **0.39×** | 6.0 / **1.26×** | 1.0 / **0.66×** |
| W2 (sha256 C) | 4.0 / **2.64×** | 5.0 / **2.43×** | 1.0 / **1.10×** |
| W3 (IO 60 ms) | 8.0 / **7.75×** | 8.0 / **6.78×** | 8.0 / **7.66×** |

- W1 `threads` (0.39×): chậm hơn tuần tự vì tranh chấp GIL + context-switch.
- W1 `processes` (1.26×): thấp hơn dự đoán 6.0× vì task quá ngắn, tốn overhead `spawn` + IPC.
- W2 `threads` (2.64×): C `sha256` nhả GIL nên chạy song song thật, nhanh hơn `processes` vì không tốn copy.
- W3 (6.78×–7.75×): khớp dự đoán vì IO-bound, `processes` thấp hơn chút do chi phí `spawn`.

## 2. Scaling W1 (`processes`) & Amdahl

- Số đo: `n=1` (3.15s, 1.00×), `n=2` (2.67s, 1.18×), `n=4` (1.97s, 1.60×), `n=8` (2.43s, 1.30×).
- Fit Amdahl $S(n) = 1 / (s + (1 - s)/n)$ ra **$s \approx 0.65$** (~65% là phần tuần tự + spawn/IPC, trần speedup $1/s \approx 1.54\times$; lên `n=8` tụt còn `1.30×` vì overhead lớn hơn lợi ích).
- Shard 6,000 kiện (`n=4`): `processed_once = 6,000`, `duplicates = 0`, `missing = 0`, `imbalance = 1.031×` ($\le 1.25\times$).

## 3. Policy A vs Policy B (`cold_s = 0.4626s`, seed `1165`)

| Policy | p95 wait | SLO violation | Worker-seconds | Scale changes | Tổng cost |
|---|---:|---:|---:|---:|---:|
| `policy_cpu` (HPA) | 210 s | 96.1% | 296.0 | 0 | 49,374.4 |
| `policy_queue` (của bạn) | **3 s** | **21.9%** | 525.0 | 6 | **628.6** |

- `policy_cpu` không scale nổi (`0` lần) khi burst đến → nghẽn queue, phạt SLO `49,374.4`.
- `policy_queue` bám `arr_ema` + `waiting/5s` + cooldown `max(30s, cold_s)` → giảm `p95 wait` `70×` (`210s → 3s`) và tổng cost `78.5×`.
