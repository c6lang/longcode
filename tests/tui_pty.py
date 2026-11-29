#!/usr/bin/env python3
"""TUI 端到端：在伪终端里驱动 build/longcode，验证画面/按键/状态快照。

只依赖 Python 3 标准库。构建走 `make build`（脚本不自己编）：
    make build && python3 tests/tui_pty.py
或：
    make test-e2e

检查项：
  1. 备用屏进入/退出序列都在；
  2. 画面上有标题、输入行、快捷键行；
  3. `?` 打开帮助浮层、再按 `?` 收回；
  4. agent 跑完（mock），脚注出现「已完成」；
  5. `.longcode/state.json` 里有 goal/evidence/待办/事件；
  6. 会话日志至少有 task + 工具 + done；
  7. `q` 正常退出（退出码 0）；
  8. 非 TTY 时退回行模式也能跑完。
"""

import json
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import fcntl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "build", "longcode")
TASK = "写个证明"
ANSI_CSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]")
ANSI_OSC = re.compile(rb"\x1b\][^\x07]*\x07")


def plain(data):
    data = ANSI_OSC.sub(b"", data)
    data = ANSI_CSI.sub(b"", data)
    return data.decode("utf-8", "replace")


def read_for(master, seconds):
    out = b""
    end = time.time() + seconds
    while time.time() < end:
        left = max(0.0, end - time.time())
        ready, _, _ = select.select([master], [], [], min(0.1, left))
        if not ready:
            continue
        try:
            chunk = os.read(master, 65536)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    return out


def run_pty(args, keys, rows=12, cols=40, wait_done=8.0):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ,
                struct.pack("HHHH", rows, cols, 0, 0))
    work = tempfile.mkdtemp(prefix="lc-tui-")
    env = dict(os.environ, NO_COLOR="1", TERM="xterm-256color")
    proc = subprocess.Popen([BIN] + args, cwd=work, env=env,
                            stdin=slave, stdout=slave, stderr=slave,
                            close_fds=True)
    os.close(slave)
    buf = b""
    for delay, data in keys:
        buf += read_for(master, delay)
        if data:
            os.write(master, data)
    deadline = time.time() + wait_done
    while time.time() < deadline:
        buf += read_for(master, 0.2)
        if "已完成" in plain(buf):
            break
    os.write(master, b"q")
    buf += read_for(master, 0.5)
    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    os.close(master)
    return work, buf, rc


def load_state(work):
    path = os.path.join(work, ".longcode", "state.json")
    if not os.path.isfile(path):
        return {}, path
    with open(path, "rb") as f:
        return json.load(f), path


def wait_state(work, goal, seconds=8.0):
    """等某个目标的 worker 把 done 写进快照，超时返回空字典。"""
    end = time.time() + seconds
    while time.time() < end:
        state, _ = load_state(work)
        kinds = [e.get("kind") for e in state.get("events", [])]
        if state.get("goal") == goal and "done" in kinds:
            return state
        time.sleep(0.1)
    return {}


def run_pty_two_tasks():
    """同一个控制台里连续跑两轮，检查父进程追平日志序号。"""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ,
                struct.pack("HHHH", 14, 50, 0, 0))
    work = tempfile.mkdtemp(prefix="lc-tui-two-")
    env = dict(os.environ, NO_COLOR="1", TERM="xterm-256color")
    proc = subprocess.Popen([BIN], cwd=work, env=env,
                            stdin=slave, stdout=slave, stderr=slave,
                            close_fds=True)
    os.close(slave)
    buf = b""

    def send(data):
        nonlocal buf
        os.write(master, data)
        buf += read_for(master, 0.8)

    for goal in ("第一任务", "第二任务"):
        send(goal.encode("utf-8"))
        send(b"\r")
        send(b"y")
        wait_state(work, goal)
    os.write(master, b"q")
    buf += read_for(master, 0.5)
    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    os.close(master)
    return work, buf, rc


def run_pty_resume(goal):
    """先落一份 state.json，再用 --resume 启动 TUI。"""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ,
                struct.pack("HHHH", 12, 50, 0, 0))
    work = tempfile.mkdtemp(prefix="lc-tui-resume-")
    os.mkdir(os.path.join(work, ".longcode"))
    state = {"goal": goal, "ask": "", "todos": [], "events": [],
             "workers": [], "evidence": 0}
    with open(os.path.join(work, ".longcode", "state.json"), "w",
              encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
    env = dict(os.environ, NO_COLOR="1", TERM="xterm-256color")
    proc = subprocess.Popen([BIN, "--resume"], cwd=work, env=env,
                            stdin=slave, stdout=slave, stderr=slave,
                            close_fds=True)
    os.close(slave)
    buf = read_for(master, 1.0)
    os.write(master, b"\x1b")
    buf += read_for(master, 0.2)
    os.write(master, b"q")
    buf += read_for(master, 0.5)
    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    os.close(master)
    return work, buf, rc


def main():
    if not os.path.isfile(BIN):
        print("缺少", BIN, "（先 make build）", file=sys.stderr)
        return 2
    checks = []

    def check(name, ok, detail=""):
        checks.append(ok)
        print(("PASS: " if ok else "FAIL: ") + name
              + ("" if ok else " " + detail))

    work, buf, rc = run_pty(
        ["--yes", TASK],
        keys=[(0.6, b"?"), (0.6, b"?"), (0.6, None)],
    )
    text = plain(buf)
    check("备用屏进入与退出", b"\x1b[?1049h" in buf and b"\x1b[?1049l" in buf)
    check("标题与输入行", "任务控制台" in text and "❯" in text, text[-300:])
    check("快捷键行", "tab 面板" in text and "y 确认" in text)
    check("帮助浮层打开又收回", "ctrl-l" in text and "确认计划" in text)
    check("agent 跑完", "已完成" in text, text[-300:])
    check("退出码为 0", rc == 0, "rc=%d" % rc)

    state, _ = load_state(work)
    check("快照 goal", state.get("goal") == TASK, repr(state.get("goal")))
    check("快照证据", state.get("evidence") == 1)
    check("快照待办", len(state.get("todos", [])) >= 2)
    check("快照事件", len(state.get("events", [])) >= 5)
    kinds = [e.get("kind") for e in state.get("events", [])]
    check("事件含 task/tool/done",
          "task" in kinds and any(k not in ("task", "ask", "answer",
                                            "blocked", "confirmed")
                                  for k in kinds)
          and "done" in kinds, repr(kinds))
    sess = os.path.join(work, ".longcode", "session.jsonl")
    with open(sess, "rb") as f:
        lines = [ln for ln in f.read().splitlines() if ln.strip()]
    check("会话日志行数", len(lines) >= 6, str(len(lines)))

    # 讨论形态：未确认也能提需求；等待确认时还能补充，而不是被
    # 「先按 y」挡在门外。确认之前的任何写文件都属于越权。
    chat_work, chat_buf, chat_rc = run_pty(
        [],
        keys=[
            (0.5, "修复登录页".encode("utf-8")),
            (0.1, b"\r"),
            (1.2, "验收用 make test".encode("utf-8")),
            (0.1, b"\r"),
            (1.2, b"y"),
            (0.2, None),
        ],
    )
    chat_text = plain(chat_buf)
    check("未确认也能向监工提需求", "先按 y 确认计划" not in chat_text
          and "监工：已收到需求" in chat_text, chat_text[-500:])
    check("等待确认时能继续补充", "监工：收到补充" in chat_text
          and "验收用 make test" in chat_text, chat_text[-500:])
    check("讨论后确认并完成", chat_rc == 0 and "已完成" in chat_text,
          "rc=%d" % chat_rc)
    chat_state, _ = load_state(chat_work)
    chat_kinds = [e.get("kind") for e in chat_state.get("events", [])]
    check("确认前没有写文件", "confirmed" in chat_kinds
          and "write_file" in chat_kinds
          and chat_kinds.index("confirmed") < chat_kinds.index("write_file"),
          repr(chat_kinds))
    chat_sess = os.path.join(chat_work, ".longcode", "session.jsonl")
    with open(chat_sess, "rb") as f:
        chat_logs = [json.loads(ln) for ln in f.read().splitlines()
                     if ln.strip()]
    summaries = [e for e in chat_logs
                 if e.get("kind") == "monitor"
                 and "workers=1" in e.get("detail", "")]
    workers = chat_state.get("workers", [])
    wtask = workers[0].get("task", "") if workers else ""
    check("监工收盘汇总",
          bool(summaries) and bool(wtask) and wtask in summaries[-1]["detail"]
          and workers[0].get("state") == 1,
          repr((summaries[-1:] if summaries else [], workers)))

    # 连续两个需求：父进程不写日志，但要追平子进程用掉的序号。
    two_work, two_buf, two_rc = run_pty_two_tasks()
    two_state, _ = load_state(two_work)
    two_kinds = [e.get("kind") for e in two_state.get("events", [])]
    check("连续两个需求都能跑完",
          two_rc == 0 and two_state.get("goal") == "第二任务"
          and "done" in two_kinds and "第二任务" in plain(two_buf),
          "rc=%d goal=%r" % (two_rc, two_state.get("goal")))
    sess = os.path.join(two_work, ".longcode", "session.jsonl")
    with open(sess, "rb") as f:
        logs = [json.loads(ln) for ln in f.read().splitlines() if ln.strip()]
    seqs = [e.get("seq") for e in logs]
    tasks = [e.get("detail") for e in logs if e.get("kind") == "task"]
    check("连续任务序号不重号",
          seqs == list(range(len(seqs)))
          and tasks == ["第一任务", "第二任务"], repr((seqs, tasks)))

    # 非 TTY：setup 失败后应退回行模式并跑完。
    ttyless = tempfile.mkdtemp(prefix="lc-line-")
    proc = subprocess.run([BIN, "--yes", TASK], cwd=ttyless,
                          input=b"", stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=60)
    out = proc.stdout.decode("utf-8", "replace")
    check("非 TTY 退回行模式", proc.returncode == 0 and "退回行模式" in out,
          "rc=%d out=%r" % (proc.returncode, out[-300:]))
    check("行模式也写状态快照",
          os.path.isfile(os.path.join(ttyless, ".longcode", "state.json")))

    resume_work, resume_buf, resume_rc = run_pty_resume("恢复的任务")
    resume_text = plain(resume_buf)
    check("--resume 预填上次目标",
          resume_rc == 0 and "恢复的任务" in resume_text,
          "rc=%d text=%r" % (resume_rc, resume_text[-300:]))

    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(two_work, ignore_errors=True)
    shutil.rmtree(ttyless, ignore_errors=True)
    shutil.rmtree(resume_work, ignore_errors=True)
    bad = checks.count(False)
    print("%d check(s), %d failure(s)" % (len(checks), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
