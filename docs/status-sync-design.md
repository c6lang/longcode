# 文档与实现对齐

## 问题

`docs/design.md` §10 仍写「SSE 待做 / 会话恢复待做 / 监工模式 P4 待做」，
但代码已经落地 SSE + 原生 tool_calls、上下文历史、`--resume`、证据闸门、
监工收盘汇总与 lint-size 门禁。文档过期会让「目标是否完成」无法判断。

## 修法

1. `README.md`：状态段补上新增能力；构建/用法补 `--resume` 与
   `make lint-size`；模型客户端段写明 SSE 与原生函数调用。
2. `docs/design.md`：§3 分层补 `lc.llm_reply`；§7 改成已经实现的
   「监工讨论 → 单 worker fork → worker 自写汇总」并明确事件驱动多
   worker / worker profile 仍是后续；§10 路线图按真实状态重排。
3. `docs/status-sync-design.md` 本身记录这次对齐的范围。

## 验收

- `README.md` 与 `docs/design.md` 中不再出现「SSE 待做」「恢复待做」之类
  与现状冲突的说法；
- 所有文档内链指向存在的文件；
- `make build/test/test-e2e/link-audit` 全绿（文档改动不应影响门禁）。

## 边界

- 不把未做的「事件驱动多 worker / worker profile / 图片剪贴板」写成已完成；
  只在路线图里明确标为剩余。
