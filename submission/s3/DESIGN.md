# LogiX-VN Parcel Image Classifier (`design.yaml`)

## 1. Ứng dụng và tải
- 100 trạm phân loại kiện hàng dùng ResNet-18 (64×64): `Camera → api-ingress (decode) → Queue → gpu-classifier (T4 FP16) → PLC`.
- `peak_rps = 5,000` (100 trạm × 50 kiện/s giờ cao điểm tối), `peak_to_avg = 4` (avg 1,250 rps), `slo_p95_ms = 250 ms` (kịp kích hoạt cần gạt băng chuyền).

## 2. Nút thắt ở đâu
- `api-ingress` (mạng): **IO-bound** — S2 `W3` đạt `7.75×` với `threads` / `7.66×` với `async`.
- Decode/resize ảnh Python: **CPU-bound** — S1 `workers` giảm `data_wait` `5.94 → 0.28 ms`; S2 `W1` có Amdahl $s \approx 0.65$ nên không nhồi quá nhiều process trên ít core.
- Inference ResNet-18: **GPU-bound** — S1 `amp` trên T4 đạt `X_gpu = 5,109.06 img/s`, `p95 = 10.28 ms`, `T_cold = 0.4626s`.

## 3. Sizing (non-LLM, ResNet-18 < 50 MB VRAM)

| Tầng | Bound | $\lambda$ | Share | $X$ (rps) | $\rho$ | `replicas_peak` | `replicas_min` | $W$ (s) | Little $L = \lambda W$ | $T_{\text{cold}}$ | Headroom $\lambda T_{\text{cold}}$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `api-ingress` | `io` | 5,000 | 1.0 | 1,000 | 0.70 | **8** | 2 | 0.020 | **100.0** | 3.00s | 15,000 req |
| `gpu-classifier` | `gpu` | 5,000 | 1.0 | **5,109.06** | 0.70 | **2** | 1 | 0.0103 | **51.5** | **0.46s** | **2,313 req** |

## 4. Kiến trúc
- Luồng: `Cameras (5,000 rps) → Service → Deployment api-ingress (2..8, scale concurrency) → Queue (parcel_queue_depth) → Deployment gpu-classifier (1..2, scale KEDA queue_depth) → PLC`.
- Không dùng CPU HPA: S2 cho thấy `policy_cpu` cho `p95 wait = 210s` (`cost = 49,374.4`) vs `policy_queue` `p95 wait = 3s` (`cost = 628.6`).

## 5. GPU
- Dùng **NVIDIA Tesla T4** (`1` GPU/replica, `dedicated`, tối thiểu 1 / tối đa 2 GPU).
- Chọn `dedicated` thay vì time-slicing/MPS (tránh jitter làm vỡ SLO 250 ms; T4 không có MIG).
- Dùng chung nhiều team: dùng **Kueue** chia `prod-serving-queue` (priority cao, preempt được) và `dev-batch-queue` (borrow khi nhàn rỗi).

## 6. Manifest (`submission/s3/manifests/`)
- [`01-gpu-deployment.yaml`](manifests/01-gpu-deployment.yaml): `Deployment` `gpu-classifier`, `nvidia.com/gpu: 1`, `readinessProbe` (`/readyz`), `livenessProbe` (`/healthz`).
- [`02-gpu-service.yaml`](manifests/02-gpu-service.yaml): `Service` `ClusterIP` port `80 → 8000`.
- [`03-gpu-keda-scaler.yaml`](manifests/03-gpu-keda-scaler.yaml): KEDA `ScaledObject` scale `1..2` theo `sum(parcel_queue_depth)` ngưỡng `2500`.

## 7. Khi nó hỏng
- **Burst camera vượt tải khi pod 2 đang cold start:** detect `queue_depth > 25000` hoặc `p95_wait_s > 2.0` → giữ 1 replica warm headroom bằng ngưỡng queue sớm + shed request audit ưu tiên thấp.
- **Ảnh JPEG hỏng/quá khổ làm treo decode `api-ingress`:** detect `decode_error_rate > 1%` hoặc `worker_loop_lag_ms > 100` → giới hạn payload `2MB`, timeout decode `50ms`, đẩy frame lỗi sang DLQ.
- **GPU OOM / CUDA hang:** detect `readinessProbe /readyz` fail hoặc DCGM XID / throughput = 0 trong 10s → K8s rút khỏi Service Endpoints và restart pod.

## 8. Chi phí & phương án rẻ hơn
- On-demand T4 (`$0.526/h`): min **24.0 GPU-h/ngày** (`$12.62/ngày`), peak **48.0 GPU-h/ngày** (`$25.25/ngày`), **`$0.00012 / 1,000 requests`**.
- Rẻ hơn: dùng **TensorRT INT8** (tăng ~2× throughput, giảm còn 1 GPU) hoặc **Spot T4** (~`$0.18/h`, rẻ hơn ~65%) cho replica 2; cái giá: INT8 cần calibrate lại tránh tụt accuracy, Spot có thể bị thu hồi giữa giờ cao điểm.
