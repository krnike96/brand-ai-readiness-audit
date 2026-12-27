"""Tests for shared/render_capability.py."""

import os
import subprocess
import time
from unittest.mock import MagicMock
import pytest
from shared.render_capability import RenderCapability, probe_render_capability


def test_probe_render_capability_well_formed():
    res = probe_render_capability(force_recheck=True)
    assert isinstance(res, RenderCapability)
    assert isinstance(res.available, bool)
    if not res.available:
        assert isinstance(res.reason, str)
        assert len(res.reason.strip()) > 0
    else:
        assert res.binary_path is not None
        assert res.binary_name is not None


def test_probe_render_capability_caching(monkeypatch):
    # Prime the cache first
    cached_res = probe_render_capability(force_recheck=True)

    # Monkeypatch shutil.which to raise if called
    def mock_which_raise(cmd):
        raise AssertionError("shutil.which should not be called when cached")

    monkeypatch.setattr("shutil.which", mock_which_raise)

    # Secondary call with force_recheck=False should return cached_res
    res = probe_render_capability(force_recheck=False)
    assert res is cached_res


def test_probe_render_capability_force_recheck(monkeypatch):
    # Prime cache
    probe_render_capability(force_recheck=True)

    # Monkeypatch shutil.which to return None
    monkeypatch.setattr("shutil.which", lambda cmd: None)

    # Recheck with force_recheck=True must bypass cache and re-probe
    res = probe_render_capability(force_recheck=True)
    assert res.available is False
    assert res.reason is not None and "No Chromium/Chrome binary found" in res.reason


def test_probe_render_capability_missing_binary(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda cmd: None)
    res = probe_render_capability(force_recheck=True)

    assert isinstance(res, RenderCapability)
    assert res.available is False
    assert res.binary_path is None
    assert res.binary_name is None
    assert res.reason is not None and len(res.reason.strip()) > 0


def test_probe_render_capability_binary_execution_failure(monkeypatch):
    # Case 1: TimeoutExpired
    monkeypatch.setattr("shutil.which", lambda cmd: "/fake/bin/chromium" if cmd == "chromium" else None)

    def mock_run_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=["chromium"], timeout=5)

    monkeypatch.setattr("subprocess.run", mock_run_timeout)

    res = probe_render_capability(force_recheck=True)
    assert isinstance(res, RenderCapability)
    assert res.available is False
    assert res.reason is not None and "timed out" in res.reason

    # Case 2: Non-zero returncode
    def mock_run_nonzero(*args, **kwargs):
        proc = MagicMock()
        proc.returncode = 127
        return proc

    monkeypatch.setattr("subprocess.run", mock_run_nonzero)

    res2 = probe_render_capability(force_recheck=True)
    assert isinstance(res2, RenderCapability)
    assert res2.available is False
    assert res2.reason is not None and "exited with status 127" in res2.reason


def test_probe_render_capability_real_environment():
    res = probe_render_capability(force_recheck=True)
    assert isinstance(res, RenderCapability)
    assert isinstance(res.available, bool)


@pytest.mark.browser
def test_real_binary_success_path_unmocked():
    t0 = time.time()
    res = probe_render_capability(force_recheck=True)
    elapsed = time.time() - t0

    assert res.available is True
    assert res.binary_path is not None
    assert os.path.isfile(res.binary_path)
    assert res.binary_name in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]
    assert res.reason is None
    assert elapsed < 4.0
