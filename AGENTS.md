# AGENTS.md — longcode 编码规范

三条硬指标，新代码必须满足：

| 规范 | 指标 | 怎么量 |
|---|---|---|
| 文件长度 | ≤ 2000 行 | `wc -l <file>` |
| 函数长度 | ≤ 100 行 | 从 `fn`/签名行到配对 `}` |
| 行宽 | ≤ 80 字符（Unicode 码点） | `make lint-size`（待补） |

- 4 空格缩进，不用制表符；
- 一文件一模块，模块名就是路径：`module lc.tools.fs;` 在
  `src/lc/tools/fs.c6`；
- 新符号带模块前缀（`lcfg_*`、`ltool_*`），避免合并命名空间撞名；
- 资源拿到就 `defer`/`errdefer`，不要靠每条出口手写清理；
- 可失败的函数用 `T!error`，调用方 `try` 或 `catch`，不要吞错误；
- 只在避免环的前提下用 `@T`；请求级生命周期优先 `Arena`；
- 每个模块至少一个 `test "..." { }` 块；改行为先改测试；
- 提交前：`make build`、`make test`、`make link-audit` 全绿。
