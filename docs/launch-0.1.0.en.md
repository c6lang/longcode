# Stop Shipping Your Coding Agent With a Runtime. This One Is a 68 MB Static ELF.

**longcode 0.1.0 is out.**

5,944 lines of C6. 20 `.c6` files. 30 tools. 218 tests. Zero runtime
dependencies. `file` says exactly one thing: `statically linked`.

Repo: <https://github.com/c6lang/longcode>
Release: <https://github.com/c6lang/longcode/releases/tag/v0.1.0>

---

## Why build another agent?

Because installing most coding agents looks like this: install Python,
install Node, install a package manager, install a plugin marketplace.
You wanted it to change one line of code, and it moved half the internet
onto your laptop.

longcode takes the other road: **autonomous programming only.** Not a
general assistant. Not a chat app. No plugins. No MCP. No DSH
compatibility. It turns one programming request into a verifiable code
change, then stops.

To prove the road is real, we pushed the constraints to the extreme:

- Written from scratch in C6, with no agent framework underneath;
- Ships as a single static ELF with no `DT_NEEDED` and no `PT_INTERP`;
- No Node, Python, browser, or plugin runtime;
- Acceptance is three commands: `make build`, `make test`,
  `make link-audit`.

The result: **68,481,664 bytes. One file. Copy it to any x86-64 Linux
box and run it.**

---

## It is not a chat window with a terminal

The core of longcode is a state machine:

```text
discuss → confirm → autonomy → verify → done
```

- **discuss**: read the request, write a plan and acceptance criteria.
  Writes, command execution, and commits are hard-rejected at this stage;
- **confirm**: an explicit confirmation is mandatory. `--yes` on the
  command line, `y` in the TUI;
- **autonomy**: the model emits exactly one tool call per round; execute,
  log, repeat;
- **verify**: every change must be followed by a passing acceptance
  command. Otherwise the evidence gate rejects `done`;
- **done**: only evidence produced *after the last change* counts.

This is not a polite request in a prompt. It is a gate in the code.

Thirty tools come with it: file read/write/edit/patch, glob/grep, a
C6-lexer-driven repo map and reference finder, run/build/test, git
status/diff/commit/worktree, plans and todos, memory, workers and a
monitor summary, and `ask_user`.

The TUI is not a chat app either. It is a task console: task, plan,
todos, evidence, workers, and session events on one screen. Pressing
`r` runs the agent in a **forked child process**; the parent keeps
`await c6_io(0, EV_READ)` alive for keys and redraws. When the child
exits, a watcher coroutine wakes on a pipe and paints the result. The
render loop never blocks on the agent. That is what a console should be.

---

## C6, not C with a new file extension

Using C6 natively is not a slogan here; every module has to pass the
gate:

- Strings are `Str` / `char[:]` / `S()`, not naked `char *`;
- Failure paths are `T!error` + `try` / `catch` / `err`, not `int`
  sentinels;
- Cleanup is `defer` / `errdefer`;
- Polymorphism is `interface`, with generated vtables;
- Concurrency is `async` / `await` / `co`, not a hand-written poll state
  machine;
- Tests are built-in `test "..." { }` blocks;
- Parsing C6 uses `std.analysis.lex`, not line-oriented regex guesses.

Along the way we had to fix three real compiler/stdlib bugs:

1. `interface` methods could not declare `T!error`; the parser leaked
   the fallible flag into the next declaration;
2. `struct S s = *p;` copied only the first member, so
   `Lexer copy = *self` lost `pos/line`;
3. TLS 1.3 `signature_scheme` IDs were swapped, so OpenSSL answered
   `no suitable signature algorithm`.

The first two were fixed in c6c and merged into main. The third was
fixed in std and ships with this release.

---

## The hardest fight: putting TLS 1.3 into std

The hardest part of this release was not the agent. It was making HTTPS
actually connect.

At the time, C6's `std.net.https` had only a **record layer**: it could
encrypt and decrypt, but had no handshake, no certificate validation,
and no Finished message. In other words, it was not an HTTPS client. It
was a skin around HTTPS.

So `std.net.tlsclient` fills in the whole chain:

- ClientHello / ServerHello / EncryptedExtensions / Certificate /
  CertificateVerify / Finished;
- X25519 key exchange, HKDF key schedule, transcript hashes;
- AES-128-GCM and ChaCha20-Poly1305 record ciphers;
- Certificate-chain structural checks: validity, issuer/subject,
  hostname;
- HTTP proxy `CONNECT` tunnels: build the tunnel first, then handshake
  inside it.

Then OpenSSL taught us two lessons.

Lesson one: the handshake reached ServerHello, and the first encrypted
record failed to decrypt. The hand-written ChaCha20-Poly1305 in
`tlsrec` was missing RFC 8439's **pad/length block**. Encrypting and
decrypting with itself always worked; interoperating with OpenSSL
exposed it immediately. The fix was not a patch: we switched to
`std.encoding.aead` and froze a real OpenSSL record into a regression
vector.

Lesson two: the server returned `handshake_failure` with
`no suitable signature algorithm`. `quictls` had assigned
`rsa_pss_rsae_sha256` the value `0x0403` (which is ECDSA P-256) and
ECDSA the value `0x0503` (which is P-384). Correcting them to
`0x0804` / `0x0403` and adding ECDSA P-256 made the handshake pass.

Today:

- Local `openssl s_server` with a self-signed cert, TLS 1.3 with
  **AES-128-GCM**: pass;
- Same code, **ChaCha20-Poly1305**: pass;
- Behind an HTTP `CONNECT` proxy, the longcode HTTPS provider still
  completes four model calls, writes a file, runs acceptance, and
  reaches `done`;
- Direct `https://` and `https:// + proxy` both have end-to-end runs.

---

## Verification, not vibes

The machine evidence shipped with this version:

- `make test`: **218 tests, 0 failures**;
- `make link-audit`: **single file, no NEEDED, no PT_INTERP**;
- A 10-step HTTPS long-horizon drill:
  `plan_write → todo_write → write_file → read_file → edit_file →
  repo_map → grep → run → git_status → done`; all 10 model calls
  landed, and the file content was edited correctly;
- TLS 1.3 with both ciphers plus CONNECT proxy, verified against local
  OpenSSL and Python providers;
- TUI background agent smoke test: the panel showed live `write_file` /
  `done` events while the parent stayed responsive.

---

## Run it now

You need the C6 compiler (defaults to `~/c6`; override with
`make C6_ROOT=...`):

```sh
git clone git@github.com:c6lang/longcode.git
cd longcode
make build

./build/longcode --demo
./build/longcode --headless "add tests for the login page"       # discuss only
./build/longcode --headless --yes "add tests for the login page" # autonomous
./build/longcode                                                 # TUI console
```

The default is `model: mock`, so the whole vertical slice runs offline.
To use a real provider:

```yaml
# providers/local.yaml
name: local
kind: openai
base_url: https://api.example.com/v1
model: your-model
api_key_env: YOUR_KEY
proxy: http://127.0.0.1:7890   # optional; HTTP and HTTPS CONNECT supported
```

```sh
LONGCODE_PROVIDER=local ./build/longcode --headless --yes "fix a bug"
```

---

## The honest edge

This is not a “perfect 1.0,” and the edges belong in the announcement:

- **Certificate signature verification is not implemented yet.** We do
  structural chain checks (validity, issuer/subject, hostname), but
  RSA/ECDSA signature verification still needs a caller callback or
  native std primitives. On hostile networks, add verification or wait
  for the next release;
- **No SSE streaming.** Model calls are complete, non-streaming JSON.
  The TUI shows progress via JSONL events, not token-by-token output;
- **HTTP/1.1 only.** No HTTP/2;
- **Workers and monitoring are still a ledger.** The TUI agent is a real
  background fork, but full multi-worker process scheduling is next;
- **Platform:** x86-64 Linux static ELF first.

These are not hidden “known issues.” They are part of this release.
Make what works excellent first; add the next block later.

---

## Last word

longcode does not try to be everyone's AI assistant. It does one thing:

**Take one programming task and finish it autonomously, with evidence.**

If you are tired of installing three runtimes before installing an
agent, try this 68 MB single file. If a step is not solid enough, open
an issue.

- GitHub: <https://github.com/c6lang/longcode>
- v0.1.0 release: <https://github.com/c6lang/longcode/releases/tag/v0.1.0>
- License: MIT, same as c6.

**Star it, run it, break it.**
