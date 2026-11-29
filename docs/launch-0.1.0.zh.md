# 别再用 Python 套壳了：这个自主编程 agent，是一个 68 MB 的静态 ELF

**longcode 0.1.0 发布。**

5,944 行 C6。20 个 `.c6` 文件。30 个工具。218 条测试。0 运行时依赖。
`file` 只报一句话：`statically linked`。

仓库：<https://github.com/c6lang/longcode>
Release：<https://github.com/c6lang/longcode/releases/tag/v0.1.0>

---

## 为什么又造一个 agent

因为大多数 coding agent 的“安装”是这样的：先装 Python，再装 Node，
再装一堆包管理器，最后装一个插件市场。你只是想让它改一行代码，它先把
半个互联网搬进你的机器。

longcode 走另一条路：**只做自主编程，不做通用助手，不做聊天 App，不做
插件，不接 MCP，不兼容 DSH。** 它把一条编程需求变成可验收的代码改动，
然后结束。

为了证明这条路能走通，我们把约束拉到最狠：

- 用 C6 从零写，不包任何现成 agent 框架；
- 最终交付一个单文件静态 ELF，无 `DT_NEEDED`、无 `PT_INTERP`；
- 不依赖 Node、Python、浏览器、插件运行时；
- 能用 `make build` / `make test` / `make link-audit` 三条命令验收。

结果是：**68,481,664 字节，一个文件，拷到任意 x86-64 Linux 就能跑。**

---

## 它不是“会聊天的终端”

longcode 的核心是一个状态机：

```text
discuss → confirm → autonomy → verify → done
```

- **discuss**：先读需求，写计划和验收判据；这个阶段写文件、跑命令、
  提交一律拒绝；
- **confirm**：必须有一次显式确认。命令行是 `--yes`，TUI 是按 `y`；
- **autonomy**：模型每轮只产出一个工具调用，执行、记日志、再继续；
- **verify**：每次改动后必须有一条通过的验收命令，否则 `done` 会被
  证据闸门直接拒绝；
- **done**：只认“最后改动之后跑过的通过证据”。

这不是 prompt 里写一句“请先确认”的君子协定，是代码里的硬闸门。

配套工具 30 个：文件读写/精确编辑/补丁、glob/grep、C6 词法器驱动的
repo_map 和引用查找、run/build/test、git status/diff/commit/worktree、
计划待办、记忆、worker/监工汇总、ask_user。

TUI 也不是聊天窗口。它是任务控制台：任务、计划、待办、证据、worker、
会话事件，一屏看完。`r` 开一轮，agent 跑在 **fork 出来的子进程**里，
父进程继续 `await c6_io(0, EV_READ)` 接按键、重绘；子进程退出时 watcher
协程从管道醒来，再把结果打回面板。渲染不被 agent 卡住，这才是控制台。

---

## 用 C6，不是把 C 改个后缀

C6 原生化不是口号，是每个模块都要过的门槛：

- 字符串用 `Str` / `char[:]` / `S()`，不是裸 `char *`；
- 失败路径用 `T!error` + `try` / `catch` / `err`，不是 `int` 哨兵；
- 清理用 `defer` / `errdefer`；
- 多态用 `interface`，自动生成 vtable；
- 并发用 `async` / `await` / `co`，不手写 poll 状态机；
- 测试用语言内建 `test "..." { }`；
- 解析 C6 代码用 `std.analysis.lex`，不是按行正则猜。

顺手也修了三个编译器/标准库的硬问题：

1. `interface` 方法不能写 `T!error`——解析器把可失败标记泄漏给下一条声明；
2. `struct S s = *p;` 只拷贝第一个成员，`Lexer copy = *self` 因此丢掉
   `pos/line`；
3. TLS 1.3 的 `signature_scheme` 编号写反，OpenSSL 直接回
   `no suitable signature algorithm`。

前两个修在 c6c，已合入主分支；第三个修在 std，已随本版本发布。

---

## 最硬的一仗：把 TLS 1.3 补进 std

这个版本最费劲的部分，不在 agent，而在“让 HTTPS 真的能连”。

当时 C6 的 `std.net.https` 只有**记录层**：能加解密，没有握手、没有证书
校验、没有 Finished。换句话说，它不是 HTTPS 客户端，只是 HTTPS 的一层皮。

于是我们在 `std.net.tlsclient` 里把整条链补齐：

- ClientHello / ServerHello / EncryptedExtensions / Certificate /
  CertificateVerify / Finished；
- X25519 密钥交换、HKDF 密钥表、transcript hash；
- AES-128-GCM 与 ChaCha20-Poly1305 两种记录层套件；
- 证书链结构校验：有效期、签发者/主题、主机名；
- 以及 HTTP 代理的 `CONNECT` 隧道：先建隧道，再在隧道里握手。

然后被 OpenSSL 教育了两次。

第一次：握手能走到 ServerHello，第一条加密记录就解不开。查到最后，是
`tlsrec` 里手写的 ChaCha20-Poly1305 少了 RFC 8439 的 **pad/length 块**。
自己加密自己解密永远对，和 OpenSSL 一对就露馅。修法不是打补丁，而是
直接改用 `std.encoding.aead`，并把一条 OpenSSL 真实记录固化成回归向量。

第二次：服务器回 `handshake_failure`，日志写 `no suitable signature
algorithm`。原因是 `quictls` 把 `rsa_pss_rsae_sha256` 写成了 `0x0403`
（那是 ECDSA P-256），把 ECDSA 写成了 `0x0503`（那是 P-384）。改回
`0x0804` / `0x0403`，再补上 ECDSA P-256，握手通过。

现在的结果：

- 本地 `openssl s_server` 自签证书，TLS 1.3 + **AES-128-GCM** 通过；
- 同一套代码，**ChaCha20-Poly1305** 通过；
- 套上 HTTP `CONNECT` 代理，longcode 的 HTTPS 供应商仍然完成 4 次模型
  调用、写文件、跑验收、`done`；
- 直接 `https://` 和 `https:// + proxy` 都有端到端记录。

---

## 验证不是嘴说

这个版本交出来的机器证据：

- `make test`：**218 条测试，0 失败**；
- `make link-audit`：**单文件、无 NEEDED、无 PT_INTERP**；
- 10 步 HTTPS 长程演练：`plan_write → todo_write → write_file →
  read_file → edit_file → repo_map → grep → run → git_status → done`，
  10 次模型调用全部落盘，文件内容被正确改掉；
- TLS 1.3 双套件 + CONNECT 代理，对本地 OpenSSL/Python 供应商都跑通；
- TUI 后台 agent 冒烟：面板实时显示 `write_file` / `done` 事件，
  父进程不阻塞。

---

## 现在就能跑

需要 C6 编译器（默认 `~/c6`，可用 `make C6_ROOT=...`）：

```sh
git clone git@github.com:c6lang/longcode.git
cd longcode
make build

./build/longcode --demo
./build/longcode --headless "给登录页补测试"       # 只讨论，打印计划后退出
./build/longcode --headless --yes "给登录页补测试" # 确认后自主循环
./build/longcode                                  # TUI 控制台
```

默认 `model: mock`，离线就能跑通整条垂直切片。接真实供应商：

```yaml
# providers/local.yaml
name: local
kind: openai
base_url: https://api.example.com/v1
model: your-model
api_key_env: YOUR_KEY
proxy: http://127.0.0.1:7890   # 可选，HTTP/HTTPS 都支持 CONNECT
```

```sh
LONGCODE_PROVIDER=local ./build/longcode --headless --yes "修一个 bug"
```

---

## 诚实的边界

这不是一个“已经完美”的 1.0，边界必须说清楚：

- **证书验签还没做**：目前做的是证书链结构校验（有效期、签发者/主题、
  主机名），RSA/ECDSA 签名验证还需要调用方回调或后续补 std 原语。
  敌对网络里请自行加验签，或等下一版；
- **没有流式 SSE**：模型调用是完整 JSON 非流式；TUI 通过 JSONL 事件看
  进度，不是逐 token；
- **HTTP/1.1**：没有 HTTP/2；
- **worker/监工还是台账**：TUI 的 agent 已经 fork 后台化，但真正的多
  worker 进程调度还在路上；
- **平台**：先交付 x86-64 Linux 静态 ELF。

这些不是藏在角落的“已知问题”，是这份发布说明的一部分。先把能跑通的
做到极致，再补下一块。

---

## 最后

longcode 不试图成为所有人的 AI 助手。它只做一件事：

**把一条编程任务，自主地、可验收地做完。**

如果你也受够了“装一个 agent 先装三个运行时”，欢迎试试这个 68 MB 的
单文件；如果它哪一步不够硬，直接来仓库开 issue。

- GitHub：<https://github.com/c6lang/longcode>
- v0.1.0 Release：<https://github.com/c6lang/longcode/releases/tag/v0.1.0>
- License：MIT，与 c6 一致。

**Star、试用、拍砖，都欢迎。**
