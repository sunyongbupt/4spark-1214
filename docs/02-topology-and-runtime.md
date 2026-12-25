# 节点、部署与运行时

## 四机清单

| rank / 逻辑名 | 管理地址和自报主机名 | 容器 / 运行态 | 实际权重绑定 |
|---|---|---|---|
| 0 / spark1 | `10.29.234.90` · `spark-b829` | `dsv41-head`，`canary-roce`，healthy；RestartPolicy=no | `/home/nvidia/dsv41-model-1214` → `/models/DeepSeek-V4.1-Flash` |
| 1 / spark2 | `10.29.189.80` · `spark-9b70` | `dsv41-worker`，healthy；unless-stopped | Docker 卷 `dsv41-local-weights/_data` → 只读目标 |
| 2 / spark3 | `10.29.70.68` · `spark-43e8` | 同上 | 本地卷，只读 |
| 3 / spark5 | `10.29.13.146` · `spark-b010` | 同上 | 本地卷，只读 |

`spark1..5` 是逻辑别名，并不等于连续 rank。四机 NVIDIA GB10，驱动 580.178.04，主节点内核 7.0.0-1019-nvidia-64k，aarch64。主机 UMA 约 123.79 GiB；GPU 内存为进程占用求和，不依赖 memory.total。

## 隔离和启动

主节点宿主机 NVIDIA 账号运行 gateway 与 cluster 服务；Docker head 内由 boot.py 启动 launcher/scheduler/detokenizer，利用 host IPC、32 GiB 共享内存、memlock 不限和 64 MiB stack 限额。各容器为 host 网络，未见 Docker 端口映射。三 worker 有各自己容器、SSH 采集入口和 worker guard。

主节点目录 `/home/nvidia/NewModels/DS4.1` 仍承载 `.env.tp4-switchless`、启动脚本和旧名状态目录。**实际挂载与生效参数优先于目录名**。四机都有约 498 GB 的 `dsv41-model-1214` 本地目录，但当前 workers 直接挂载 Docker 卷。`dsv41-model` 旧目录、`/engram` 与 `dsv41-4x-spark/engram` 缓存和 `DSV41_PACKED_DIR=/engram` 不应与模型路径混同。

四台都通过只读挂载接入 `/home/nvidia/nccl-2.30.7/libnccl.so.2.30.7` 到 SGLang venv 的 `nvidia/nccl/lib/libnccl.so.2`。仅核对路径，未重新验证二进制签名。

## 生效参数摘要

| 参数 | 当前值 | 证据/说明 |
|---|---|---|
| `NNODES / NODE_RANK` | 4 / 0、1、2、3 | 各容器单独检查，初始化地址 `10.29.234.90:20000` 指向主节点管理地址 |
| `TP_SIZE / EP_SIZE` | 4 / 1 | 启动 argv；pp=dp=1，非 PD 分离 |
| `CONTEXT_LENGTH / MAX_TOTAL_TOKENS` | 1,048,576 / 2,000,000 | 配置预算；采样约 1,999,872 token 是引擎返回量，而非运行峰值测量 |
| `MAX_RUNNING_REQUESTS / CUDA_GRAPH_MAX_BS_DECODE` | 24 / 24 | 完整 decode graph，prefill graph disabled |
| `MEM_FRACTION_STATIC` | 0.88 | 静态 UMA 预算，不等于实际占用率 |
| `chunked_prefill_size / max_prefill_tokens` | 4096 / 16384 | 当前为默认或有效 server_info 值 |
| `SPEC_ALGO / DSPARK_BLOCK_SIZE` | DSPARK / 5 | 6 draft tokens、`tau=0.7`、`verify_cap=conf:0.1`；k 表示草稿扩展步数，不等于固定净增益 |
| `OFFLOAD_MODE / DSV41_CACHE_GIB / DSV41_IO_THREADS` | nvme / 4 / 96 | 不能根据这些标识直接推断实际写入全部 KV |
| GPU 精度/后端 | `bf16/fp8/fp4` 分层量化；KV `fp8_e4m3`，attention dsv4，top-k `sglang-kernel`，FP8 GEMM `flashinfer_cutlass`，MoE `flashinfer_mxfp4` | 模型元数据与生效参数结合，非全模型单一 FP4 |
| `PYTORCH_CUDA_ALLOC_CONF` | `expandable_segments:True` | 1017 示例为 False，需做单变量复测 |
| 其他 | b12x 适配、部分 W8 开关、Engram prefetch、TP4 head、prefill SP 等 | 版本/内核组合尚无新测量；不把配置名当成已实测收益 |

## 可达性及生命周期

| 对象 | 证据 |
|---|---|
| 主引擎 | `StartedAt=2026-12-24T07:10:57.885755538Z`，RestartCount=0，连续健康样本 |
| workers | 启动 UTC 07:10:55.627588594Z、07:10:56.496283185Z、07:10:57.395484973Z；分别 healthy |
| systemd | cluster、gateway、fw、gpu-clock、watchdog.timer、compact.timer 均 enabled/active；oneshot 的 active/exited 只是已有成功动作 |
| worker timers | 三台 guard timer enabled/active；worker 容器 unless-stopped |
| 旧服务 | dspark-gateway、dspark-serving 非运行且 disabled |
| 最新采样 | 四节点 `ok=true, stale=false`，engine healthy；空闲 running=queued=0，UMA/GPU 占用不等于空闲时完全 0。短暂 GPU 利用率 0–74% 波动与若干瓦功率是实测瞬间值 |

`/server_info` 标记 `is_embedding=false`，不据此宣称存在可用嵌入式服务；当前不能把引擎 loopback 200 当作带业务 key 的端到端推理测试。一次 HTTP 200 或同 IP 的四个容器不能证明任意节点失联都无故障切换或问题一定可自愈。