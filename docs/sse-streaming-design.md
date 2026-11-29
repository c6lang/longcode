# OpenAI 兼容流式回复：设计

## 目标

真实端点默认按 `stream: true` 请求，能把逐块返回的
`text/event-stream` 还原成一次完整的工具调用；对忽略该字段、直接返回
单个 JSON 的端点保持兼容。HTTP 代理、HTTPS 直连/代理路径不变。

## 分解

1. 请求体统一带 `"stream":true`；请求头仍用现有 HTTP/1.1 客户端。
2. 新增纯函数 `lcllm_sse_content(Arena *a, Str raw, char *out, int cap)`：
   用 `std.text.str.lines()` 逐行跳过空行，取 `data:` 后的 JSON 块，用
   `std.data.json` 读 `choices[0].delta.content` 拼接到输出；遇到
   `[DONE]` 停止。它不依赖网络，直接单测。
3. `lcllm_reply_content` 统一取内容：响应体以 SSE 数据行开头就走拼接，
   否则沿用原来的整段 JSON 解析。两条路径最后都进同一个
   `lcllm_parse_reply`，工具协议不变。
4. 错误口径：SSE 里出现坏 JSON 或缺 `delta.content` 报 `LLLM_EPROTO`；
   网络/状态码错误沿用 `LLLM_ENET` / `LLLM_EHTTP`，不新增哨兵值。

## 验收

- `test "SSE 分块拼出工具调用"`：三块 content + `[DONE]`，得到
  `monitor_msg` 及原样 args。
- `test "非 SSE 回复仍可解析"`：原 JSON 响应走旧路径。
- mock、PTY、YAML/proxy 既有测试不回归。
- `make build`、`make test`、`make test-e2e`、`make link-audit` 全绿。

## 边界

- 本切片只聚合 `delta.content`；工具调用分片（`tool_calls`）不在 v1 范围，
  因为 longcode 已经把工具调用编码成 content 里的 JSON 对象。
- 不做 SSE 重连与逐块回调；长程进度仍由 `state.json` 事件环呈现。
