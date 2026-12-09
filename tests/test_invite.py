"""邀请自动接受与 nio 邀请事件转换测试（无网络依赖）

运行：pytest tests/test_invite.py（需 ErisPulse 与 pytest）。
"""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ErisPulse.Core.i18n import i18n


class RecordingLogger:
    LEVELS = ("debug", "info", "warning", "error")

    def __init__(self):
        self.records = []

    def _log(self, level, message):
        self.records.append((level, str(message)))

    def debug(self, m):
        self._log("debug", m)

    def info(self, m):
        self._log("info", m)

    def warning(self, m):
        self._log("warning", m)

    def error(self, m):
        self._log("error", m)

    def messages(self, level=None):
        return [m for lvl, m in self.records if level is None or lvl == level]


def invite_event(state_key="@bot:example.org", sender="@peer:example.org", **content):
    data = {"membership": "invite"}
    data.update(content)
    return {
        "type": "m.room.member",
        "sender": sender,
        "state_key": state_key,
        "content": data,
    }


def room_data(*events):
    return {"invite_state": {"events": list(events)}}


def make_adapter(monkeypatch, auto_accept=True, bot_id="@bot:example.org"):
    from MatrixAdapter.Core import MatrixAdapter

    adapter = MatrixAdapter.__new__(MatrixAdapter)
    adapter.logger = RecordingLogger()
    adapter._invite_accepting = set()
    adapter._converters = {}
    adapter._account_runtime = {"default": {"bot_id": bot_id, "_dm_rooms": {}}}
    calls = []

    async def fake_call_api(endpoint=None, method="POST", _account_id=None, **params):
        calls.append({"endpoint": endpoint, "method": method, "params": params})
        if "m.direct" in endpoint and method == "GET":
            return {"status": "ok", "data": {"@peer:example.org": ["!old:example.org"]}}
        return {"status": "ok", "data": {}}

    adapter.call_api = fake_call_api
    monkeypatch.setattr(
        MatrixAdapter,
        "accounts",
        {"default": SimpleNamespace(auto_accept_invites=auto_accept)},
    )
    return adapter, calls


@pytest.fixture
def matrix_cls():
    from MatrixAdapter.Core import MatrixAdapter

    return MatrixAdapter


# ==================== 邀请处理 ====================


def test_invite_auto_accepted(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)
    asyncio.run(
        adapter._handle_room_invite(
            "default", "@bot:example.org", "!room:example.org",
            room_data(invite_event()),
        )
    )
    joins = [c for c in calls if "/join/" in c["endpoint"]]
    assert len(joins) == 1
    assert joins[0]["endpoint"] == "/_matrix/client/v3/join/!room:example.org"
    assert any(
        i18n.t("matrix.room_joined", name="default", room="!room:example.org", default="账户 {name} 已自动加入房间: {room}") in m
        for m in adapter.logger.messages("info")
    )


def test_invite_without_bot_id_still_matched(matrix_cls, monkeypatch):
    # bot_id 未知时不做 state_key 过滤
    adapter, calls = make_adapter(monkeypatch, bot_id="")
    asyncio.run(
        adapter._handle_room_invite(
            "default", "", "!room:example.org", room_data(invite_event())
        )
    )
    assert any("/join/" in c["endpoint"] for c in calls)


def test_invite_skipped_for_other_state_key(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)
    asyncio.run(
        adapter._handle_room_invite(
            "default", "@bot:example.org", "!room:example.org",
            room_data(invite_event(state_key="@someone:example.org")),
        )
    )
    assert not any("/join/" in c["endpoint"] for c in calls)


def test_invite_skipped_when_auto_accept_disabled(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch, auto_accept=False)
    asyncio.run(
        adapter._handle_room_invite(
            "default",
            "@bot:example.org",
            "!room:example.org",
            room_data(invite_event()),
        )
    )
    assert not any("/join/" in c["endpoint"] for c in calls)
    assert any(
        i18n.t("matrix.room_invite", name="default", room="!room:example.org", default="账户 {name} 收到房间邀请: {room}") in m
        for m in adapter.logger.messages("info")
    )


def test_unmatched_room_is_silent(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)
    asyncio.run(
        adapter._handle_room_invite(
            "default", "@bot:example.org", "!room:example.org",
            room_data({"type": "m.room.name", "content": {"name": "x"}}),
        )
    )
    assert calls == []
    assert adapter.logger.messages("info") == []


def test_join_failure_allows_retry(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)

    async def failing_call_api(endpoint=None, method="POST", **params):
        calls.append({"endpoint": endpoint})
        if "/join/" in endpoint:
            raise RuntimeError("homeserver down")
        return {"status": "ok", "data": {}}

    adapter.call_api = failing_call_api
    asyncio.run(
        adapter._handle_room_invite(
            "default",
            "@bot:example.org",
            "!room:example.org",
            room_data(invite_event()),
        )
    )
    assert adapter._invite_accepting == set()
    assert any(
        i18n.t("matrix.join_room_failed", error=RuntimeError("homeserver down"), default="加入房间失败: {error}") in m
        for m in adapter.logger.messages("error")
    )


# ==================== Element 私聊邀请 ====================


def test_direct_invite_registers_dm_and_m_direct(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)
    asyncio.run(
        adapter._handle_room_invite(
            "default", "@bot:example.org", "!dm:example.org",
            room_data(invite_event(is_direct=True)),
        )
    )
    runtime = adapter._account_runtime["default"]
    assert runtime["_dm_rooms"] == {"!dm:example.org": "@peer:example.org"}
    puts = [c for c in calls if "m.direct" in c["endpoint"] and c["method"] == "PUT"]
    assert len(puts) == 1
    # 合并既有 m.direct 条目后整体写入
    assert puts[0]["params"] == {
        "@peer:example.org": ["!old:example.org", "!dm:example.org"]
    }


def test_direct_invite_without_bot_id_skips_m_direct_write(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch, bot_id="")
    asyncio.run(
        adapter._handle_room_invite(
            "default", "", "!dm:example.org", room_data(invite_event(is_direct=True))
        )
    )
    runtime = adapter._account_runtime["default"]
    assert runtime["_dm_rooms"]["!dm:example.org"] == "@peer:example.org"
    assert not any("m.direct" in c["endpoint"] for c in calls)


def test_dm_registration_feeds_converter(matrix_cls, monkeypatch):
    adapter, _ = make_adapter(monkeypatch)
    seen = {}

    class FakeConverter:
        def set_dm_rooms(self, dm_rooms):
            seen.update(dm_rooms)

    adapter._converters["default"] = FakeConverter()
    asyncio.run(
        adapter._handle_room_invite(
            "default", "@bot:example.org", "!dm:example.org",
            room_data(invite_event(is_direct=True)),
        )
    )
    assert seen == {"!dm:example.org": "@peer:example.org"}


def test_group_invite_does_not_touch_dm_tables(matrix_cls, monkeypatch):
    adapter, calls = make_adapter(monkeypatch)
    asyncio.run(
        adapter._handle_room_invite(
            "default",
            "@bot:example.org",
            "!room:example.org",
            room_data(invite_event()),
        )
    )
    assert adapter._account_runtime["default"]["_dm_rooms"] == {}
    assert not any("m.direct" in c["endpoint"] for c in calls)


# ==================== nio 邀请事件转换 ====================


def make_nio_session():
    from MatrixAdapter.NioSession import NioSession

    # 绕过 __init__（不依赖 matrix-nio 安装）；转换仅用 _client/_account_name
    session = NioSession.__new__(NioSession)
    session._client = None
    session._account_name = "default"
    return session


def nio_sync_response(invite_events):
    room = SimpleNamespace(invite_state=invite_events)
    return SimpleNamespace(
        next_batch="s1",
        rooms=SimpleNamespace(join={}, invite={"!room:example.org": room}),
    )


def test_nio_invite_member_content_backfilled():
    session = make_nio_session()
    # nio 的 InviteMemberEvent：content 被 from_dict pop 出 source，仅存于属性
    event = SimpleNamespace(
        source={
            "type": "m.room.member",
            "sender": "@peer:example.org",
            "state_key": "@bot:example.org",
        },
        content={"membership": "invite", "is_direct": True},
    )
    converted = session._convert_sync_response(nio_sync_response([event]))
    events = converted["rooms"]["invite"]["!room:example.org"]["invite_state"]["events"]
    assert events[0]["content"] == {"membership": "invite", "is_direct": True}
    assert events[0]["room_id"] == "!room:example.org"
    assert events[0]["state_key"] == "@bot:example.org"


def test_nio_invite_event_without_content_attr():
    session = make_nio_session()
    event = SimpleNamespace(source={"type": "m.room.name"}, content=None)
    converted = session._convert_sync_response(nio_sync_response([event]))
    events = converted["rooms"]["invite"]["!room:example.org"]["invite_state"]["events"]
    assert "content" not in events[0]
    assert events[0]["type"] == "m.room.name"


def test_nio_converted_invite_matches_invite_handler(matrix_cls, monkeypatch):
    """nio 转换产物（content 回填后）必须能命中邀请处理"""
    session = make_nio_session()
    event = SimpleNamespace(
        source={
            "type": "m.room.member",
            "sender": "@peer:example.org",
            "state_key": "@bot:example.org",
        },
        content={"membership": "invite", "is_direct": True},
    )
    converted = session._convert_sync_response(nio_sync_response([event]))
    adapter, calls = make_adapter(monkeypatch)
    room_id = "!room:example.org"
    asyncio.run(
        adapter._handle_room_invite(
            "default",
            "@bot:example.org",
            room_id,
            converted["rooms"]["invite"][room_id],
        )
    )
    assert any("/join/" in c["endpoint"] for c in calls)
    assert adapter._account_runtime["default"]["_dm_rooms"] == {
        room_id: "@peer:example.org"
    }
