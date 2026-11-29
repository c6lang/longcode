# 验收证据闸门：失败命令不能再算通过

## 问题

`LcToolResult.ok` 只表示「工具调用成功完成」，不表示命令退出码为 0。
`lc.tools.exec` 已经把真实 `rc` 放进 `ok` 和 `evidence` 串，但
`lc.agent` 只在 `r.ok` 为真时调用 `lcv_note(v, name, 0)`：命令失败时
既不记失败，也不清掉上一次成功证据。于是「跑失败 → 又一次 done」可以
通过闸门，违背 design.md §6 的硬规则。

## 修法

1. `LcToolResult` 增加 `exit_code`（-1 = 不适用）和 `cmd`（实际命令），
   由 `lcex_capture` 在 `pclose` 后填写；其他工具保持零值。
2. agent 对 `run/build/test` **无条件**记证据：
   `rc = r.exit_code >= 0 ? r.exit_code : (r.ok ? 0 : 1)`，
   `cmd = r.cmd` 非空时用实际命令，否则用工具名。
3. `lcv_note` 已有语义不变：`rc != 0` 清空 `ok_seq`；`done` 仍由
   `lcv_ready` 判定。

## 验收

- mock 加一个「run 返回 false」的开关；agent 用例断言这次
  `lcv_ready()==0` 且 `done` 被拒（循环耗尽，不返回 0）。
- 现有成功路径仍写完文件、跑通验收、done 返回 0。
- PTY 20 项、`make build` / `make test` / `make link-audit` 全绿。

## 边界

- 不解析 `evidence` 字符串拿退出码：结构化结果走结构体字段。
- git 工具暂不参与证据闸门；提交 hash 回填是另一个独立任务。
