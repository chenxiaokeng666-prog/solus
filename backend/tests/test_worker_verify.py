"""A worker's final report requires the verify step: run the check or
re-open the artifact, only then report done."""
from test_core import make_app, run


def _drive(app, tid, title="build the script", brief="make it and check it"):
    async def go():
        await app._worker_run(tid, title, brief)
        return await app.results.get()
    return run(go())


def test_done_after_mutation_without_verify_is_nudged(tmp_path):
    script = {"worker": [
        {"tool_calls": [("write_file", {"path": "out/x.py",
                                        "content": "print(1)"})]},
        {"content": "done, wrote the script"},      # no verify: bounced
        {"tool_calls": [("shell", {"command": "python3 -m pytest -q"})]},
        {"content": "tests pass, the script works"}]}
    app, srv = make_app(tmp_path, script)
    tid = app.store.task_create("build the script", "make it and check it")
    res = _drive(app, tid)
    assert res["ok"]
    # the nudge went to the worker before its report was accepted
    last = srv.requests[-1].get("messages", [])
    nudges = [m for m in last if m.get("role") == "user"
              and "Verify it first" in (m.get("content") or "")]
    assert len(nudges) == 1
    srv.stop()


def test_done_with_verify_after_mutation_passes_clean(tmp_path):
    script = {"worker": [
        {"tool_calls": [("write_file", {"path": "out/x.py",
                                        "content": "print(1)"})]},
        {"tool_calls": [("shell", {"command": "python3 -m pytest -q"})]},
        {"content": "tests pass, the script works"}]}
    app, srv = make_app(tmp_path, script)
    tid = app.store.task_create("build the script", "make it and check it")
    res = _drive(app, tid)
    assert res["ok"]
    last = srv.requests[-1].get("messages", [])
    nudges = [m for m in last if m.get("role") == "user"
              and "Verify it first" in (m.get("content") or "")]
    assert not nudges
    srv.stop()


def test_readonly_task_needs_no_verify(tmp_path):
    script = {"worker": [
        {"tool_calls": [("shell", {"command": "cat notes.txt"})]},
        {"content": "the file says hello"}]}
    app, srv = make_app(tmp_path, script)
    tid = app.store.task_create("read notes", "what does notes.txt say")
    res = _drive(app, tid)
    assert res["ok"]
    last = srv.requests[-1].get("messages", [])
    nudges = [m for m in last if m.get("role") == "user"
              and "Verify it first" in (m.get("content") or "")]
    # cat is not a check command, but nothing was mutated: no nudge
    assert not nudges
    srv.stop()


def test_verify_nudge_fires_only_once(tmp_path):
    script = {"worker": [
        {"tool_calls": [("write_file", {"path": "out/x.py",
                                        "content": "print(1)"})]},
        {"content": "done"},
        {"content": "still done, trust me"},   # second bare done: accepted
        ]}
    app, srv = make_app(tmp_path, script)
    tid = app.store.task_create("build the script", "make it and check it")
    res = _drive(app, tid)
    assert res["ok"]
    last = srv.requests[-1].get("messages", [])
    nudges = [m for m in last if m.get("role") == "user"
              and "Verify it first" in (m.get("content") or "")]
    assert len(nudges) == 1
    srv.stop()
