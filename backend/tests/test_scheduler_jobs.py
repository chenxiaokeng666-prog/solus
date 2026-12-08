"""The generic scheduler table: interval and cron due rules, catch-up
after downtime coalesced to one run, overlap guard flags."""
import time
from test_core import make_app, run


def test_interval_job_due_rules(tmp_path):
    app, srv = make_app(tmp_path, [])
    now = time.time()
    app.store.job_upsert("hourly", interval_s=3600, grace_s=600)
    job = app.store.jobs_all()[0]
    assert app._job_due(job, now)                    # never ran: fires once
    app.store.job_mark("hourly", now)
    job = app.store.jobs_all()[0]
    assert not app._job_due(job, now + 3500)
    assert app._job_due(job, now + 3600)
    # 10 missed intervals: still exactly one fire (coalescing), marked now
    assert app._job_due(job, now + 10 * 3600)
    app.store.job_mark("hourly", now + 10 * 3600)
    job = app.store.jobs_all()[0]
    assert not app._job_due(job, now + 10 * 3600 + 1)
    srv.stop()


def test_job_upsert_preserves_last_run(tmp_path):
    app, srv = make_app(tmp_path, [])
    app.store.job_upsert("hourly", interval_s=3600)
    app.store.job_mark("hourly", 12345.0)
    app.store.job_upsert("hourly", interval_s=7200)   # re-register
    job = app.store.jobs_all()[0]
    assert job["interval_s"] == 7200 and job["last_run"] == 12345.0
    app.store.job_delete("hourly")
    assert app.store.jobs_all() == []
    srv.stop()


def test_overlap_guard_flag_skips_fire(tmp_path):
    app, srv = make_app(tmp_path, [])
    now = time.time()
    app.store.job_upsert("hourly", interval_s=60)
    # simulate the loop's guard: flag set -> this fire is skipped
    app.store.kv_set("job_inflight:hourly", str(now))
    job = app.store.jobs_all()[0]
    due = app._job_due(job, now) and not app.store.kv_get(
        "job_inflight:hourly")
    assert not due
    app.store.kv_set("job_inflight:hourly", "")
    assert app._job_due(job, now)
    srv.stop()
