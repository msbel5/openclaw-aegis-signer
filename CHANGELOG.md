# Changelog

## 1.0.1 — 2026-04-30

- Register OpenClaw internal `command` events so command-driven tool activity
  is signed even when experimental plugin hook events are not emitted.
- Fix audit-chain races by reading the previous hash under the same file lock
  used for appending the next record.
- Hash canonical JSON payloads while keeping bounded previews for inspection.
- Flush and fsync audit records after each append.

## 1.0.0 — 2026-04-29

Initial release.

- `index.js`: ESM plugin using `definePluginEntry` from `openclaw/plugin-sdk/plugin-entry`.
- Subscribes to `after_tool_call` and `tool_result_persist` hook events.
- Spawns `~/.openclaw/aegis/signer.py` (Python + pynacl) per tool call.
- Audit log written to `~/.openclaw/audit-log.jsonl` (Ed25519 + SHA-256 chain).
- Companion `verifier.py` validates the chain end-to-end.
- Companion `genkeys.py` generates per-agent keypairs (one-shot setup).
- Tested against OpenClaw 2026.4.26 on Raspberry Pi 5 (arm64).

### Known limitations (v1)

- Hook fires only after_tool_call, not before. v2 will add pre-execution
  signing for stronger non-repudiation.
- Subprocess invocation adds ~30-50 ms latency per tool call.
- Requires `--dangerously-force-unsafe-install` due to `child_process` use.
- Manual setup of Python venv + scripts (no auto-install of signer side).

### Planned (v1.1)

- Bundled signer (pure JS Ed25519 via tweetnacl) — eliminates Python
  dependency and the unsafe-install gate.
- Hook on `before_tool_call` for pre-execution provenance.
- Built-in verifier as MCP tool (Inspector calls it natively).
