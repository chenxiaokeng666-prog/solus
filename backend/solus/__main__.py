"""Entry point: python -m solus [config path]"""

from __future__ import annotations

import asyncio
import os
import signal
import sys

from . import config as config_mod
from .agent import Solus
from .llm import LLM
from .store import Store
from .pairing import Pairing
from .telegram import Telegram


def acquire_lock(data_dir: str):
    """One process per data dir: a second solus against the same db
    corrupts state and double-answers. Where fcntl is missing the lock is
    skipped (embedded hosts run one agent per app anyway)."""
    os.makedirs(data_dir, exist_ok=True)
    try:
        import fcntl
    except ImportError:
        return None
    fd = os.open(os.path.join(data_dir, "solus.lock"),
                 os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another solus process already holds "
                         f"{data_dir}/solus.lock; refusing to start")
    return fd


async def amain() -> None:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    cfg = config_mod.load(cfg_path)

    if cfg.telegram_on and not cfg.telegram_token:
        raise SystemExit(f"missing env {cfg.telegram_token_env} (Telegram bot token)")
    if not cfg.telegram_on and (cfg.allowed_users or cfg.telegram_token):
        print("[telegram] a token or allowed_users is set but telegram.enabled "
              "is not true, so Telegram stays OFF. Set telegram.enabled: true "
              "or SOLUS_TG_ENABLED=1 to use it.", flush=True)
    missing = cfg.unkeyed()
    if missing:
        print("=" * 60, flush=True)
        print("WARNING: providers SKIPPED, no API key in the environment:", flush=True)
        for p in missing:
            print(f"  - {p.name} ({p.model}): set {p.api_key_env}", flush=True)
        print("  These providers will be skipped on every call until the "
              "key exists.", flush=True)
        print("=" * 60, flush=True)
    if not cfg.any_usable():
        raise SystemExit("no provider is usable: every provider needs a key "
                         "that is missing from the environment")

    # one process per data dir: a second solus against the same db corrupts
    # state and double-answers messages (seen during a deploy restart)
    lock_fd = acquire_lock(cfg.data_dir)  # noqa: F841 (held for life)

    store = Store(cfg.data_dir)
    llm = LLM(cfg)
    if cfg.telegram_enabled:
        tg = Telegram(cfg.telegram_token, cfg.allowed_users, store,
                      pairing=Pairing(os.path.join(cfg.data_dir, "telegram_pairing.json")))
    else:
        from .telegram import NullTG
        tg = NullTG()
    app = Solus(cfg, store, llm, tg)
    await tg.setup()
    print("solus up", flush=True)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    runner = asyncio.create_task(app.run_forever())
    waiter = asyncio.create_task(stop.wait())
    try:
        await asyncio.wait({runner, waiter},
                           return_when=asyncio.FIRST_COMPLETED)
        if not runner.done():
            print("shutting down: parking tasks", flush=True)
            await app.shutdown()
            await tg.close()          # aborts the long poll
            await asyncio.wait({runner}, timeout=5)
        if not runner.done():
            runner.cancel()
            await asyncio.wait({runner}, timeout=2)
        elif not runner.cancelled() and runner.exception():
            raise runner.exception()  # surface a crashed loop
    finally:
        waiter.cancel()
        await llm.close()
        await tg.close()
        store.close()


if __name__ == "__main__":
    asyncio.run(amain())
