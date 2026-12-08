# Done list (integration/review)

Newest first. Each line is one pushed commit, with the suite green at that head.

- f879c84 phone_launch: a guessed package falls back to the installed app by label; no skill draft when a key action failed.
- eb35234 Trailing "(empty)" stripped from replies; second front turn skipped after a said ack; shell hidden from workers when off; boot trace reports prev_exit and down_s.
- 90e06b5 tool_call traces carry ms; scripts/latency.py summarises a log per turn.
- 596d124 phone_launch by app name or package with a common-app table and the "apps" call; phone_awake sends "enabled"; prompt rule on keys.
- 46daa2c Stop with a lead-in ("Actually stop") stops the running reply.
- c153bc4 Approval survives an app switch: the target app is reopened and the same button re-found.
- b3469a2 Messaging config API (6 platforms, write-only secrets) and provider-env API with exact-value redaction.
- dcbd948, de20704 Stop race: the outer handle waits for the partial to be saved.
- 5292b7b Correct token is never locked out; quiet-hours test pins the zone.
- 4fcddcd History delete by day works without tzdata.
- a7f986b Telegram onboarding API (live gateway restart not wired).
- 5aadc2e Approval API accepts once/session/always/deny.
- fd143f7 phone_tree accepts the Kotlin shape.
- 0efe678, 7b84701 Enter gate: stale page rows.

Known open: live Telegram restart on onboarding apply; a new message cancelling the previous turn (deliberately not done); history turn undo with token; latency cuts waiting on a device log from the new build.
Gap doc note: docs/HERMES_GAPS.md predates cron pause/resume (schedule_set_active) and toolsets, which now exist.
- Rolling chat summary: one chat forever (summary in every prompt, re-summarised every 30 messages, 365-day retention, history_search over summaries).
- Side chats: /v1/side threads with own messages and summary, isolated from the main chat.
- Model settings API: /v1/model-config, /v1/fallbacks, /v1/settings/subagents, provider models, context override. Fixed side chats and model-config wiring in production.
- API-keys providers (key-* entries), GET /v1/provider/models.
- Event ts, side-chat titles (derived, llm, user).
- reasoning_ms on replies; side-title greeting retry.
- Side chats at scale: paging, search, bulk delete, cleanup, cap 500.
- Subagent provider + model_id.
- Fallback items with model_id.
- Auxiliary models per task; linear context trim and giant-result cut.
- /v1/device battery push for device_status.
