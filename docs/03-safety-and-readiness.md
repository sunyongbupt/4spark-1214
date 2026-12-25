# 运维边界与后续建议

本节的建议均未对生产执行。

## 控制面与恢复

- **启动**：主节点 `boot-serve.sh` 等待三台 worker SSH（每轮 15 s、总等待上限 1800 s）；随后最多 3 次 serve，失败先 stop、60 s 后重试，成功写 engine-up marker。若长期 worker 不可达，启动可能等很久，同 TP 实例也不会被网关切成较少节点继续推理。
- **后台巡检**：`dsv41-watchdog.timer` 15 分钟后启动，每轮 300 s。当前已有 marker；loopback `/health` 10 s 超时失败时请求整组 restart。没有 marker 时在 unit 已 stopped/failed、三台 worker SSH 可达后启动，并按 1 小时窗口最多 6 次退避；不抢占 activating。本次未验证每次重启的真正收敛。
- **分层重启**：主节点 `dsv41-gateway.service` simple / `Restart=always` / `RestartSec=3`，引擎 head Docker `RestartPolicy=no`；三 worker 容器 `unless-stopped`，并有 guard timer。半人工停 head 或 worker 单独重启都可能产生不同步，必须统一维护窗口。
- **有序停机**：configured `dsv41-cluster.service` 的 ExecStop 由系统操作触发时尝试先 worker 再 head，TimeoutStopSec=900 s。此次未调用 stop、restart、shutdown 或故障注入；不能证明旧备份条件允许重新启动回滚。

## 网络和授权边界

- 网关当前实际监听所有地址的 :8890，使用 HTTP 明文承载调用与页面交互。未见本入口的 TLS。防火墙只读受权限限制，仅确认配置意图和启用状态，未确认现行全量规则表。
- `/health` 免鉴权并转发至主引擎本地，`/` 与 `/api/stats` 作为当前可读观测视图，业务 API 路径需要 Bearer key，`/api/keys` 等管理接口需 admin token；未使用生产 key 的正向验证是明确缺口。管理面板暂存管理凭据于浏览器 localStorage，应隔离不受信任的浏览器上下文。
- 宿主机上有若干 token/密钥哈希本地配置与备份，目录及部分文件权限允许服务账号持续读。此处不披露任何凭据；建议在变更窗口评估 ACL、最小权限账号、备份与轮换、集中脱敏日志。不要把“文件名隐藏”当安全措施。
- 探测、SSH 和登录到本集群的能力不等同于拥有 GitHub 账号的提交权限；本次通过受权本地令牌推送 GitHub，未将密钥复制进仓或输出。

## 风险与验收优先级

| 优先级 | 项目 | 关注点与建议验收 |
|---|---|---|
| P0 | 入口 TLS、凭据保护 | 以反向代理或明确认证、加密与网络 ACL 保护外部入口；确认浏览器/文件/备份的凭据暴露面，独立轮换，不把明文 key 写进文档 |
| P1 | 版本和镜像可追溯 | 当前 dev/unknown，需要固定上游提交、构建和镜像 digest；给 OCI/构建产物指定可追踪标识 |
| P1 | 权重一致性 | 四机独立挂载源需实际内容一致的清单/哈希与来源检查；现有仅核查头节点大小、索引覆盖 |
| P1 | 恢复与回滚 | 在隔离环境验证 worker 断联、head 崩溃、断电、guard 与 systemd 同时触发、回滚；未审查 guard 具体逻辑 |
| P2 | 容量与性能 | 在一套已定启动配置下复查短/长上下文、TTFT、KV 争用、错误率；只有证据足够才变更 |
| P2 | 地址配置持久性 | 重复配置或赋地址脚本会复杂化；不改实网去验证。复核 netplan 与重启后接口状态 |

只读入口（主节点本地）：`systemctl show dsv41-cluster dsv41-gateway -p Id -p ActiveState`、`docker inspect dsv41-head`、`curl http://127.0.0.1:8888/health`。本地做观测可运行公开探针，而不是未经授权跑旧重启或写入脚本。

旧工作区的部分探针含示例凭据或写操作，不应作为仓库内可直接执行的生产工具；文档仅记录必要结果，不复制那些凭据、脚本或私钥。