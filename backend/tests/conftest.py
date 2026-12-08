import os, sys
sys.path.insert(0, os.path.dirname(__file__))


import pytest as _pytest


@_pytest.fixture(autouse=True)
def _restore_tool_impls():
    """Some tests stub tools._IMPLS entries; never let that leak."""
    from solus import tools as _t
    saved = dict(_t._IMPLS)
    yield
    _t._IMPLS.clear()
    _t._IMPLS.update(saved)


def pytest_sessionstart(session):
    """26 PDF tests used to fail with a bare ModuleNotFoundError on a box
    without the runtime deps. Say what to install instead."""
    missing = []
    for mod, pkg in (("fpdf", "fpdf2"), ("httpx", "httpx"), ("yaml", "PyYAML")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        raise _pytest.UsageError(
            "missing runtime deps for the tests: " + ", ".join(missing)
            + ". Run: pip install -r requirements.txt pytest pytest-xdist")
