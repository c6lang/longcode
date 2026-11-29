# `--resume`：跨进程接着上次任务干

## 问题

会话日志和 `state.json` 已经落盘，但重启后只有 headless 会通过
`lcsess_recover` 捞回最后一条 `task`；TUI 启动仍从空白目标开始，
长程任务一退出就断线。

## 修法

1. `LcConfig` 加 `resume` 标志；`lcli_parse` 识别 `--resume`，并且
   headless 在 `--resume` 下允许不带位置参数。
2. `lcsess_load(s, st)` 用 `std.data.json` 读 `state.json`，把
   `goal / ask / todos` 恢复到 `LcState` 自己的 Arena；缺文件报
   `LCSESS_EOPEN`，不静默当新任务。
3. `lcapp_tui` / `lcapp_headless` 在 `lcsess_open` 后按标志调用
   `lcsess_load` + `lcsess_resync`；TUI 把恢复出来的目标预填到输入行，
   用户回车即可基于原需求继续讨论，而不是另起炉灶。
4. 原有会话日志、`evidence` 证据闸门不变；恢复只填状态，不改历史。

## 验收

- CLI 单测：`--resume` 置位，headless 不再强制要求位置参数；
- 会话单测：写一份快照后 `lcsess_load` 还原 goal/ask/待办；
- PTY：`--resume` 启动时输入行含上次目标；
- `make build/test/test-e2e/link-audit` 与 `make lint-size` 全绿。

## 边界

- 不恢复工具的外部副作用（文件/提交）和正在跑的子进程；只恢复任务
  上下文，这是「接着讨论」而不是「重放执行」。
- `state.json` 是最后一次快照；若子代理被信号打断，最后一步可能没落盘。
