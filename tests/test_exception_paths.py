"""异常路径契约：断线清理失败留痕、API 超时失败响应、坏 whoami/非 JSON 响应软降级、geo 坐标坏值留痕。"""

import asyncio
import logging
import types

import pytest

import MatrixAdapter.Core as core
from MatrixAdapter.Core import MatrixAdapter
from MatrixAdapter.Converter import MatrixConverter
from MatrixAdapter.NioSession import NioSession


def make_adapter():
    adapter = MatrixAdapter.__new__(MatrixAdapter)
    adapter.logger = logging.getLogger("matrix-exc-test")
    adapter._platform = "matrix"
    adapter._running = True
    adapter._account_runtime = {}
    adapter._heartbeat_meta_tasks = {}
    adapter._nio_sessions = {}
    adapter._converters = {}
    return adapter


@pytest.mark.asyncio
async def test_sync_exit_disconnect_emit_failure_logged(caplog):
    """断线：同步退出清理时 disconnect 元事件失败 → debug 留痕，心跳任务仍被取消。"""
    adapter = make_adapter()
    adapter._account_runtime["acc"] = {"bot_id": "@bot:stub"}

    async def bad_emit(*args, **kwargs):
        raise RuntimeError("stub emit fail")

    adapter.emit_meta = bad_emit

    async def idle():
        await asyncio.sleep(3600)

    task = asyncio.create_task(idle())
    adapter._heartbeat_meta_tasks["acc"] = task

    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(adapter._on_sync_loop_exit("acc"), timeout=5)
    await asyncio.gather(task, return_exceptions=True)

    assert task.cancelled()
    assert any(
        r.levelno == logging.DEBUG and "disconnect 元事件失败" in r.message and "acc" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_nio_close_failure_logged_and_client_cleared(caplog):
    """断线：nio 客户端 close 失败 → debug 留痕，_client 仍置空。"""
    session = NioSession.__new__(NioSession)
    session._account_name = "acc"
    session._logger = logging.getLogger("matrix-nio-exc-test")

    class BadClient:
        async def close(self):
            raise OSError("stub close fail")

    session._client = BadClient()

    with caplog.at_level(logging.DEBUG):
        await session.close()

    assert session._client is None
    assert any(r.levelno == logging.DEBUG and "关闭 nio 客户端失败" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_call_api_timeout_returns_error_response(monkeypatch, caplog):
    """超时：HTTP 请求超时 → error 留痕（含账户/端点），返回 33001 失败响应不抛出。"""
    adapter = make_adapter()
    adapter._resolve_account = lambda aid: (
        "acc", types.SimpleNamespace(homeserver="https://stub", access_token="t")
    )

    async def timeout_get(url, **kwargs):
        raise asyncio.TimeoutError()

    monkeypatch.setattr(core, "client", types.SimpleNamespace(get=timeout_get))

    with caplog.at_level(logging.DEBUG):
        resp = await asyncio.wait_for(
            adapter.call_api("/_matrix/client/v3/sync", method="GET", _account_id="acc"),
            timeout=5,
        )

    assert resp["status"] == "failed"
    assert resp["retcode"] == 33001
    assert any(r.levelno == logging.ERROR and "请求超时" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_bad_whoami_warns_and_falls_through(caplog):
    """坏响应：access_token 校验返回非 ok → warning 留痕，不崩溃、不误报认证成功。"""
    adapter = make_adapter()

    async def bad_whoami(endpoint, method="POST", _account_id=None, **params):
        return {"status": "failed", "retcode": 34100, "message": "M_UNKNOWN_TOKEN"}

    adapter.call_api = bad_whoami
    account = types.SimpleNamespace(access_token="stub-token", user_id="", password="")

    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(adapter._login_if_needed("acc", account), timeout=5)

    assert adapter._get_runtime("acc")["bot_id"] == ""
    assert any(
        r.levelno == logging.WARNING and "access_token 校验未通过" in r.message and "acc" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_non_json_response_soft_degrades(monkeypatch, caplog):
    """坏响应：HTTP 200 但响应体非 JSON → debug 留痕，按空体返回 ok 不崩溃。"""
    adapter = make_adapter()
    adapter._resolve_account = lambda aid: (
        "acc", types.SimpleNamespace(homeserver="https://stub", access_token="t")
    )

    class BadJSONResp:
        status = 200

        async def json(self):
            raise ValueError("stub not json")

    async def fake_get(url, **kwargs):
        return BadJSONResp()

    monkeypatch.setattr(core, "client", types.SimpleNamespace(get=fake_get))

    with caplog.at_level(logging.DEBUG):
        resp = await asyncio.wait_for(
            adapter.call_api("/_matrix/client/v3/sync", method="GET", _account_id="acc"),
            timeout=5,
        )

    assert resp["status"] == "ok"
    assert any(r.levelno == logging.DEBUG and "响应非 JSON" in r.message for r in caplog.records)


def test_converter_bad_geo_coordinates_fallback_with_debug(caplog):
    """坏响应：geo URI 坐标非数值 → debug 留痕，坐标软降级 0.0 且保留原始 URI。"""
    converter = MatrixConverter()
    converter.logger = logging.getLogger("matrix-converter-exc-test")
    content = {"msgtype": "m.location", "geo_uri": "geo:bad,coords", "body": "loc"}

    with caplog.at_level(logging.DEBUG):
        segments = converter._parse_message_content(content, {})

    loc = next(s for s in segments if s["type"] == "location")
    assert loc["data"]["latitude"] == 0.0
    assert loc["data"]["longitude"] == 0.0
    assert loc["data"]["matrix_geo_uri"] == "geo:bad,coords"
    assert any(r.levelno == logging.DEBUG and "geo URI 坐标解析失败" in r.message for r in caplog.records)