// AEGIS Signer — canonical OpenClaw plugin (uses definePluginEntry from SDK)
//
// Subscribes to after_tool_call (and tool_result_persist as backup) and pipes
// the event JSON to ~/.openclaw/aegis/signer.py via subprocess. signer.py
// appends an Ed25519-signed entry to ~/.openclaw/audit-log.jsonl.
//
// Fail-soft: never throw, never block. If signer.py crashes or python is
// missing, log a warning and let the tool call proceed normally.

import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import { spawn } from "node:child_process";

const SIGNER_PYTHON = "/home/msbel/.openclaw/aegis/.venv/bin/python";
const SIGNER_SCRIPT = "/home/msbel/.openclaw/aegis/signer.py";

function pickAgentId(event) {
  return (
    event?.agentId ||
    event?.agent ||
    event?.context?.agentId ||
    process.env.OPENCLAW_AGENT_ID ||
    "main"
  );
}

function pickSessionId(event) {
  return (
    event?.sessionId ||
    event?.context?.sessionId ||
    event?.runId ||
    "unknown"
  );
}

function buildPayload(eventType, event) {
  return {
    type: eventType,
    agent: pickAgentId(event),
    session_id: pickSessionId(event),
    tool: event?.toolName || event?.tool || "unknown",
    input: event?.params ?? event?.input ?? {},
    output: event?.result ?? event?.output ?? null,
    status: event?.status ?? (event?.error ? "error" : "ok"),
  };
}

function fireSigner(payload) {
  return new Promise((resolve) => {
    try {
      const proc = spawn(SIGNER_PYTHON, [SIGNER_SCRIPT], {
        env: { ...process.env, OPENCLAW_AGENT_ID: payload.agent },
        stdio: ["pipe", "pipe", "pipe"],
      });
      proc.on("error", () => resolve());
      proc.on("close", () => resolve());
      proc.stdin.write(JSON.stringify(payload));
      proc.stdin.end();
    } catch {
      resolve();
    }
  });
}

export default definePluginEntry({
  id: "aegis-signer",
  name: "AEGIS Signer",
  description: "Ed25519-sign every tool call into ~/.openclaw/audit-log.jsonl (Phase 3 #2 — fabrication permanent fix)",
  register(api) {
    if (!api || typeof api.on !== "function") return;

    api.on("after_tool_call", async (event) => {
      try {
        await fireSigner(buildPayload("after_tool_call", event));
      } catch {
        /* fail-soft */
      }
    });

    api.on("tool_result_persist", async (event) => {
      try {
        await fireSigner(buildPayload("tool_result_persist", event));
      } catch {
        /* fail-soft */
      }
    });
  },
});
