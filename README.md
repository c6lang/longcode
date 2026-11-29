# longcode

**自主编程 agent，不是通用 agent。** 给它一条要改的代码需求，它先把
需求谈清楚、给出验收判据，人确认后进入自主循环：读仓库 → 改代码 →
构建 → 测试 → 验证 → 提交，直到做完或卡住。TUI 是任务控制台，不是
聊天 App。

一句话：**longcode 只做「把一条编程任务自主做完」这一件事。**

## 状态

0.1.0：CLI、配置、31 个工具、mock 与 OpenAI 兼容 HTTP(S) 模型客户端、
自主回合循环、确认闸门、JSONL 会话日志已经落地；TUI 是全屏控制台
（备用屏 + raw 模式 + 行段模型 + 帧 diff，agent 在 fork 出的子进程里跑，
父进程经 `state.json` 投影进度），窄屏/非 TTY 自动退回行模式。
headless 垂直切片、HTTP/代理、TLS 1.3 直连与 HTTPS 经代理 CONNECT 均
端到端跑通。模型回复支持普通 JSON、SSE 分块与原生 `tool_calls`；每步
把最近观察投影进提示词，长程任务不再反复发同一个请求。监工讨论需求、
确认后派单个子代理，子代理在退出前写收盘汇总；`--resume` 可从快照
恢复上次任务接着讨论。`make lint-size` 把文件/函数长度与行宽变成门禁。

## 构建

依赖 C6 编译器 `c6c`（默认取 `~/c6` 源码树里的构建产物）：

```sh
make build          # 产物 build/longcode
make lint-size      # 文件/函数长度、行宽、制表符门禁
make test           # 先过 lint-size，再跑所有 test "..." { } 块
make test-e2e       # 伪终端里跑真 TUI：按键、画面、state.json
make link-audit     # 交付判据：单文件、无 NEEDED、无 PT_INTERP
make install        # 装到 ~/.local/bin；换前缀 make install PREFIX=/usr/local
make run ARGS="--demo"
make run ARGS="--headless \"写个证明\""          # 只讨论，打印计划后退出 3
make run ARGS="--headless --yes \"写个证明\""    # 确认后跑完自主回合
make run                                   # 进全屏 TUI：y 确认、r 跑、q 退
make run ARGS="--yes \"写个证明\""              # 直接开工，不等 y
make run ARGS="--resume"                  # 从 .longcode/state.json 接着聊
```

换机器时：

```sh
make C6_ROOT=/path/to/c6 build
```

`c6c.yaml` 里的 `include: /home/winger/c6` 是**构建期**的 std 模块搜索
路径；产物本身不依赖它。

## 多供应商配置

支持两种写法，可混用；加载顺序是「先 `longcode.yaml`，后
`providers/*.yaml|*.yml`」，同名供应商后者覆盖前者的非空字段：

- **一个文件多个供应商**：`longcode.yaml` 里写 `providers:` 列表
  （见 [longcode.yaml.example](longcode.yaml.example)）；
- **一个供应商一个文件**：在 `providers/` 下放 `名字.yaml`，顶层直接写
  `name` / `base_url` / `model` / `proxy` 等键。

供应商字段：`name`、`kind`（openai/ollama/anthropic/mock）、`base_url`、
`model`、`api_key_env`（推荐，从环境变量取凭据）、`api_key`（直接写，
不推荐）、`proxy`（如 `http://127.0.0.1:7890`，留空直连）。

模型客户端当前支持 `http://` 与 `https://` 的 OpenAI 兼容
`/chat/completions`：HTTP 直连时用 origin-form，配 `proxy` 时向代理发
绝对 URI（HTTP 代理转发）；HTTPS 走 `std.net.tlsclient`（TLS 1.3，
AES-128-GCM / ChaCha20-Poly1305，证书链结构校验），配 `proxy` 时先发
`CONNECT` 建隧道再握手。响应支持普通 JSON、`text/event-stream` 分块，
以及 OpenAI 兼容的原生 `tool_calls`（含 SSE 分块参数）；请求会声明一个
通用 `longcode_tool` 函数，工具名和参数仍按现有 `{tool,args}` 协议回传。
`model: mock` 走离线脚本，用于测试。

选择优先级：`--provider NAME` > `LONGCODE_PROVIDER` > 文件里的
`provider:` > 列表第一个。配置路径可用 `LONGCODE_CONFIG` 指定。

## 交付形态

- 单个静态 ELF（`file` 报 `statically linked`）；
- 无 `PT_INTERP`、无 `DT_NEEDED`：拷到任意 x86-64 Linux 就能跑；
- 不引 Node/Python/浏览器/插件运行时；
- `make link-audit` 是每次构建的机器判据。

## 发布文章

- [中文发布稿：别再用 Python 套壳了](docs/launch-0.1.0.zh.md)
- [English launch post: Stop Shipping Your Coding Agent With a Runtime](docs/launch-0.1.0.en.md)

## 设计

见 [docs/design.md](docs/design.md)：状态机、工具协议、TUI 分层、
验证闸门、监工模式与路线图；TUI 细节在
[docs/tui-design.md](docs/tui-design.md)。

## 许可

[MIT](LICENSE)，与 c6 项目一致。
