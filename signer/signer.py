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


def sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def get_prev_hash() -> str:
    if not os.path.exists(LOG_PATH):
        return "0" * 64
    try:
        with open(LOG_PATH, "rb") as f:
            last_line = b""
            for line in f:
                line = line.strip()
                if line:
                    last_line = line
        if not last_line:
            return "0" * 64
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

    input_preview = event.get("input_preview", "")
    output_preview = event.get("output_preview", "")

    input_hash = sha256(input_preview.encode())
    output_hash = sha256(output_preview.encode())
    prev_hash = get_prev_hash()

    entry = {
        "seq": now_ms,
        "ts": ts,
        "agent": agent_id,
        "session_id": event.get("session_id", "test"),
        "tool": event.get("tool", "unknown"),
        "input_hash": input_hash,
        "input_preview": input_preview,
        "output_hash": output_hash,
        "exit_status": event.get("exit_status", "ok"),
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

    line = json.dumps(entry) + "\n"

    try:
        with open(LOG_PATH, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f, fcntl.LOCK_UN)
    except Exception as e:
        print(f"[signer] warn: could not write log: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
