# 长程上下文：把最近的观察喂给真实模型

## 问题

`lcllm_http` 每步只发 `goal / plan / 待办数 / 最新用户补充`；真实模型
看不到自己上一步的工具结果，长程任务只能靠状态摘要猜。mock 能跑通是
因为脚本固定，真实端点会反复发出同一个调用。

## 修法

1. `LcState` 增加定长环形历史（16 条 `kind + text`），由
   `lcst_note` 写入状态自己的 Arena；`lcst_history_count/at` 读取。
2. `lcagent_run` 在每次 `lcreg_invoke` 之后用 `lcag_remember` 把
   `LcToolResult.summary` 记进历史；失败结果也记，因为失败是下一步的
   重要观察。
3. 从 `lcllm_http` 抽出 `lcllm_user_prompt(st, out, cap)`：在原有四项
   之后追加「最近动作」小节，按时间顺序列出最近 N 条观察，最后仍以
   「请给出下一步工具调用。」收尾。HTTP 请求直接用这段文本，转义逻辑
   不变。
4. 历史上限固定 16 条、单条截断到 512 字节、整段提示受 8192 字节请求
   缓冲约束；超出部分丢最老的，不静默丢最新的。

## 验收

- `test "状态历史保留最近 16 条"`：写 20 条，只剩后 16 条且顺序正确。
- `test "提示词包含最近工具观察"`：`lcllm_user_prompt` 输出含目标、
  计划、最新补充和某条工具摘要。
- `make build` / `make test` / `make test-e2e` / `make link-audit` 全绿；
  mock 与 PTY 行为不变。

## 边界

- 这不是完整消息历史：system 仍是固定角色提示，user 是状态摘要 + 最近
  观察的投影；原生 `tool_calls` 多轮协议是后续独立任务。
- 历史只进模型提示，不改变 `state.json` 的 schema；会话 JSONL 仍是
  完整审计日志。
