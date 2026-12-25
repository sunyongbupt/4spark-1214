# 证据时点与方法

**2026-12-25 10:20–10:52（Asia/Shanghai）**。从工作机访问 8890，经已授权 SSH 别名 `spark1` 进头节点，再只读检查三个 worker。未改生产配置或重启。

- **四机运行实例**：分别检查 head 与 worker Docker 状态、挂载、参数及启动时间；到各掉缓存或重启都未触发。
- **引擎配置**：主容器 argv 和本地 loopback `:8888/server_info` 及 `/get_model_info` 对照；四节点的 launcher 配置为 TP4/EP1，最大 token 和参数读取自同一批运行。
- **权重**：主节点绑定 `dsv41-model-1214`，3 worker 绑定 Docker 卷；四个主机存在相应文件。主节点权重索引含 96,085 条引用、48 个不同分片全存在；索引声明 510,286,023,000 字节，对实际 shard **大小求和** 510,296,712,944 字节。未做每片 SHA-256，未证明跨节点完全一致。
- **版本**：当前 tag `dsv41-4x-spark:canary-roce`；主镜像 digest `sha256:291a8030d12e6a63feac196a91abe1aa8ef275a81d81a2909b47400e67b67ce9`。四机 pip metadata 为 SGLang `0.0.0.dev0`、torch `2.13.0+cu130`、transformers `5.12.1`。容器 OCI commit/build url 为 unknown/空，不能以 mutable tag 或 0.0.0.dev0 猜测源码 commit。
- **网络**：四台 `ip -brief -s link` 有四个 200G 接口 UP；控制接口 `wlP9s9` 用它来承载 GLOO/NCCL 控制 bootstrap，实际数据绑定四个 HCA。未重新核验网线/MAC 环路、大包或 RDMA 吞吐。
- **API 和 web**：公网匿名 GET `/api/stats` 200、`/` 200、`/health` 200、`/v1/models` 401、`/api/keys` 403。未使用生产密钥验证带认证的 POST 或模型对话，也未用读取管理接口回应任意业务请求。
- **自启与边界**：systemd 单元、kernel timer/策略、容器 RestartPolicy、实际 active 状态与主要控制脚本只读核对；`iptables -S` 因非 root 失败，因此没有宣称实际全部数据包过滤已验证。未做重启、关机、断电演练。
- **性能历史**：工作区早先 baseline/chunk 试验 JSON 与运行元数据用于比较，历史数据不是本次重新测量的可行保供数据。

## 对照和示例快照

对照基线：[4spark main `59e9bc1fb438d1d971f556a6503bf6e7186b300b`](https://github.com/sunyongbupt/4spark/tree/59e9bc1fb438d1d971f556a6503bf6e7186b300b) 的公开 README、env 示例、拓扑/运维/网关/基准资料。它不是新 1214 仓库或部署制品的证据。

[示例快照](snapshots/2026-12-25.json) 采自 02:50 UTC 左右的只读探针，只含白名单字段；与起始运行取证属于不同时间样本。`output_tps` 为 null 不代表已观测到速率。

## 约束

记事本式状态达标不等于业务 SLA；非 root 权限限制、历史调优差异、未验证的恢复路径和质量均保留限制。此仓未保存任何生产中明文凭据、token 哈希、私钥、原始 Docker inspect 或浏览器 storage。虽然保留了验证内部部署所需的 RFC1918 地址和不敏感节点名，但不应直接将整个仓视作官方生产承诺或免密配置。