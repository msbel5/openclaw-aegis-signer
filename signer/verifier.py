#!/usr/bin/env python3
"""AEGIS verifier — checks signatures and chain integrity of audit-log.jsonl."""
import base64
import hashlib
import json
import os
import sys

from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError

LOG_PATH = os.path.expanduser("~/.openclaw/audit-log.jsonl")
PUBKEYS_PATH = os.path.expanduser("~/.openclaw/agents/_pubkeys.json")


def load_pubkeys():
    if not os.path.exists(PUBKEYS_PATH):
        return {}
    with open(PUBKEYS_PATH) as f:
        raw = json.load(f)
    return {k: VerifyKey(bytes.fromhex(v)) for k, v in raw.items()}


def main():
    if not os.path.exists(LOG_PATH):
        print("No audit log found.")
        print("verified: 0 ok, 0 bad, total 0")
        sys.exit(0)

    pubkeys = load_pubkeys()

    with open(LOG_PATH) as f:
        lines = [l.strip() for l in f if l.strip()]

    entries = []
    for line in lines:
        try:
            entries.append(json.loads(line))
        except Exception as e:
            print(f"PARSE ERROR: {e}")

    ok = 0
    bad = 0
    broken_chain = False

    for i, entry in enumerate(entries):
        sig_field = entry.get("signature", "")
        agent = entry.get("agent", "main")

        body = {k: v for k, v in entry.items() if k != "signature"}
        payload = json.dumps(body, sort_keys=True).encode()

        sig_ok = False
        if sig_field.startswith("ed25519:"):
            sig_b64 = sig_field[len("ed25519:"):]
            try:
                sig_bytes = base64.b64decode(sig_b64)
                vk = pubkeys.get(agent)
                if vk is None:
                    print(f"BAD SIGNATURE (no pubkey for agent '{agent}'): seq={entry.get('seq')}")
                    bad += 1
                else:
                    vk.verify(payload, sig_bytes)
                    sig_ok = True
                    ok += 1
            except BadSignatureError:
                print(f"BAD SIGNATURE: seq={entry.get('seq')} agent={agent}")
                bad += 1
            except Exception as e:
                print(f"BAD SIGNATURE (error: {e}): seq={entry.get('seq')}")
                bad += 1
        else:
            print(f"BAD SIGNATURE (missing/malformed): seq={entry.get('seq')}")
            bad += 1

        prev_hash = entry.get("prev_hash", "")
        if i == 0:
            if prev_hash != "0" * 64:
                print(f"BROKEN CHAIN: first entry prev_hash is not zeros: seq={entry.get('seq')}")
                broken_chain = True
        else:
            prev_sig = entries[i - 1].get("signature", "")
            expected = hashlib.sha256(prev_sig.encode()).hexdigest()
            if prev_hash != expected:
                print(f"BROKEN CHAIN: seq={entry.get('seq')} prev_hash mismatch")
                broken_chain = True

    total = ok + bad
    print(f"verified: {ok} ok, {bad} bad, total {total}")

    if bad > 0 or broken_chain:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
