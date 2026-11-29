# 原生 tool_calls：让真实供应商走标准函数调用

## 问题

`lcllm_http` 现在在 system 提示里要求模型输出 `{"tool":...,"args":...}`
文本，再从 `content` 解析。OpenAI 兼容供应商原生支持 `tool_calls`，
把工具名和参数放在结构化字段里，模型未必愿意再写一遍 JSON 文本。

## 修法

1. 请求加一个通用函数工具 `longcode_tool`：参数 `tool`（字符串）与
   `args`（对象或字符串）；同时保留文本协议，兼容不的函数调用的旧模型。
2. 普通 JSON 响应：若 `choices[0].message.tool_calls[0].function` 存在，
   取 `name` 与 `arguments`。`name` 可为工具名本身或 `longcode_tool`
   （后者从 arguments 里再取 `tool`/`args`）。
3. SSE 响应：`delta.tool_calls[i].function.name/arguments` 可能分多块，
   按 index 聚合第一路调用；`content` 仍照旧聚合。两者都为空才报错。
4. 统一归一成 `{"tool":"...","args":"<JSON 字符串>"}` 后交给现有
   `lcllm_parse_reply`；`arguments` 是对象时用 `Json.write` 序列化。
   这样 agent 层零改动。

## 验收

- `test "普通 JSON 的原生函数调用"`：message 含 tool_calls，无 content，
  解析出 write_file 与对象参数。
- `test "SSE 分块的原生函数调用"`：name 与 arguments 分在两个 data 块，
  聚合后解析出工具名和参数。
- 原有「SSE 分块拼出工具调用」「非 SSE 回复仍可解析」继续通过；
  `make build/test/test-e2e/link-audit` 全绿。

## 边界

- 只取第一路 tool_call；长程 agent 每步只执行一个工具，这是现有状态机
  的约定。
- 工具声明是单一通用函数，不是把十几个工具全塞进 `tools`；这样长程
  上下文不会被 schema 挤满，也避免协议耦合到工具注册表。
