# solus

Solus: a personal agent. Backend, Android app, and docs in one repo.
Runs always-on on a free hosted sandbox; the app is a client. On-device
mode (Termux on a Samsung Galaxy A34) stays supported. Free model
providers only (NVIDIA NIM, OpenRouter free tiers), zero cost, everything
configurable in config.yaml.

## Layout

- backend/   the agent (Python): chat, layered memory, workers, tools,
  the app API, WhatsApp history import. Tests in backend/tests/.
- android/   the app (Kotlin, originally feat/hermes-ui in solus-agent).
- docs/      DESIGN.md (capability/behavior parity, import, deployment,
  execution sandbox), APP_INTERFACE.md (the app contract), DEPLOY-A34.md
  (on-device mode), the owner's directives note, and the rest.

## Where it came from

The backend was built in s0mth1n/solus-agent (branch integration/review)
and imported here on 2026-12-08 as a clean tree; history stays there.
Attribution and license notes: PROVENANCE.md and NOTICE.
