"""标准文件动作的 10002 信号与平台失败透传回归测试（离线桩）。"""

import asyncio
from types import SimpleNamespace

import pytest

from MatrixAdapter import Core as matrix_core
from MatrixAdapter.Core import MatrixAdapter


class _StubResponse:
    def __init__(self, status, payload):
        self.status = status
        self._payload = payload

    async def json(self):
        return self._payload


def _make_adapter():
    a = MatrixAdapter.__new__(MatrixAdapter)
    a._platform = None
    a._accounts_data = {
        "main": SimpleNamespace(
            enabled=True, homeserver="https://matrix.example.invalid", access_token="t"
        )
    }
    a.logger = SimpleNamespace(
        debug=lambda *args, **kwargs: None,
        info=lambda *args, **kwargs: None,
        warning=lambda *args, **kwargs: None,
        error=lambda *args, **kwargs: None,
    )
    a._get_runtime = lambda name: {}
    return a


@pytest.mark.parametrize(
    "endpoint, params",
    [
        ("upload_file", {"type": "data", "name": "a.png", "data": b"x"}),
        ("get_file", {"file_id": "f1"}),
        ("upload_file_fragmented", {"stage": "prepare", "name": "a.bin", "total_size": 1}),
        ("upload_file_fragmented_prepare", {"name": "a.bin", "total_size": 1}),
        ("upload_file_fragmented_transfer", {"file_id": "f1", "offset": 0, "data": b"x"}),
        ("upload_file_fragmented_finish", {"file_id": "f1", "sha256": "0"}),
        ("get_file_fragmented", {"stage": "prepare", "file_id": "f1"}),
        ("get_file_fragmented_prepare", {"file_id": "f1"}),
        ("get_file_fragmented_transfer", {"file_id": "f1", "offset": 0, "size": 1}),
    ],
)
def test_unsupported_file_actions_return_10002(monkeypatch, endpoint, params):
    a = _make_adapter()

    def forbidden_network(*args, **kwargs):
        raise AssertionError("不支持的标准动作不得发起平台请求")

    monkeypatch.setattr(matrix_core.client, "get", forbidden_network)
    monkeypatch.setattr(matrix_core.client, "post", forbidden_network)
    monkeypatch.setattr(matrix_core.client, "put", forbidden_network)

    resp = asyncio.run(a.call_api(endpoint, **params))

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10002


def test_platform_failure_passthrough(monkeypatch):
    a = _make_adapter()

    async def fake_post(url, **kwargs):
        return _StubResponse(403, {"errcode": "M_FORBIDDEN", "error": "forbidden"})

    monkeypatch.setattr(matrix_core.client, "post", fake_post)

    resp = asyncio.run(a.call_api("/_matrix/client/v3/createRoom", name="x"))

    assert resp["status"] == "failed"
    assert resp["retcode"] == 34100
    assert resp["matrix_raw"]["errcode"] == "M_FORBIDDEN"
