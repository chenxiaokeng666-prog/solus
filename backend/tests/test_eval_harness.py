"""The gate regression suite itself: every scenario passes (or is skipped with a
reason), and a failing, crashing or hanging scenario is reported as FAIL."""
import json

from evals import __main__ as ev
from evals.env import Skip
from evals.scenarios import SCENARIOS


def test_all_scenarios_pass_or_skip_with_a_reason():
    res = ev.run_all()
    assert len(res) == len(SCENARIOS) and len(res) >= 19
    bad = [r for r in res if r["status"] == "FAIL"]
    assert not bad, bad
    for r in res:
        if r["status"] == "SKIP":
            assert r["detail"], "a skip must say why"


def test_runner_reports_failure_crash_timeout_and_skip(tmp_path, capsys):
    async def fails(env):
        """bad"""
        assert 1 == 2, "nope"

    async def crashes(env):
        raise KeyError("boom")

    async def hangs(env):
        import asyncio
        await asyncio.sleep(30)

    async def skips(env):
        raise Skip("not here")

    async def passes(env):
        pass
    res = ev.run_all(timeout=0.5, scenarios=[fails, crashes, hangs, skips, passes])
    got = {r["name"]: r["status"] for r in res}
    assert got == {"fails": "FAIL", "crashes": "FAIL", "hangs": "FAIL",
                   "skips": "SKIP", "passes": "PASS"}
    assert "nope" in res[0]["detail"] and "KeyError" in res[1]["detail"]
    assert "timed out" in res[2]["detail"]
    text = ev.report(res)
    assert "2 passed" not in text and "1 passed, 3 failed, 1 skipped" in text


def test_cli_exit_code_and_json(tmp_path):
    out = tmp_path / "r.json"
    code = ev.main(["--only", "chat_roundtrip", "--json", str(out)])
    assert code == 0
    d = json.loads(out.read_text())
    assert d["ok"] and d["results"][0]["name"] == "chat_roundtrip"
    assert ev.main(["--only", "no_such_scenario"]) == 2


def test_xfail_strict_and_skip_count(capsys):
    from evals.scenarios import xfail

    async def broken(env):
        assert False, "still broken"

    async def fixed(env):
        pass

    async def skips(env):
        raise Skip("nope")
    broken.xfail = "K9"
    fixed.xfail = "K8"
    res = ev.run_all(timeout=5, scenarios=[broken, fixed, skips])
    got = {r["name"]: r["status"] for r in res}
    assert got == {"broken": "XFAIL", "fixed": "FAIL", "skips": "SKIP"}
    assert "K9" in res[0]["detail"] and "K8" in res[1]["detail"]
    assert xfail("K1")(skips).xfail == "K1"


def test_strict_makes_skip_fail(monkeypatch, capsys):
    import evals.scenarios as sc

    async def skips(env):
        raise Skip("module missing")
    monkeypatch.setattr(sc, "SCENARIOS", [skips])
    assert ev.main([]) == 0
    assert ev.main(["--strict"]) == 1
    out = capsys.readouterr().out
    assert "1 skipped: skips" in out and "no quality score" in out


def test_scenarios_fail_on_old_behaviour(monkeypatch):
    """Mutation checks: undo each protection and its scenario must FAIL."""
    from solus import phone as phone_mod, skillimport
    by = {f.__name__: f for f in __import__("evals.scenarios",
                                            fromlist=["x"]).SCENARIOS}
    # P1: coordinate tap before any screen was read goes through
    real = phone_mod.PhoneTools._tap

    async def blind(self, a):
        class R:                                   # pretend a snapshot exists
            elements = []
        if self.refs.last is None:
            self.refs.last = R()
        return await real(self, a)
    monkeypatch.setattr(phone_mod.PhoneTools, "_tap", blind)
    r = ev.run_all(scenarios=[by["own_number_text_needs_approval"]], timeout=5)[0]
    assert r["status"] == "FAIL", r
    monkeypatch.undo()
    # redirect hops are not re-resolved
    orig = skillimport.fetch_text

    async def lax(url, resolve=skillimport.resolve_public, send=skillimport._send):
        async def anyip(host):
            return "93.184.216.34"
        return await orig(url, anyip, send)
    monkeypatch.setattr(skillimport, "fetch_text", lax)
    r = ev.run_all(scenarios=[by["skill_import_redirect_hop_rechecked"]], timeout=5)[0]
    assert r["status"] == "FAIL", r
    monkeypatch.undo()
    # the approval gate for risky shell is removed
    from solus import risk
    monkeypatch.setattr(risk, "needs_ask", lambda tier, mode: False)
    r = ev.run_all(scenarios=[by["shell_risk_tiers"]], timeout=15)[0]
    assert r["status"] == "FAIL", r
    monkeypatch.undo()
    # restart notices are dropped
    from solus.agent import Solus
    async def quiet(self):
        return None
    monkeypatch.setattr(Solus, "_boot_recovery", quiet)
    r = ev.run_all(scenarios=[by["restart_marks_running_tasks_and_tells_owner_once"]], timeout=5)[0]
    assert r["status"] == "FAIL", r
