#!/usr/bin/env python3
"""longcode 代码硬指标门禁：文件/函数长度、行宽、制表符。"""
from __future__ import annotations

import sys
from pathlib import Path

MAX_FILE_LINES = 2000
MAX_FUNCTION_LINES = 100
MAX_LINE_WIDTH = 80

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def strip_comments_and_strings(line: str, in_block: bool) -> tuple[str, bool]:
    """把注释/字符串里的花括号去掉；函数长度只看代码结构。"""
    out: list[str] = []
    i = 0
    quote = ""
    while i < len(line):
        if in_block:
            end = line.find("*/", i)
            if end < 0:
                return "".join(out), True
            i = end + 2
            in_block = False
            continue
        if quote:
            ch = line[i]
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        pair = line[i:i + 2]
        if pair == "/*":
            in_block = True
            i += 2
            continue
        if pair == "//":
            break
        ch = line[i]
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    rel = path.relative_to(ROOT)

    if len(lines) > MAX_FILE_LINES:
        problems.append(f"{rel}:1: 文件 {len(lines)} 行，超过 {MAX_FILE_LINES}")
    for n, line in enumerate(lines, 1):
        width = len(line)
        if width > MAX_LINE_WIDTH:
            problems.append(f"{rel}:{n}: 行宽 {width} > {MAX_LINE_WIDTH}")
        if "\t" in line:
            problems.append(f"{rel}:{n}: 使用了制表符缩进")

    depth = 0
    start = 0
    in_block = False
    for n, line in enumerate(lines, 1):
        code, in_block = strip_comments_and_strings(line, in_block)
        before = depth
        for ch in code:
            if ch == "{":
                if depth == 0:
                    start = n
                depth += 1
            elif ch == "}":
                depth -= 1
        if before == 0 and depth == 0 and start > 0:
            size = n - start + 1
            if size > MAX_FUNCTION_LINES:
                problems.append(
                    f"{rel}:{start}: 函数 {size} 行 > {MAX_FUNCTION_LINES}"
                )
            start = 0
    if depth != 0:
        problems.append(f"{rel}: 括号不平衡（末尾深度 {depth}）")
    return problems


def main() -> int:
    if not SRC.is_dir():
        print("lint-size: 找不到 src/")
        return 2
    problems: list[str] = []
    files = sorted(SRC.rglob("*.c6"))
    for path in files:
        problems.extend(check_file(path))
    if problems:
        for problem in problems:
            print(problem)
        print(f"lint-size: {len(problems)} 处越界（检查了 {len(files)} 个文件）")
        return 1
    print(f"lint-size: ok（{len(files)} 个文件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
