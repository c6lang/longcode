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

.PHONY: all build test check run link-audit clean

all: build

build:
	$(C6C) build

test:
	$(C6C) test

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

run: build
	./build/longcode $(ARGS)

clean:
	$(C6C) clean
