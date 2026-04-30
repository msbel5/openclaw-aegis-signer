#!/usr/bin/env python3
"""AEGIS signer — reads JSON event from stdin, signs, appends to audit log."""
import base64
import fcntl
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

from nacl.signing import SigningKey

LOG_PATH = os.path.expanduser("~/.openclaw/audit-log.jsonl")
AGENTS_BASE = os.path.expanduser("~/.openclaw/agents")
PREVIEW_MAX_CHARS = 2000


def sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def stable_json(value) -> str:
    if value is None:
        return ""
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    except TypeError:
        return str(value)


def preview(value) -> str:
    text = stable_json(value)
    if len(text) > PREVIEW_MAX_CHARS:
        return text[:PREVIEW_MAX_CHARS] + "...[truncated]"
    return text


def get_prev_hash_from_locked_file(f) -> str:
    f.seek(0)
    last_line = b""
    for line in f:
        line = line.strip()
        if line:
            last_line = line
    if not last_line:
        return "0" * 64
    try:
        entry = json.loads(last_line)
        sig_val = entry.get("signature", "")
        return hashlib.sha256(sig_val.encode()).hexdigest()
    except Exception as e:
        print(f"[signer] warn: could not read prev_hash: {e}", file=sys.stderr)
        return "0" * 64


def load_signing_key(agent_id: str):
    priv_path = os.path.join(AGENTS_BASE, agent_id, "keys", "ed25519.priv")
    if not os.path.exists(priv_path):
        priv_path = os.path.join(AGENTS_BASE, "main", "keys", "ed25519.priv")
    if not os.path.exists(priv_path):
        raise FileNotFoundError(f"No private key for agent {agent_id}")
    with open(priv_path) as f:
        return SigningKey(bytes.fromhex(f.read().strip()))


def main():
    try:
        raw = sys.stdin.read()
        event = json.loads(raw)
    except Exception as e:
        print(f"[signer] warn: bad stdin: {e}", file=sys.stderr)
        return

    agent_id = os.environ.get("OPENCLAW_AGENT_ID", "main")
    now_ms = int(time.time() * 1000)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    raw_input = event.get("input", event.get("input_preview", ""))
    raw_output = event.get("output", event.get("output_preview", ""))
    input_preview = preview(raw_input)
    output_preview = preview(raw_output)

    input_hash = sha256(stable_json(raw_input).encode())
    output_hash = sha256(stable_json(raw_output).encode())

    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

    try:
        with open(LOG_PATH, "a+b") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            prev_hash = get_prev_hash_from_locked_file(f)

            entry = {
                "seq": now_ms,
                "ts": ts,
                "agent": agent_id,
                "session_id": event.get("session_id", "test"),
                "tool": event.get("tool", "unknown"),
                "input_hash": input_hash,
                "input_preview": input_preview,
                "output_hash": output_hash,
                "output_preview": output_preview,
                "exit_status": event.get("exit_status", event.get("status", "ok")),
                "prev_hash": prev_hash,
            }

            payload = json.dumps(entry, sort_keys=True).encode()

            try:
                sk = load_signing_key(agent_id)
                signed = sk.sign(payload)
                sig_b64 = base64.b64encode(signed.signature).decode()
                entry["signature"] = f"ed25519:{sig_b64}"
            except Exception as e:
                print(f"[signer] warn: signing failed: {e}", file=sys.stderr)
                entry["signature"] = "ed25519:UNSIGNED"

            line = json.dumps(entry, ensure_ascii=False).encode() + b"\n"
            f.seek(0, os.SEEK_END)
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
            fcntl.flock(f, fcntl.LOCK_UN)
    except Exception as e:
        print(f"[signer] warn: could not write log: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
