# longcode 构建入口。
#
# 工具链是 c6c（C6 编译器）。默认用本机 c6 源码树里的构建产物；
# 换机器时用 C6_ROOT 指过去：
#   make C6_ROOT=/path/to/c6
#
# 为什么 c6c.yaml 里也写死了 /home/winger/c6：
#   C6 的 std 模块按 std/... 的路径查找，c6c 需要 -I 到 c6 源码树。
#   这一行是构建期依赖，不是运行时依赖；产物本身是 0 依赖的静态 ELF。

C6_ROOT ?= /home/winger/c6
C6C     ?= $(C6_ROOT)/c6c/build/c6c

# 安装位置：默认 ~/.local/bin（一般已在 PATH 里）。
# 换前缀用 make install PREFIX=/usr/local；打包临时根用 DESTDIR。
PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin

.PHONY: all build test test-e2e lint-size check run link-audit install clean

all: build

build:
	$(C6C) build

# c6c 的项目级 test 只收 512 个 test 块（TEST_NAMES[512]），导入的 std
# 测试一多，排在后面的工具测试就被静默丢掉。所以项目级跑一遍之后，再对
# 每个工具模块单独 -test 一遍；单独编译时远不到上限。
test: lint-size
	$(C6C) test
	@for f in src/lc/verify.c6 src/lc/state.c6 src/lc/monitor.c6 \
	         src/lc/llm_reply.c6 src/lc/session.c6 src/lc/term.c6 \
	         src/lc/tui/text.c6 src/lc/tui/frame.c6 \
	         src/lc/tui/keys.c6 src/lc/tui/edit.c6 \
	         src/lc/tui/model.c6 src/lc/tui/view.c6 \
	         src/lc/tools/*.c6; do \
		echo "== test $$f"; \
		$(C6C) -I $(C6_ROOT) -I src -test $$f || exit 1; \
	done

# 代码硬指标：文件/函数长度、行宽、制表符。
lint-size:
	@python3 scripts/lint_size.py

# TUI 端到端：伪终端里跑真二进制。agent / llm 的 test 块会被 512 上限
# 截掉（导入的 std 测试太多）；llm_reply 单独跑，协作层用这条覆盖。
test-e2e: build
	python3 tests/tui_pty.py

check:
	$(C6C) check

# 交付判据：单个静态 ELF，无 PT_INTERP、无 DT_NEEDED。
link-audit: build
	@file build/longcode | grep -q "statically linked"
	@if readelf -dW build/longcode 2>/dev/null | grep -q NEEDED; then \
		echo "link-audit: 出现 DT_NEEDED"; exit 1; fi
	@if readelf -lW build/longcode 2>/dev/null | grep -q INTERP; then \
		echo "link-audit: 出现 PT_INTERP"; exit 1; fi
	@echo "link-audit: ok（单文件、无 NEEDED、无 PT_INTERP）"

# 安装前先过 link-audit：装进 PATH 的必须是判据通过的那一个。
install: link-audit
	install -d "$(DESTDIR)$(BINDIR)"
	install -m 0755 build/longcode "$(DESTDIR)$(BINDIR)/longcode"
	@echo "installed: $(DESTDIR)$(BINDIR)/longcode"

run: build
	./build/longcode $(ARGS)

clean:
	$(C6C) clean
