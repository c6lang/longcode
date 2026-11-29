# 监工汇总：子代理结束后给出收盘报告

## 问题

`lc.tools.worker` 已有 `monitor_summary`，但 `lcag_spawn_worker` 绕过工具
注册表直接 `fork`，既不登记 worker，也不在子代理退出后汇总。用户只看到
子代理的 `state.json` 最终结果，没有「监工确认这一轮做了什么」的收盘
事件；design.md §7 的监工职责缺最后一步。

## 修法

1. 监工 fork 前用 `lcmon_add(ag->mon, ...)` 登记一条 worker 台账；
   任务描述取当前 `state.goal` 或 `spawn_worker` 的参数。
2. 子代理继承这条台账记录（记在 `LcAgent.worker_id`），在 `done` 成功
   或步数耗尽前用 `lcmon_set_state(id, LCW_DONE/STOPPED)` 回填，并把
   rc 作为 note。
3. 子代理在退出前走注册表的 `monitor_summary` 工具，写一条 `monitor`
   会话事件和快照。这样最终 `state.json` 仍完全由子代理写出，监工在
   `waitpid` 之后不再写日志 or 快照，避免用过期状态盖掉工具证据，
   也避免父进程序号落后造成重复 seq。
4. 汇总失败不吞掉结果：记 `tool_error` 事件；子代理退出码仍由监工
   经 `waitpid` 带回。

## 验收

- PTY 用例：讨论 + `y` 完成后，会话日志末尾出现 `monitor` 事件，
  内容含 `workers=1` 与任务目标；`state.json` 的 worker 状态为完成。
- 子代理失败时台账状态为停止，`done` 事件不出现。
- 既有 20 项 PTY 测试和全部单元测试不回归。

## 边界

- 本切片仍是「一个监工 fork 一个子代理并阻塞等待」，不引入事件驱动
  多 worker 调度；汇总只是把已有台账投影成可见事件。
- worker 仍是同二进制、同 LLM 角色的 fork 子进程，不是独立 profile。
