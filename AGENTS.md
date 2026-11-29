# AGENTS.md — longcode 编码规范

## 0. 第一条铁律：C6 语言特性优先

这是本仓库最重要的约定，**每个改动都要过这一条**：

> 先问「C6 已经有什么」，再决定写什么。
> 禁止把 C6 当 C 用；禁止在 std 已有实现时自己再造一遍。

### 0.1 必须优先复用的特性

| 需求 | 用 C6 的 | 不要写成 |
|---|---|---|
| 字符串 | `Str` / `char[:]` / `S()` | 裸 `char *` + 手动 `strlen` |
| 失败传播 | `T!error` + `try` / `catch` | `int rc` 逐层手传 |
| 带消息的错误 | `return err(id, msg)` | 返回 `-1` 再查全局变量 |
| 清理 | `defer` / `errdefer` | 每个出口手写 free/close |
| 遍历 | `foreach` | 下标 `for (i = 0; i < n; i++)` |
| 拼文本 | `f"..{expr}.."` / `@f".."` | `snprintf` 拼缓冲 |
| 多态 | `interface` | 函数指针表 + 手写 vtable |
| 容器 | `Vec@T` / `Map@K,V` / `Arena` | 手写动态数组/哈希/链表 |
| 闭包 | 函数字面量 | 全局函数 + 全局状态 |
| 并发/IO | `async` / `await` / `co` / `task` | 手写 poll 状态机 |
| 测试 | `test "..." { }` | 另建测试框架 |
| JSON/YAML/HTTP/压缩/正则 | `std.data.*` / `std.net.*` / `std.encoding.*` | 自己写解析器 |

### 0.2 禁止的写法

- 新代码里出现「裸 `char *` 当字符串」——只有 libc/系统调用边界允许，
  进业务层立刻转成 `Str`；
- 自己写 `int` 返回码、自己定义错误号常量——用 `enum Error` 号段 +
  `T!error`；
- 自己写可变长数组、链表、哈希表、格式化函数、参数解析器、事件循环；
- 用 `goto cleanup` 组织清理——用 `defer`；
- 用全局可变状态在模块间传值——用参数、闭包或显式的 `struct`；
- 复制粘贴一段 C 代码进 `.c6` 就算「用 C6 写的」。

### 0.3 每个新模块的自查

提交前逐条打勾（缺一条就不算完成）：

- [ ] `module` + `import`，模块名与路径一致；
- [ ] 对外接口用 `Str`/切片/结构体，不用裸指针当字符串；
- [ ] 可失败路径是 `T!error`，调用方 `try` 或 `catch`；
- [ ] 资源清理是 `defer`/`errdefer`；
- [ ] 至少一处 `foreach`、一处 `f".."`（有文本输出时）；
- [ ] 至少一个 `test "..." { }` 块且 `make test` 通过；
- [ ] 先查过 `std/`：没有重复实现已有模块；
- [ ] 需要多态/容器时，先考虑 `interface`/`Vec@T` 而不是手写。

## 1. 代码硬指标

| 规范 | 指标 | 怎么量 |
|---|---|---|
| 文件长度 | ≤ 2000 行 | `wc -l <file>` |
| 函数长度 | ≤ 100 行 | 从签名行到配对 `}` |
| 行宽 | ≤ 80 字符（Unicode 码点） | `make lint-size` |

- 4 空格缩进，不用制表符；
- 一文件一模块，模块名就是路径：`module lc.tools.fs;` 在
  `src/lc/tools/fs.c6`；
- 新符号带模块前缀（`lcfg_*`、`ltool_*`），避免合并命名空间撞名；
- 只在避免环的前提下用 `@T`；请求级生命周期优先 `Arena`；
- 宏不进 `f".."`（C6 不在插值里展开宏），也不跨 `import` 传递。

## 2. 提交门禁

提交前四条全绿，缺一条不提交：

```sh
make build      # c6c 构建
make test       # 先过 make lint-size，再 c6c test 跑全部 test 块
make test-e2e   # 伪终端垂直切片
make link-audit # 单文件静态 ELF 判据
```

提交信息写清「用了哪些 C6 特性」——这是给下一个人看的示范。
