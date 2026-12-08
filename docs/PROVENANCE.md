# Provenance: what Solus took from other open-source agents

Reuse type: **idea** = reimplemented from scratch in Solus (all current
entries; most surveyed agents are TypeScript/Go/Rust, so their code could
not drop into a Python project anyway). **code reused** = vendored verbatim
with copyright/license headers and a NOTICE entry; only MIT/Apache-2.0/BSD
code is eligible, per the owner's rule. kern-ai has no license file, so it
stays idea-only forever, from public docs alone.

| Project | License | Reuse | What Solus ported | Where |
|---|---|---|---|---|
| Nod (nod.n8n.io) | Apache-2.0 (docs) | idea | Approvals with standing "always" rules, schedules with skip-if-overlap, bundled + learned skills, tentative worker memory, history_search, poll backoff + persisted offset, trace log | agent.py, store.py, tools.py, skills/ |
| NousResearch/hermes-agent | MIT | idea | Inline-keyboard approvals, command menu, 👀 reaction + typing keepalive, album debounce, burst-text merging, edited messages, group mention gating, reply-to-origin delivery, photos as photos, ASR hook, MarkdownV2 fallback | telegram.py, agent.py |
| HKUDS/nanobot | MIT | idea | (surveyed: web UI, MCP, Dream memory) - not ported: web UI and MCP don't fit a 66MB phone agent; memory consolidation covered by kern/Letta ideas instead | - |
| sipeed/picoclaw | MIT | idea | Rule-based light-model routing for casual chat (light provider flag), sensitive-data redaction in tool outputs, sub-agent status query (already present as task_status) | llm.py, agent.py, tools.py |
| zeroclaw-labs/zeroclaw | Apache-2.0 | idea | Provider fallback chain with cooldowns (predates this survey), data-directory workspace boundary for file tools (predates); surveyed: sandboxing, SOP engine - too heavy for Termux | llm.py, tools.py |
| oguzbilgic/kern-ai | none (all rights reserved) | idea | Heartbeat self-review loop (opt-in, speaks only when useful), /wyd status line, quiet-unless-addressed group gating (via Hermes batch) | agent.py |
| CopilotKit/openfuse | MIT | idea | Crash recovery of interrupted tasks on boot (its SQL-lease idea), URL watches with dedup alerts and failure backoff (its Goals & Tracking) | agent.py, store.py, tools.py |
| Letta / MemGPT | Apache-2.0 | idea | Core memory block: small agent-editable profile injected into every conversation (memory_update tool); archival recall + conversation history_search already present | agent.py, store.py, tools.py |
| openclaw/openclaw | MIT | idea | Surveyed: gateway/control-plane architecture - not applicable to a single-phone agent; channel philosophy matches Solus's Telegram-only front | - |
| Phone ref table + irreversible-action gate | wangzan101/mika | Apache-2.0 | idea, ported to Python (changed) | RefStabilizer, IrreversibleDetector, RiskJudge reimplemented in solus/phone.py with English tables, a short Chinese subset and a fail-closed approver; changes listed in the module docstring |

## Deliberately not ported
- Streaming reply edits (Hermes, OpenClaw): violates the one-ack rule.
- MCP servers (nanobot, picoclaw, zeroclaw): process overhead doesn't fit 3GB RAM.
- OS-level sandboxes (zeroclaw): Landlock/Bubblewrap unavailable in Termux.
- Crypto tool receipts (zeroclaw): overhead without a threat model that needs it.
- Voice-note replies (kern): no free TTS; ASR inbound only.
- Closed products (ChatGPT/Grok bots etc.): out of scope per owner instruction.