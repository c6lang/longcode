# longcode

**自主编程 agent，不是通用 agent。** 给它一条要改的代码需求，它先把
需求谈清楚、给出验收判据，人确认后进入自主循环：读仓库 → 改代码 →
构建 → 测试 → 验证 → 提交，直到做完或卡住。TUI 是任务控制台，不是
聊天 App。

一句话：**longcode 只做「把一条编程任务自主做完」这一件事。**

## 状态

0.1.0 骨架：CLI、配置、单文件静态交付判据已经就位；自主循环、工具集、
异步 TUI 正在按 [docs/design.md](docs/design.md) 落地。

## 构建

依赖 C6 编译器 `c6c`（默认取 `~/c6` 源码树里的构建产物）：

```sh
make build          # 产物 build/longcode
make test           # 跑所有 test "..." { } 块
make link-audit     # 交付判据：单文件、无 NEEDED、无 PT_INTERP
make run ARGS="--demo"
```

换机器时：

```sh
make C6_ROOT=/path/to/c6 build
```

`c6c.yaml` 里的 `include: /home/winger/c6` 是**构建期**的 std 模块搜索
路径；产物本身不依赖它。

## 交付形态

- 单个静态 ELF（`file` 报 `statically linked`）；
- 无 `PT_INTERP`、无 `DT_NEEDED`：拷到任意 x86-64 Linux 就能跑；
- 不引 Node/Python/浏览器/插件运行时；
- `make link-audit` 是每次构建的机器判据。

## 设计

见 [docs/design.md](docs/design.md)：状态机、工具协议、异步 TUI、
验证闸门、监工模式与路线图。

## 许可

MIT
