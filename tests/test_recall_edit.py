"""撤回 / 编辑按 Matrix C/S API 官方 Spec 行为的离线回归测试。

覆盖：
- 接收侧 m.room.redaction：房间版本 1-10 顶层 redacts / 11+ content.redacts、content.reason
- 接收侧事件替换（编辑）：m.relates_to.rel_type=m.replace + m.new_content 生效内容、
  回退体 "* " 不进入正文、m.new_content.m.mentions、无效替换忽略
- 发送侧：出站消息登记（明文 / E2EE）、delete_message 可选 reason、
  Send.Recall / Send.Edit 的 Spec 载荷（redact 端点 / m.replace 替换事件）、
  call_api 标准动作 delete_message 路由
"""

from types import SimpleNamespace

import pytest

from MatrixAdapter import Core as matrix_core
from MatrixAdapter.Converter import MatrixConverter
from MatrixAdapter.Core import MatrixAdapter

BOT = "@bot:matrix.example.invalid"
ALICE = "@alice:matrix.example.invalid"
ROOM = "!room:matrix.example.invalid"


class _StubResponse:
    def __init__(self, status, payload=None):
        self.status = status
        self._payload = payload if payload is not None else {}

    async def json(self):
        return self._payload


class _FakeSession:
    """假 E2EE 会话：仅实现发送路径使用到的方法"""

    def __init__(self, encrypted_rooms=None, send_result=(True, "$e2ee_evt", "")):
        self.started = True
        self.encrypted_rooms = set(encrypted_rooms or ())
        self.send_result = send_result
        self.send_calls = []

    def is_room_encrypted(self, room_id):
        return room_id in self.encrypted_rooms

    async def send_event(self, room_id, event_type, content):
        self.send_calls.append((room_id, event_type, dict(content)))
        return self.send_result


def _make_adapter():
    a = MatrixAdapter.__new__(MatrixAdapter)
    a._platform = "matrix"
    a._accounts_data = {
        "main": SimpleNamespace(
            enabled=True,
            homeserver="https://matrix.example.invalid",
            access_token="t",
        )
    }
    a.logger = SimpleNamespace(
        debug=lambda *args, **kwargs: None,
        info=lambda *args, **kwargs: None,
        warning=lambda *args, **kwargs: None,
        error=lambda *args, **kwargs: None,
    )
    a._account_runtime = {"main": {"bot_id": BOT, "access_token": "t"}}
    a._message_targets = {}
    a._nio_sessions = {}
    a._sync_tasks = {}
    a._heartbeat_meta_tasks = {}
    a._converters = {}
    a._invite_accepting = set()
    a._running = False
    a.Api = MatrixAdapter.Api(a)
    return a


def _forbid_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("不应发起平台请求")

    monkeypatch.setattr(matrix_core.client, "get", forbidden)
    monkeypatch.setattr(matrix_core.client, "post", forbidden)
    monkeypatch.setattr(matrix_core.client, "put", forbidden)


# ============================================================================
# Converter：m.room.redaction
# ============================================================================

def test_redaction_room_v1_to_v10_uses_top_level_redacts():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.redaction",
        "event_id": "$red1",
        "sender": ALICE,
        "redacts": "$orig",
        "content": {"reason": "spam"},
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["type"] == "notice"
    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$orig"
    assert ob["matrix_redaction_reason"] == "spam"
    assert ob["group_id"] == ROOM
    assert ob["matrix_room_id"] == ROOM
    assert ob["user_id"] == ALICE


def test_redaction_room_v11_uses_content_redacts():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.redaction",
        "event_id": "$red2",
        "sender": ALICE,
        "content": {"redacts": "$orig2", "reason": "已清理"},
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["matrix_redacted_event_id"] == "$orig2"
    assert ob["matrix_redaction_reason"] == "已清理"


def test_redaction_without_reason_yields_empty_reason():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.redaction",
        "event_id": "$red3",
        "sender": ALICE,
        "content": {"redacts": "$orig3"},
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=True)

    assert ob["matrix_redacted_event_id"] == "$orig3"
    assert ob["matrix_redaction_reason"] == ""
    assert "group_id" not in ob


def test_redacted_original_event_with_redacted_because_becomes_notice():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.message",
        "event_id": "$orig_redacted",
        "sender": ALICE,
        "content": {},
        "unsigned": {
            "redacted_because": {
                "type": "m.room.redaction",
                "event_id": "$red_evt",
                "sender": "@mod:matrix.example.invalid",
                "content": {"redacts": "$orig_redacted", "reason": "违规"},
            }
        },
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["type"] == "notice"
    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$orig_redacted"
    assert ob["matrix_redaction_reason"] == "违规"
    assert ob["user_id"] == "@mod:matrix.example.invalid"
    assert ob["group_id"] == ROOM


def test_redacted_original_event_falls_back_to_original_sender():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.message",
        "event_id": "$orig_redacted2",
        "sender": ALICE,
        "content": {},
        "unsigned": {"redacted_because": {"type": "m.room.redaction", "content": {}}},
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$orig_redacted2"
    assert ob["matrix_redaction_reason"] == ""
    assert ob["user_id"] == ALICE


def test_redacted_encrypted_original_event_becomes_notice():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.encrypted",
        "event_id": "$enc_redacted",
        "sender": ALICE,
        "content": {},
        "unsigned": {
            "redacted_because": {
                "type": "m.room.redaction",
                "event_id": "$red_evt2",
                "sender": ALICE,
                "content": {"redacts": "$enc_redacted"},
            }
        },
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["type"] == "notice"
    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$enc_redacted"


def test_redacted_bot_authored_message_still_reported():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.message",
        "event_id": "$bot_msg_redacted",
        "sender": BOT,
        "content": {},
        "unsigned": {
            "redacted_because": {
                "type": "m.room.redaction",
                "event_id": "$red_bot",
                "sender": "@mod:matrix.example.invalid",
                "content": {"redacts": "$bot_msg_redacted"},
            }
        },
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$bot_msg_redacted"
    assert ob["user_id"] == "@mod:matrix.example.invalid"

    # 普通 bot 自发消息仍然过滤
    plain = {
        "type": "m.room.message",
        "event_id": "$bot_plain",
        "sender": BOT,
        "content": {"msgtype": "m.text", "body": "self"},
    }
    assert converter.convert(plain, room_id=ROOM, is_dm=False) is None


# ============================================================================
# Converter：事件替换（编辑）
# ============================================================================

def _edit_event(new_content, fallback_body="* new text", extra_top=None):
    content = {
        "msgtype": "m.text",
        "body": fallback_body,
        "m.new_content": new_content,
        "m.relates_to": {"rel_type": "m.replace", "event_id": "$orig"},
    }
    if extra_top:
        content.update(extra_top)
    return {
        "type": "m.room.message",
        "event_id": "$edit1",
        "sender": ALICE,
        "content": content,
    }


def test_edit_uses_m_new_content_instead_of_fallback_body():
    converter = MatrixConverter(bot_user_id=BOT)
    event = _edit_event({"msgtype": "m.text", "body": "new text"})
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert ob["type"] == "message"
    assert ob["detail_type"] == "group"
    assert ob["matrix_edit"] is True
    assert ob["matrix_original_event_id"] == "$orig"
    assert ob["message_id"] == "$edit1"
    assert ob["message"] == [{"type": "text", "data": {"text": "new text"}}]
    assert ob["alt_message"] == "new text"


def test_edit_mentions_come_from_new_content():
    converter = MatrixConverter(bot_user_id=BOT)
    event = _edit_event(
        {
            "msgtype": "m.text",
            "body": "hi @alice",
            "m.mentions": {"user_ids": [ALICE]},
        },
        extra_top={"m.mentions": {"user_ids": ["@bob:matrix.example.invalid"]}},
    )
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    mention_ids = [s["data"]["user_id"] for s in ob["message"] if s["type"] == "mention"]
    assert mention_ids == [ALICE]


def test_edit_formatted_body_from_new_content():
    converter = MatrixConverter(bot_user_id=BOT)
    event = _edit_event(
        {
            "msgtype": "m.text",
            "body": "new text",
            "format": "org.matrix.custom.html",
            "formatted_body": "<b>new text</b>",
        }
    )
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    seg = ob["message"][0]
    assert seg["data"]["text"] == "new text"
    assert seg["data"]["html"] == "<b>new text</b>"


def test_new_content_without_replace_relation_is_not_edit():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.message",
        "event_id": "$msg1",
        "sender": ALICE,
        "content": {
            "msgtype": "m.text",
            "body": "plain",
            "m.new_content": {"msgtype": "m.text", "body": "ignored"},
        },
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert "matrix_edit" not in ob
    assert ob["message"] == [{"type": "text", "data": {"text": "plain"}}]


def test_replace_relation_without_new_content_is_not_edit():
    converter = MatrixConverter(bot_user_id=BOT)
    event = {
        "type": "m.room.message",
        "event_id": "$msg2",
        "sender": ALICE,
        "content": {
            "msgtype": "m.text",
            "body": "fallback",
            "m.relates_to": {"rel_type": "m.replace", "event_id": "$orig"},
        },
    }
    ob = converter.convert(event, room_id=ROOM, is_dm=False)

    assert "matrix_edit" not in ob
    assert ob["message"] == [{"type": "text", "data": {"text": "fallback"}}]


# ============================================================================
# Core：出站登记与 delete_message
# ============================================================================

@pytest.mark.asyncio
async def test_plain_send_registers_message_target(monkeypatch):
    adapter = _make_adapter()

    async def fake_put(url, **kwargs):
        return _StubResponse(200, {"event_id": "$sent1"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    result = await send._do_send_raw_ob12([{"type": "text", "data": {"text": "hi"}}])

    assert result["status"] == "ok"
    assert adapter._message_targets["$sent1"] == ROOM


@pytest.mark.asyncio
async def test_e2ee_send_registers_message_target():
    adapter = _make_adapter()
    fake = _FakeSession(encrypted_rooms={ROOM}, send_result=(True, "$enc_sent", ""))
    adapter._nio_sessions["main"] = fake
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    result = await send._do_send_raw_ob12([{"type": "text", "data": {"text": "secret"}}])

    assert result["status"] == "ok"
    assert adapter._message_targets["$enc_sent"] == ROOM


@pytest.mark.asyncio
async def test_delete_message_redacts_registered_room_with_reason(monkeypatch):
    adapter = _make_adapter()
    adapter._message_targets["$m1"] = ROOM
    seen = {}

    async def fake_put(url, **kwargs):
        seen["url"] = url
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$red1"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    resp = await adapter.Api.delete_message("$m1", reason="来源消息已撤回")

    assert resp["status"] == "ok"
    assert resp["message_id"] == "$red1"
    assert seen["url"].startswith(
        "https://matrix.example.invalid/_matrix/client/v3/rooms/!room:matrix.example.invalid/redact/$m1/"
    )
    assert seen["json"] == {"reason": "来源消息已撤回"}


@pytest.mark.asyncio
async def test_delete_message_without_reason_sends_empty_body(monkeypatch):
    adapter = _make_adapter()
    adapter._message_targets["$m2"] = ROOM
    seen = {}

    async def fake_put(url, **kwargs):
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$red2"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    resp = await adapter.Api.delete_message("$m2")

    assert resp["status"] == "ok"
    assert seen["json"] == {}


@pytest.mark.asyncio
async def test_delete_message_missing_context_returns_10003(monkeypatch):
    adapter = _make_adapter()
    _forbid_network(monkeypatch)

    resp = await adapter.Api.delete_message("$missing")

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10003


@pytest.mark.asyncio
async def test_call_api_routes_delete_message_standard_action(monkeypatch):
    adapter = _make_adapter()
    adapter._message_targets["$m3"] = ROOM
    seen = {}

    async def fake_put(url, **kwargs):
        seen["url"] = url
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$red3"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    resp = await adapter.call_api(
        "delete_message", message_id="$m3", reason="r", account_id="main"
    )

    assert resp["status"] == "ok"
    assert "/_matrix/client/v3/rooms/!room:matrix.example.invalid/redact/$m3/" in seen["url"]
    assert seen["json"] == {"reason": "r"}


# ============================================================================
# Core：Send.Recall / Send.Edit
# ============================================================================

@pytest.mark.asyncio
async def test_send_recall_prefers_explicit_target_room(monkeypatch):
    adapter = _make_adapter()
    seen = {}

    async def fake_put(url, **kwargs):
        seen["url"] = url
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$red4"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    resp = await send.Recall("$not_registered", reason="清理")

    assert resp["status"] == "ok"
    assert "/rooms/!room:matrix.example.invalid/redact/$not_registered/" in seen["url"]
    assert seen["json"] == {"reason": "清理"}


@pytest.mark.asyncio
async def test_send_recall_falls_back_to_registry_without_target(monkeypatch):
    adapter = _make_adapter()
    adapter._message_targets["$reg"] = ROOM
    seen = {}

    async def fake_put(url, **kwargs):
        seen["url"] = url
        return _StubResponse(200, {"event_id": "$red5"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    send = MatrixAdapter.Send(adapter, None, None, "main")
    resp = await send.Recall("$reg")

    assert resp["status"] == "ok"
    assert "/rooms/!room:matrix.example.invalid/redact/$reg/" in seen["url"]


@pytest.mark.asyncio
async def test_send_recall_missing_context_returns_10003(monkeypatch):
    adapter = _make_adapter()
    _forbid_network(monkeypatch)
    send = MatrixAdapter.Send(adapter, None, None, "main")

    resp = await send.Recall("$missing")

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10003


@pytest.mark.asyncio
async def test_send_edit_sends_m_replace_event(monkeypatch):
    adapter = _make_adapter()
    adapter._message_targets["$orig"] = ROOM
    seen = {}

    async def fake_put(url, **kwargs):
        seen["url"] = url
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$edit_evt"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    resp = await send.Edit("$orig", "new text")

    assert resp["status"] == "ok"
    assert resp["message_id"] == "$edit_evt"
    assert "/_matrix/client/v3/rooms/!room:matrix.example.invalid/send/m.room.message/" in seen["url"]

    payload = seen["json"]
    assert payload["msgtype"] == "m.text"
    assert payload["body"] == "* new text"
    assert payload["m.relates_to"] == {"rel_type": "m.replace", "event_id": "$orig"}
    assert payload["m.new_content"] == {
        "msgtype": "m.text",
        "body": "new text",
        "m.mentions": {},
    }
    assert payload["m.mentions"] == {}
    assert adapter._message_targets["$edit_evt"] == ROOM


@pytest.mark.asyncio
async def test_send_edit_content_type_maps_msgtype(monkeypatch):
    adapter = _make_adapter()
    seen = {}

    async def fake_put(url, **kwargs):
        seen["json"] = kwargs.get("json")
        return _StubResponse(200, {"event_id": "$edit_evt2"})

    monkeypatch.setattr(matrix_core.client, "put", fake_put)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    await send.Edit("$orig", "notice body", content_type="notice")

    assert seen["json"]["msgtype"] == "m.notice"
    assert seen["json"]["m.new_content"]["msgtype"] == "m.notice"


@pytest.mark.asyncio
async def test_send_edit_e2ee_uses_session(monkeypatch):
    adapter = _make_adapter()
    fake = _FakeSession(encrypted_rooms={ROOM}, send_result=(True, "$edit_enc", ""))
    adapter._nio_sessions["main"] = fake
    _forbid_network(monkeypatch)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    resp = await send.Edit("$orig", "secret edit")

    assert resp["status"] == "ok"
    assert resp["message_id"] == "$edit_enc"
    assert len(fake.send_calls) == 1
    room_id, event_type, content = fake.send_calls[0]
    assert room_id == ROOM and event_type == "m.room.message"
    assert content["m.relates_to"] == {"rel_type": "m.replace", "event_id": "$orig"}
    assert content["m.new_content"]["body"] == "secret edit"
    assert content["body"] == "* secret edit"
    assert adapter._message_targets["$edit_enc"] == ROOM


@pytest.mark.asyncio
async def test_send_edit_missing_context_returns_10003(monkeypatch):
    adapter = _make_adapter()
    _forbid_network(monkeypatch)
    send = MatrixAdapter.Send(adapter, None, None, "main")

    resp = await send.Edit("$missing", "new text")

    assert resp["status"] == "failed"
    assert resp["retcode"] == 10003


@pytest.mark.asyncio
async def test_send_edit_e2ee_failure_returns_34100(monkeypatch):
    adapter = _make_adapter()
    fake = _FakeSession(encrypted_rooms={ROOM}, send_result=(False, "", "M_FORBIDDEN"))
    adapter._nio_sessions["main"] = fake
    _forbid_network(monkeypatch)
    send = MatrixAdapter.Send(adapter, "group", ROOM, "main")
    resp = await send.Edit("$orig", "secret edit")

    assert resp["status"] == "failed"
    assert resp["retcode"] == 34100


# ============================================================================
# NioSession：房间版本 11+ 撤回事件透传
# ============================================================================

def _nio_sync_response(events, room_id=ROOM):
    from nio.responses import (
        DeviceList,
        DeviceOneTimeKeyCount,
        RoomInfo,
        Rooms,
        SyncResponse,
        Timeline,
    )

    timeline = Timeline(events=events, limited=False, prev_batch="pb")
    room_info = RoomInfo(
        timeline=timeline,
        state=[],
        ephemeral=[],
        account_data=[],
        summary=None,
        unread_notifications=None,
        unread_thread_notifications=None,
    )
    return SyncResponse(
        next_batch="nb",
        rooms=Rooms(invite={}, join={room_id: room_info}, leave={}),
        device_key_count=DeviceOneTimeKeyCount(signed_curve25519=0, curve25519=0),
        device_list=DeviceList(changed=[], left=[]),
        to_device_events=[],
        presence_events=[],
    )


def test_nio_sync_rescues_room_v11_redaction_and_skips_malformed():
    pytest.importorskip("nio")
    from nio.events import Event

    from MatrixAdapter.NioSession import NioSession

    raw_v11_redaction = {
        "type": "m.room.redaction",
        "event_id": "$red11",
        "sender": ALICE,
        "origin_server_ts": 1700000000000,
        "content": {"redacts": "$orig11", "reason": "r11"},
    }
    malformed_message = {
        "type": "m.room.message",
        "event_id": "$bad_msg",
        "sender": ALICE,
        "origin_server_ts": 1700000000001,
        "content": "not-a-dict",
    }
    parsed = [
        Event.parse_event(raw_v11_redaction),
        Event.parse_event(malformed_message),
    ]
    session = NioSession.__new__(NioSession)
    session._account_name = "main"
    session._client = None
    session._logger = None

    data = session._convert_sync_response(_nio_sync_response(parsed))
    events = data["rooms"]["join"][ROOM]["timeline"]["events"]

    assert [e["event_id"] for e in events] == ["$red11"]

    converter = MatrixConverter(bot_user_id=BOT)
    ob = converter.convert(events[0], room_id=ROOM, is_dm=False)
    assert ob["type"] == "notice"
    assert ob["detail_type"] == "matrix_redaction"
    assert ob["matrix_redacted_event_id"] == "$orig11"
    assert ob["matrix_redaction_reason"] == "r11"
