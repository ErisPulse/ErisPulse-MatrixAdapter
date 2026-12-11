"""Matrix 同步循环重连契约：指数退避+抖动+上限、上限后冷却再试探（不永久停）、成功后重置、初始同步失败重试。"""

import asyncio
import logging
import types

import pytest

import MatrixAdapter.Core as core
from MatrixAdapter.Core import MatrixAdapter


def make_adapter(monkeypatch):
    adapter = MatrixAdapter.__new__(MatrixAdapter)
    adapter.logger = logging.getLogger("matrix-reconnect-test")
    adapter._running = True
    adapter._accounts_data = {"acc": types.SimpleNamespace()}
    monkeypatch.setattr(MatrixAdapter, "accounts", property(lambda self: self._accounts_data))
    adapter._get_runtime = lambda name: {}

    async def noop(*args, **kwargs):
        return None

    adapter._discover_dm_rooms = noop
    adapter._process_sync_response = noop
    adapter._on_sync_loop_exit = noop
    return adapter


def patch_sleep(monkeypatch, adapter, delays, stop_after):
    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) >= stop_after:
            adapter._running = False

    monkeypatch.setattr(core.asyncio, "sleep", fake_sleep)


def test_sync_retry_delay_backoff_capped_and_jittered():
    adapter = MatrixAdapter.__new__(MatrixAdapter)
    base = adapter.SYNC_BASE_DELAY
    cap = adapter.SYNC_MAX_DELAY
    jitter = adapter.SYNC_JITTER
    for n in range(1, adapter.SYNC_MAX_FAILURES):
        expected = min(base * (2 ** (n - 1)), cap)
        for _ in range(20):
            delay = adapter._sync_retry_delay(n)
            assert expected * (1 - jitter) <= delay <= expected * (1 + jitter)


def test_sync_retry_delay_cooldown_at_and_beyond_max():
    adapter = MatrixAdapter.__new__(MatrixAdapter)
    assert adapter._sync_retry_delay(adapter.SYNC_MAX_FAILURES) == adapter.SYNC_COOLDOWN
    assert adapter._sync_retry_delay(adapter.SYNC_MAX_FAILURES + 5) == adapter.SYNC_COOLDOWN


@pytest.mark.asyncio
async def test_sync_loop_cooldown_then_probes_again(monkeypatch):
    adapter = make_adapter(monkeypatch)
    calls = []

    async def initial_sync(name):
        return True

    async def sync_request(name, timeout_ms=30000):
        calls.append(name)
        return {"status": "failed", "message": "stub 500", "http_status": 500}

    async def relogin(name, account):
        return False

    adapter._initial_sync = initial_sync
    adapter._do_sync_request = sync_request
    adapter._try_relogin = relogin
    delays = []
    stop_after = adapter.SYNC_MAX_FAILURES + 2
    patch_sleep(monkeypatch, adapter, delays, stop_after=stop_after)

    await asyncio.wait_for(adapter._sync_loop("acc"), timeout=5)

    assert len(calls) == stop_after
    assert delays[0] < delays[1] < delays[2]
    assert delays[-1] == adapter.SYNC_COOLDOWN
    assert delays[-2] == adapter.SYNC_COOLDOWN


@pytest.mark.asyncio
async def test_sync_loop_resets_backoff_after_success(monkeypatch):
    adapter = make_adapter(monkeypatch)
    results = [{"status": "failed", "message": "stub", "http_status": 500}] * adapter.SYNC_MAX_FAILURES
    results.append({"status": "ok", "data": {"next_batch": "b1"}})
    results.append({"status": "failed", "message": "stub", "http_status": 500})
    processed = []

    async def initial_sync(name):
        return True

    async def sync_request(name, timeout_ms=30000):
        return results.pop(0)

    async def relogin(name, account):
        return False

    async def process(name, data):
        processed.append(data)

    adapter._initial_sync = initial_sync
    adapter._do_sync_request = sync_request
    adapter._try_relogin = relogin
    adapter._process_sync_response = process
    delays = []
    patch_sleep(monkeypatch, adapter, delays, stop_after=adapter.SYNC_MAX_FAILURES + 1)

    await asyncio.wait_for(adapter._sync_loop("acc"), timeout=5)

    assert processed == [{"next_batch": "b1"}]
    base = adapter.SYNC_BASE_DELAY
    assert delays[-1] <= base * (1 + adapter.SYNC_JITTER)


@pytest.mark.asyncio
async def test_initial_sync_failure_retries_with_backoff(monkeypatch):
    adapter = make_adapter(monkeypatch)
    attempts = []

    async def initial_sync(name):
        attempts.append(name)
        return False

    async def relogin(name, account):
        return False

    adapter._initial_sync = initial_sync
    adapter._try_relogin = relogin
    delays = []
    patch_sleep(monkeypatch, adapter, delays, stop_after=3)

    await asyncio.wait_for(adapter._sync_loop("acc"), timeout=5)

    assert len(attempts) == 3
    assert len(delays) == 3
    assert delays[0] < delays[1] < delays[2]


@pytest.mark.asyncio
async def test_sync_loop_exception_path_cooldown_then_probes(monkeypatch):
    adapter = make_adapter(monkeypatch)
    calls = []

    async def initial_sync(name):
        return True

    async def sync_request(name, timeout_ms=30000):
        calls.append(name)
        raise RuntimeError("stub boom")

    adapter._initial_sync = initial_sync
    adapter._do_sync_request = sync_request
    delays = []
    stop_after = adapter.SYNC_MAX_FAILURES + 1
    patch_sleep(monkeypatch, adapter, delays, stop_after=stop_after)

    await asyncio.wait_for(adapter._sync_loop("acc"), timeout=5)

    assert len(calls) == stop_after
    assert delays[-1] == adapter.SYNC_COOLDOWN