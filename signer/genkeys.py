#!/usr/bin/env python3
"""Generate Ed25519 keypairs for AEGIS agents."""
import json
import os
import stat

from nacl.signing import SigningKey

AGENT_IDS = ["liaison", "captain", "builder", "inspector", "archivist", "main"]
BASE = os.path.expanduser("~/.openclaw/agents")

pubkeys = {}

for agent_id in AGENT_IDS:
    key_dir = os.path.join(BASE, agent_id, "keys")
    os.makedirs(key_dir, exist_ok=True)
    priv_path = os.path.join(key_dir, "ed25519.priv")

    if os.path.exists(priv_path):
        with open(priv_path) as f:
            priv_hex = f.read().strip()
        sk = SigningKey(bytes.fromhex(priv_hex))
        print(f"[{agent_id}] existing key loaded")
    else:
        sk = SigningKey.generate()
        priv_hex = sk.encode().hex()
        with open(priv_path, "w") as f:
            f.write(priv_hex)
        os.chmod(priv_path, stat.S_IRUSR | stat.S_IWUSR)
        print(f"[{agent_id}] new key generated")

    pub_hex = sk.verify_key.encode().hex()
    pubkeys[agent_id] = pub_hex

pub_path = os.path.join(BASE, "_pubkeys.json")
with open(pub_path, "w") as f:
    json.dump(pubkeys, f, indent=2)
os.chmod(pub_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
print(f"Public registry written to {pub_path}")
