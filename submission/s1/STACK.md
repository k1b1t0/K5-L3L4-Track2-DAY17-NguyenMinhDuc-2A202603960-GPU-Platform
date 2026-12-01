# S1 · Stack (`results/env.json`)

- Stack: `Tesla T4 (15,360 MiB, sm_75, 4 CPU cores)` → `Driver 580.178.04` → `CUDA 13.0 / cuDNN 92700` → `PyTorch 2.11.0+cu130` → `lab/s1/pipeline.py`
- Wheel PyTorch CUDA mới hơn driver: báo `RuntimeError: The NVIDIA driver on your system is too old` / `cudaErrorInsufficientDriver`; lỗi ở ranh giới **CUDA Runtime (PyTorch) ↔ Kernel Driver (`libcuda.so`)**.
- Image chỉ build cho `sm_90` chạy trên T4 (`sm_75`): lỗi `CUDA error: no kernel image is available for execution on the device` vì GPU Turing không chạy được SASS của Hopper.
