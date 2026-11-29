# longcode 设计

> 状态：0.1.0 · 骨架/工具/mock/HTTP/全屏 TUI 已落地；本文回答「为什么长这样」，README 回答「怎么跑」。

## 1. 定位与非目标

longcode 只做**自主编程**：把一条编程需求变成可验收的代码改动。

非目标（明确不做）：

- 不做通用聊天助手，不做知识问答；
- 不做 DSH 兼容、插件、MCP、外部 agent 框架；
- 不把 TUI 做成聊天窗口——它是**任务控制台**；
- 不在 v1 追三平台：先 x86-64 Linux，交付形态保持单文件静态 ELF。

保留的体验资产：剪贴板与图片输入（贴图、贴报错截图）属于「把需求说清楚」
的一部分，保留；web/DSH/插件不在此列。

## 2. 状态机

```
        ┌──────────┐  需求含糊   ┌──────────┐
 argv → │ discuss  │ ─────────→ │ 提问/澄清 │
        └────┬─────┘             └────┬─────┘
             │ 写出计划 + 验收判据      │
             ▼                        │
        ┌──────────┐  用户确认         │
        │  confirm │ ←────────────────┘
        └────┬─────┘
             │ 开工
             ▼
        ┌──────────┐   工具调用    ┌──────────┐
        │ autonomy │ ───────────→ │ 执行/观察 │
        └────┬─────┘ ←─────────── └──────────┘
             │ 最后改动之后有通过证据
             ▼
        ┌──────────┐
        │  done    │  或 blocked（冲突/权限/验收失败）
        └──────────┘
```

硬规则：

1. `discuss` 阶段写工具全部硬拒；只允许读、问、写计划/待办；
2. 离开 `discuss` 必须有一次**显式确认**（TUI 的 `y` / 命令行 `--yes`）；
3. `autonomy` 阶段每次改动都记事件；`done` 之前必须有一条「最后改动之后
   跑过的验收命令」；没有证据不得报完成；
4. 一个任务一个 commit，提交信息带验收证据。

## 3. 分层

```
main.c6                  argv → 形态
  lc.app                 分派
    lc.cli               参数/配置/用法
    lc.agent             状态机 + 回合循环
      lc.llm             模型接口（mock / HTTP / SSE / 原生 tool_calls）
      lc.llm_reply       回复归一：文本 JSON、tool_calls、SSE 分块
      lc.tool            工具注册表（interface Tool）
        lc.tools.fs      读/写/改/补丁/列目录/glob/grep
        lc.tools.exec    run/build/test，超时与输出截断
        lc.tools.git     status/diff/log/commit/worktree
        lc.tools.code    repo map、符号、引用（C6 lex/parse）
        lc.tools.plan    plan/todo/memory/ask_user/done
      lc.verify          证据闸门
      lc.monitor         监工：worker 派发、台账、汇总
      lc.session         事件日志（JSONL）、事件环与 state.json 快照
    lc.term              备用屏 / raw 模式 / 尺寸 / 私有输出 fd
    lc.tui               C6 async 控制台编排（fork、按键、管道）
      lc.tui.text        UTF-8 解码、显示列宽、折行、外来字节清洗
      lc.tui.frame       行/段模型、SGR 编码、帧 diff、纯文本快照
      lc.tui.keys        字节流 → 按键（CSI/SS3/鼠标/粘贴/半截序列）
      lc.tui.edit        单行编辑（UTF-8 字符、显示列光标、历史）
      lc.tui.model       转录环 + state.json 投影（按事件序号去重）
      lc.tui.view        (模型, 尺寸) → 帧的纯函数
```

模块名就是路径：`lc.tools.fs` 必须放在 `src/lc/tools/fs.c6`，首行
`module lc.tools.fs;`。

## 4. 工具协议

工具用 C6 的 `interface` 表达：

```c
interface Tool {
    Str name(void *self);
    Str schema(void *self);          /* JSON Schema 片段 */
    int invoke(void *self, Json *args, ToolResult *out);
};
```

注册表是 `Vec@Tool`（泛型容器）。每个工具只做一件事，返回
`ToolResult`：`ok`、`summary`、`stdout/stderr` 截断、`evidence` 字段。

面向自主编程的 v1 工具集：

| 工具 | 用途 |
|---|---|
| `read_file` | 带行号读；offset/limit，读前登记观察版本 |
| `write_file` | 覆盖写；写前要求 read 过 |
| `edit_file` | 精确串替换；要求命中唯一 |
| `apply_patch` | 多 hunk 补丁；失败不写半截 |
| `list_dir` / `glob` | 仓库结构 |
| `grep` | 正则 + 上下文 + 文件过滤 |
| `repo_map` | 文件树 + C6 符号索引（std.analysis.lex/parse） |
| `read_symbol` / `find_references` | 代码结构（P2） |
| `run` | 跑一条命令；cwd/超时/输出截断/权限闸门 |
| `build` / `test` | 识别 c6c/Make/CMake/Cargo/npm 后跑对应命令 |
| `git_status` / `git_diff` | 提交前审阅 |
| `git_commit` | 只提交本任务路径；带证据 |
| `worktree_new` / `worktree_merge` | 隔离执行（已接） |
| `plan_write` / `todo_write` | 长目标台账 |
| `memory_add` / `memory_search` | 项目记忆（P3） |
| `ask_user` | 澄清/确认（discuss 阶段的主要工具） |
| `spawn_worker` / `worker_msg` / `worker_stop` | 监工（P4） |
| `done` | 报完成；必须带 evidence |

## 5. TUI：全屏任务控制台

调度仍是 C6 的**无栈协程 + 单线程事件循环**，但 agent 不再共享父进程
内存：模型调用是阻塞 IO，fork 到子进程后父进程才能持续收按键、重绘。

- 父进程：备用屏 + raw 模式 + `dup` 的私有输出 fd（`lc.term`）；输入
  任务 `await c6_io(0, EV_READ)`，键盘字节经 `lc.tui.keys` 解码；一个
  fork 出来的 ticker 每 100ms 往管道写一字节，唤醒 tick 任务刷新
  `state.json` 并重绘（运行时没有 timer 堆）；
- 子进程：`lcagent_run`，父进程用三根管道控制——`ctl`（`y` 确认 /
  `q` 取消）、`answer`（回答一行）、`done`（退出通知）；子进程的
  stdout/stderr 指向 `/dev/null`，stdin 换成 `answer` 读端；
- 状态：子进程每步原子写 `.longcode/state.json`（tmp + rename），内容
  是 goal/plan/ask/证据/待办/worker/最近 64 条事件；父进程按事件序号
  去重后投影成转录环；
- 画面：`lc.tui.view` 是 `(模型, 尺寸, 输入) → 帧` 的纯函数，帧按
  「行 + 段（样式, 长度）」编码，`lc.tui.frame` 只重画脏行（脏行超过
  60% 或行数变化才全量），每行不超过终端列数；
- 降级：不是 TTY，或窗口小于 32×8 时退回行模式；≥12 行显示快捷键行，
  ≥10 行显示信息行，再矮先丢提示；
- 细节（按键表、帧不变量、state.json schema）见
  [tui-design.md](tui-design.md)。

## 6. 验证闸门

`lc.verify` 只认三类证据：

1. 最后改动之后跑过、退出码 0 的验收命令（`make test` / `c6c test` …）；
2. 该命令绑定的改动指纹（文件 + 大小 + mtime/内容哈希）；
3. `git_commit` 成功后回填的 commit hash。

`done` 工具与 `agent_finish` 都查这张表；没有证据就拒绝，并提示还差什么。
`LcToolResult.exit_code/cmd` 记录真实 `pclose` 退出码：`run/build/test`
失败会清掉 `ok_seq`，避免旧证据让失败任务误报完成。

## 7. 监工（已落地部分）

已经落地的部分：

- 监工用 `monitor_msg` 和用户讨论，确认前写/执行工具一律硬拒；
- 用户按 `y` 后监工只调用一次 `spawn_worker`；fork 前在 `LcMonitor`
  台账登记任务，worker 继承 `worker_id`；
- worker 用 `lcllm_begin_worker()` 切到执行角色，跑完在退出前回填台账、
  调 `monitor_summary` 并写 `monitor` 事件；最终 `state.json` 完全由
  worker 写出，监工只 `waitpid` 拿退出码；
- 会话 JSONL 严格串行：父进程 fork 前 `lcsess_resync()` 追平序号，避免
  两个进程写出重复 `seq`；
- worker 最近 16 条工具观察进入模型提示词，长程上下文不会每步重发。

尚未做的部分：事件驱动多 worker、worker profile 路由、worker detach 后
的认领，以及监工独占提交的强约束。当前是「一个任务、一个顺序子代理」。

## 8. 0 依赖交付

- `c6c` 默认产静态 ELF；
- `make link-audit` 断言 `statically linked`、无 `DT_NEEDED`、无
  `PT_INTERP`；
- 运行时只用 C6 自带 rt + 内核 syscall；不引 libc.so/ld.so；
- 发布物就是一个 `longcode` 文件。

## 9. C6 特性使用清单

| 特性 | 用在哪 |
|---|---|
| `module`/`import` | 一文件一模块，按路径解析 |
| `defer`/`errdefer` | 文件、Arena、子进程、TUI 恢复 |
| `T!error`/`try`/`catch` | 工具与 IO 的错误通道 |
| `T[:]` + `foreach` | 文件内容、行、SSE 的 `data:` 行、工具列表 |
| `std.data.json` | 供应商 YAML/JSON、模型回复、state.json 恢复 |
| `interface` | Tool / Llm / Worker |
| 泛型 `Vec@T` | 工具注册表、事件队列 |
| 闭包 | 事件回调、工具分派 |
| `f".."` | 提示词、状态行、日志 |
| `async`/`await`/`co`/`task` | TUI 与流式 IO |
| `test "..." { }` | 单元与集成测试 |
| `@T` 托管引用 | 仅长生命周期、无环的对象（会话/缓冲区） |

## 10. 路线图

- **P0**：骨架、CLI、静态交付判据、设计定稿 ✅；
- **P1**：工具注册表 + 文件/补丁/搜索/run + mock LLM + headless 自主回合 ✅；
- **P2**：C6 async TUI v0 + 验证闸门 + 确认闸门（`--yes` / `y`）✅；
  git 提交/worktree 工具已接 ✅；
- **P3**：TLS 1.3 直连 + HTTPS 代理 CONNECT ✅（std.net.tlsclient）；
  流式 SSE 与原生 `tool_calls` ✅；完整 CA 验签待做；
- **P3**：会话 JSONL、`--resume` 恢复、项目记忆 ✅；上下文历史投影 ✅；
- **P4**：监工讨论/确认/单 worker 派发/收盘汇总 ✅；事件驱动多 worker、
  worker profile 路由与 detach 认领待做；
- **P5**：图片输入、剪贴板待做；真实端点已支持 OpenAI 兼容协议。
