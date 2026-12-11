"""标准文件动作的真实能力与失败透传回归测试（离线桩）。"""

import asyncio
from types import SimpleNamespace

import pytest

from MatrixAdapter import Core as matrix_core
from MatrixAdapter.Core import MatrixAdapter


class _StubResponse:
    def __init__(self, status, payload=None, body=None, headers=None):
        self.status = status
        self._payload = payload
        self._body = body
        self.headers = headers or {}

    async def json(self):
        return self._payload

    async def read(self):
        return self._body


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
        ("upload_file_fragmented", {"stage": "prepare", "name": "a.bin", "total_size": 1}),
        ("upload_file_fragmented_prepare", {"name": "a.bin", "total_size": 1}),
        ("upload_file_fragmented_transfer", {"file_id": "f1", "offset": 0, "data": b"x"}),
        ("upload_file_fragmented_finish", {"file_id": "f1", "sha256": "0"}),
        ("get_file_fragmented", {"stage": "prepare", "file_id": "f1"}),
        ("get_file_fragmented_prepare", {"file_id": "f1"}),
        ("get_file_fragmented_transfer", {"file_id": "f1", "offset": 0, "size": 1}),
    ],
)
def test_unsupported_fragmented_actions_return_10002(monkeypatch, endpoint, params):
    a = _make_adapter()

    def forbidden_network(*args, **kwargs):
        raise AssertionError("不支持的标准动作不得发起平台请求")

    monkeypatch.setattr(matrix_core.client, "get", forbidden_network)
    monkeypatch.setattr(matrix_core.client, "post", forbidden_network)
    monkeypatch.setattr(matrix_core.client, "put", forbidden_network)

    resp = asyncio.run(a.call_api(endpoint, **params))

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10002


def test_upload_file_returns_mxc_file_id(monkeypatch):
    a = _make_adapter()
    seen = {}

    async def fake_post(url, **kwargs):
        seen["url"] = url
        seen["ct"] = kwargs.get("headers", {}).get("Content-Type")
        return _StubResponse(200, {"content_uri": "mxc://matrix.example/abc"})

    monkeypatch.setattr(matrix_core.client, "post", fake_post)

    resp = asyncio.run(
        a.call_api("upload_file", type="data", name="photo.png", data=b"\x89PNG")
    )

    assert resp["status"] == "ok"
    assert resp["data"]["file_id"] == "mxc://matrix.example/abc"
    assert resp["data"]["type"] == "image"
    assert seen["url"].endswith("/_matrix/media/v3/upload")
    assert seen["ct"] == "image/png"


def test_upload_file_generic_file(monkeypatch):
    a = _make_adapter()

    async def fake_post(url, **kwargs):
        return _StubResponse(200, {"content_uri": "mxc://matrix.example/doc"})

    monkeypatch.setattr(matrix_core.client, "post", fake_post)

    resp = asyncio.run(
        a.call_api("upload_file", type="data", name="doc.pdf", data=b"%PDF")
    )

    assert resp["status"] == "ok"
    assert resp["data"]["file_id"] == "mxc://matrix.example/doc"
    assert resp["data"]["type"] == "file"


def test_upload_file_platform_error_passthrough(monkeypatch):
    a = _make_adapter()

    async def fake_post(url, **kwargs):
        return _StubResponse(403, {"errcode": "M_FORBIDDEN", "error": "forbidden"})

    monkeypatch.setattr(matrix_core.client, "post", fake_post)

    resp = asyncio.run(
        a.call_api("upload_file", type="data", name="a.png", data=b"x")
    )

    assert resp["status"] == "failed"
    assert resp["retcode"] == 34100
    assert resp["matrix_raw"]["errcode"] == "M_FORBIDDEN"
    assert resp["message"] == "forbidden"


def test_upload_file_url_source_downloads_then_uploads(monkeypatch):
    a = _make_adapter()
    calls = []

    async def fake_get(url, **kwargs):
        calls.append(url)
        return _StubResponse(200, body=b"IMG", headers={"Content-Type": "image/jpeg"})

    async def fake_post(url, **kwargs):
        assert kwargs.get("data") == b"IMG"
        return _StubResponse(200, {"content_uri": "mxc://matrix.example/img"})

    monkeypatch.setattr(matrix_core.client, "get", fake_get)
    monkeypatch.setattr(matrix_core.client, "post", fake_post)

    resp = asyncio.run(
        a.call_api("upload_file", type="url", name="a.jpg", url="https://r.example/a.jpg")
    )

    assert resp["status"] == "ok"
    assert resp["data"]["file_id"] == "mxc://matrix.example/img"
    assert calls == ["https://r.example/a.jpg"]


def test_get_file_mxc_data_returns_bytes(monkeypatch):
    a = _make_adapter()
    seen = {}

    async def fake_get(url, **kwargs):
        seen["url"] = url
        return _StubResponse(
            200, body=b"FILE", headers={"Content-Type": "application/octet-stream"}
        )

    monkeypatch.setattr(matrix_core.client, "get", fake_get)

    resp = asyncio.run(
        a.call_api("get_file", file_id="mxc://matrix.example/abc", type="data")
    )

    assert resp["status"] == "ok"
    assert resp["data"]["data"] == b"FILE"
    assert "/_matrix/media/v3/download/matrix.example/abc" in seen["url"]


def test_get_file_mxc_url_form_returns_10004(monkeypatch):
    a = _make_adapter()

    async def forbidden_get(*args, **kwargs):
        raise AssertionError("type=url 不应发起下载")

    monkeypatch.setattr(matrix_core.client, "get", forbidden_get)

    resp = asyncio.run(
        a.call_api("get_file", file_id="mxc://matrix.example/abc", type="url")
    )

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10004


def test_get_file_non_mxc_returns_10002(monkeypatch):
    a = _make_adapter()

    async def forbidden_get(*args, **kwargs):
        raise AssertionError("非 mxc 资源不应发起下载")

    monkeypatch.setattr(matrix_core.client, "get", forbidden_get)

    resp = asyncio.run(a.call_api("get_file", file_id="plain-id", type="data"))

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10002


def test_get_file_platform_error_passthrough(monkeypatch):
    a = _make_adapter()

    async def fake_get(url, **kwargs):
        return _StubResponse(404, {"errcode": "M_NOT_FOUND", "error": "not found"})

    monkeypatch.setattr(matrix_core.client, "get", fake_get)

    resp = asyncio.run(
        a.call_api("get_file", file_id="mxc://matrix.example/missing", type="data")
    )

    assert resp["status"] == "failed"
    assert resp["retcode"] == 34100
    assert resp["matrix_raw"]["errcode"] == "M_NOT_FOUND"
