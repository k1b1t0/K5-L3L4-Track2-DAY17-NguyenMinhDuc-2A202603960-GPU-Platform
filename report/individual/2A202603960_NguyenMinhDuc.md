# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên
- Họ và tên: Nguyễn Minh Đức
- MSSV: `2A202603960` ([`submission/student.txt`](../../submission/student.txt))
- Lớp: K5 · L3/L4 · Track 2
- Email: nguyenminhduc2882005@gmail.com
- Link repo: https://github.com/k1b1t0/K5-L3L4-Track2-DAY17-NguyenMinhDuc-2A202603960-GPU-Platform
- Ngày học Day17: 01/12/2026
- Môi trường S1 (GPU): Kaggle Tesla T4 (15,360 MiB, `sm_75`), Driver `580.178.04`, CUDA `13.0`, PyTorch `2.11.0+cu130`, 4 CPU cores ([`env.json`](../../results/env.json)).
- Môi trường S2 (Laptop): Linux `7.2.15-1-omarchy`, 8 CPU cores, Python `3.15.2` ([`local.json`](../../results/local.json)).
- Nguồn S1: đo trực tiếp trên GPU thật Tesla T4 (không dùng fixture).

## 2. Tóm tắt cách làm
- S1: profile `baseline` thấy `data_wait = 5.94 ms` + batch nhỏ → tăng batch (`128/256`) → `NUM_WORKERS=2` (`data_wait` còn `0.28 ms`) → kiểm chứng `NUM_WORKERS=8` bị tụt → bật AMP `float16` đạt `3,050 img/s` train (`4.13×`) và `5,109 img/s` infer (`2.94×`, `agreement = 1.000`).
- S2: khóa `predictions.yaml` trước khi đo → chạy matrix 12/12 ô, scaling W1 (Amdahl $s \approx 0.65$), shard 6,000 kiện (`imbalance = 1.031×`) → replay `policy_queue` với `T_cold = 0.4626s` giảm `p95 wait` `210s → 3s` và cost `49,374.4 → 628.6`.
- S3: thiết kế **LogiX-VN Parcel Image Classifier** (`5,000 rps`, SLO `250 ms`), 2 tầng (`api-ingress` + `gpu-classifier`), 3 manifests K8s/KEDA.
- Đã xong CP1–CP5 (`14/14` status, `19/19` s3 check); chưa làm phần bonus.

## 3. Kết quả và bằng chứng

### S1 — GPU
- Tài liệu: [`STACK.md`](../../submission/s1/STACK.md), [`OPTIMISE.md`](../../submission/s1/OPTIMISE.md), [`s1.json`](../../results/s1.json).
- `baseline`: train `738 img/s`, infer `1,737 img/s`, `p95 4.23 ms` ([`bench_baseline.json`](../../results/s1/bench_baseline.json), [`profile_baseline_summary.json`](../../results/s1/profile_baseline_summary.json)).
- `batch` (`128/256`): train `1,533 img/s`, infer `2,583 img/s` ([`bench_batch.json`](../../results/s1/bench_batch.json)).
- `workers` (`NUM_WORKERS=2`): train `2,497 img/s`, infer `4,344 img/s` ([`bench_workers.json`](../../results/s1/bench_workers.json)).
- `workers8` *(không giúp ích)*: tụt còn `2,317` / `3,958 img/s` vì máy chỉ có 4 CPU cores ([`bench_workers8.json`](../../results/s1/bench_workers8.json)).
- `amp` *(exported)*: train `3,050 img/s` (`4.13×`), infer `5,109 img/s` (`2.94×`), `p95 10.28 ms`, `cold 0.463s`, `agreement 1.000` ([`bench_amp.json`](../../results/s1/bench_amp.json), [`profile_amp_summary.json`](../../results/s1/profile_amp_summary.json)).

### S2 — Cụm worker
- Tài liệu: [`predictions.yaml`](../../submission/s2/predictions.yaml) (commit `ff0e00d`/`5470b76` trước matrix), [`FINDINGS.md`](../../submission/s2/FINDINGS.md), [`s2.json`](../../results/s2.json).
- Bằng chứng: `demo_spawn.py` (commit `55293de`), [`matrix.json`](../../results/s2/matrix.json) (12/12 ô), [`scale_w1_processes.json`](../../results/s2/scale_w1_processes.json) ($s \approx 0.65$), [`shard.json`](../../results/s2/shard.json) (`imbalance = 1.031×`).
- Policy (seed `1165`, `cold_s = 0.4626s`): [`autoscale_cpu_sim.json`](../../results/s2/autoscale_cpu_sim.json) (`p95 210s`, cost `49,374.4`) vs [`autoscale_queue_sim.json`](../../results/s2/autoscale_queue_sim.json) (`p95 3s`, cost `628.6`).

### S3 — Thiết kế scale
- Ứng dụng: **LogiX-VN Parcel Image Classifier** — [`design.yaml`](../../submission/s3/design.yaml), [`DESIGN.md`](../../submission/s3/DESIGN.md) (trả lời đủ 8 câu hỏi).
- Manifests: [`01-gpu-deployment.yaml`](../../submission/s3/manifests/01-gpu-deployment.yaml), [`02-gpu-service.yaml`](../../submission/s3/manifests/02-gpu-service.yaml), [`03-gpu-keda-scaler.yaml`](../../submission/s3/manifests/03-gpu-keda-scaler.yaml).

## 4. Quyết định kỹ thuật
- Giữ `NUM_WORKERS=2` thay vì `8` (commit `3bcce6e`): `data_wait` đã giảm còn `0.28 ms`, tăng lên 8 gây nghẽn 4 CPU cores.
- Scale GPU bằng `queue_depth` thay vì CPU HPA (commit `55293de`, `3bcce6e`): giảm `p95 wait` từ `210s → 3s`, cost giảm `78.5×`.
- Dedicated 1 T4/pod (`replicas_peak = 2`): tránh jitter time-slicing để giữ SLO `250 ms`.
- Con số bảo vệ vấn đáp: **`X_gpu_img_s = 5,109.06 img/s`** (đo ở `results/s1/bench_amp.json` với `INFER_BATCH=256`, ảnh `64×64`, FP16 trên T4; nếu ảnh tăng lên `224×224`, throughput giảm mạnh và phải tăng `replicas_peak`).

## 5. Khó khăn và cách xử lý
- `NUM_WORKERS=8` trên Kaggle 4 cores làm chậm pipeline và tăng cold start (`0.748s`) → quay về `NUM_WORKERS=2`, giữ `bench_workers8.json` làm bằng chứng.
- Ban đầu replay S2 chưa có `T_cold` thật (`p95 14s`, cost `3,882.8`) → sau khi đo S1 trên T4 (`0.4626s`) đã replay lại và cập nhật `s2.json` (`p95 3s`, cost `628.6`).

## 6. Tự đánh giá
- `python run.py status`: **14/14**; `python run.py s3 check`: **19/19**.
- `python run.py grade`: **63/67** điểm script (ước tính công khai, `s1.train` báo `0/4` theo ngưỡng chưa hiệu chuẩn trong `grader/thresholds.py`) + **33 điểm TA chấm**; không làm bonus.
- Dùng trợ lý AI để rà soát và tóm tắt tài liệu; toàn bộ số đo và lệnh kiểm tra đều tự chạy và đối chiếu lại.

## 7. Tài liệu tham khảo
- Tài liệu lab: [`docs/s1-gpu.md`](../../docs/s1-gpu.md), [`docs/s2-cluster.md`](../../docs/s2-cluster.md), [`docs/s3-design.md`](../../docs/s3-design.md), [`RUBRIC.md`](../../RUBRIC.md).
- PyTorch AMP/DataLoader & KEDA Prometheus scaler docs.
