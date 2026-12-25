# 历史性能证据及使用限制

## 1017 基线（节点来源的旧记录）

[2026-11-28 的 4spark 晴点](https://github.com/sunyongbupt/4spark/blob/59e9bc1fb438d1d971f556a6503bf6e7186b300b/docs/06-benchmarks.md) 记录 TP4/EP1/DSpark k5、同一提示词贪心，256 输出，thinking off，第二轮，唯一长前缀。EP1 路线自测：decode c1 43.6、c8 聚合 134.9、c16 聚合 205.2 token/s；prefill 64k约5,000、117k 4,728 token/s。示例 mem_fraction_static=0.85、running 16、KV 实测约1.42M token。它是历史对照，不是本次新测。

## 工作区早先的 1214 试验

记录 `baseline_cold` / `chunk8192_r1` 的配置是 running 24、KV 2,000,000、fraction 0.88、DSpark 同路线；预填配置由 chunk 4096/max prefill 16384 改为 8192/32768。未与新配置做严格因果关系拆解，不复测或假设当前建议采用。

| 场景 | 基线 E2E tok/s | 试验 E2E tok/s | 读数 |
|---|---:|---:|---|
| short c1，192 output | 51.81 | 63.93 | 上升 |
| short c4，768 output | 129.53 | 130.73 | 基本持平 |
| short c8，1536 output | 201.92 | 186.45 | −7.7% |
| short c16，3072 output | 261.89 | 263.96 | 基本持平 |
| short c24，4608 output | 331.41 | 320.11 | −3.4% |
| long 8192 c1，64 output | 32.14 | 28.34 | −11.8% |
| long 8192 c4，256 output | 48.64 | 50.84 | +4.5% |

更细的成功数、TTFT 中位数、decode tps 中位数与每次请求写在原试验原 JSON；这里为抄录，不把它们当作新吞吐承诺或复测均值。短请求 c1 小样本提升并不等于大并发接收或长请求首字延迟获改善。1017 本次只读得到的是运行画像与历史数据，**不是对 1214 真实吞吐、分布/质量或跨型号 A/B 的重新测证**。

## 读数解释与建议

- 网关 `/api/stats` 里 `gen_throughput` 是平滑的引擎指标，不能等同于业务完成 TPS。`output_tps`、`output_window_s`、`window_s` 为 null，即使 gen_throughput 采样偶有不料值，也缺乏可用生成窗口数据。
- 代码核对显示生产 gateway 引入了输出速率窗口，按 rank 区分、过滤计数回退及缺口，不同时混合不同源。未在业务负载下验证其估计精度。速率指标应以真实 token usage 或可靠终端生成计数为准，不把验证/推理草稿物理计数当最终生成。
- 建议验收：冻结容器 digest/参数、权重版本/归因与采样/缓存状态；并发阶梯至猜测瓶颈，保留冷启动与温缓存时间；区分 TTFT、请求时长、总吞吐、队列、失败率与内存稳定性。先只读监测再隔离试验，更变了参数应另测内存/正确性/代价/回滚，而不是按这几份旧数字直接切换。