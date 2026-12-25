# 4spark-1214 · DGX Spark ×4 集群技术分析

> 2026-12-25 只读核验（Asia/Shanghai）。本仓用于记录 **http://10.29.234.90:8890/** 当前运行的技术方案，不等同于原始 1017 配方。

## 当前运行结论

- **硬件和拓扑**：四台 DGX Spark（GB10，ARM64，每台约 123.79 GiB UMA），一主三 worker；保留四高速网口和 RDMA 设备绑定的 sparkring / NCCL 2.30.7 方案。各节点通过控制网络管理，数据面、管理面分离。
- **引擎和模型**：四节点本机权重，SGLang 单实例 `--tp 4 --ep-size 1 --nnodes 4`，`pp=dp=1`。主容器实际挂载 `dsv41-model-1214` 到 `/models/DeepSeek-V4.1-Flash`；worker 通过各自 Docker 卷挂载本地权重。API 模型名为 `deepseek-v4.1-flash`。主容器索引覆盖 48 个分片；这是存在性与大小核对，不是全量哈希或质量验收。
- **调度与加速**：`DSPARK` 投机解码，`k=5`、`tau=0.7`；最大上下文 1,048,576，`--max-total-tokens=2000000`，最大运行请求 24，chunk 4096，decode CUDA graph 上限 24；静态内存 fraction 0.88，NVMe offload 配置。混合精度设置包含 BF16 权重配置/量化参数、FP8 KV、MoE 的 `flashinfer_mxfp4` 等。配置预算与历史实测需分开读。
- **入口**：`http://10.29.234.90:8890/`。网关以 Bearer key 限制推理，admin token 管理 API key；当前为明文 HTTP，不是 TLS 边界。未添加副本或四节点外的高可用网关。
- **运维**：主节点 `dsv41-cluster.service`（oneshot，等待和重试启动）、`dsv41-gateway.service`（Restart=always）；主容器 `RestartPolicy=no`，三台 worker `unless-stopped` 且有已启用的 worker-guard timer；主节点 watchdog 定时检查和 compaction timer；网络防火墙脚本尝试隔离 :8888。

## 与 1017 历史基线的差异

参照 [4spark 1017 运行资料](https://github.com/sunyongbupt/4spark/tree/59e9bc1fb438d1d971f556a6503bf6e7186b300b)，当前很多脚本和 `.env.tp4-switchless` 名称仍然保留，但用作部署入口的路径不等于实际权重。当前静态内存 fraction 0.88（历史示例 0.85）、max running 24（历史示例 16）、KV 自动预算约 2M（历史 1017 实测约 1.42M），allocator 配置以及后端组合有差异。共用 TP4/EP1、Ring 和 DSpark 并不证明 1214 吞吐或质量直接继承或优于 1017。
## 如何查阅和使用

- [证据时点与取证边界](docs/01-evidence.md)：脚本查询方法、证据口径与未验证项。
- [四机拓扑和运行时](docs/02-topology-and-runtime.md)：主机地址、Capability 映射、模型绑定、主要参数及生命周期。
- [关键风险与后续验收](docs/03-safety-and-readiness.md)：多层自启、维护顺序、安全边界、隐私风险与建议。
- [性能比对和测量口径](docs/04-benchmarks-and-limits.md)：1017 历史数字、1214 两份对照记录、测量局限。
- `scripts/public_probe.py`：仅使用公开状态 GET 接口的白名单快照脚本，空耗不认证、不发推理。
- `snapshots/2026-12-25.json`：经探针取得的匿名时间点样本。

```powershell
python .\scripts\public_probe.py --url http://10.29.234.90:8890 --output snapshots/new-date.json
```

本仓是技术文档和只读探针，不包含可直接执行的生产配置、部署脚本、模型权重、镜像、密钥或自动故障修复。未对生产做任何修改、重启、故障注入或模型推理测试。
