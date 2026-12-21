import time
import uuid
from typing import Dict, Optional, List

from ErisPulse.Core import logger as _core_logger
from ErisPulse.Core.Bases import BaseConverter


class MatrixConverter(BaseConverter):
    def __init__(self, bot_user_id: str = ""):
        super().__init__(platform="matrix")
        self.logger = _core_logger.get_child("MatrixConverter", relative=False)
        self.bot_user_id = bot_user_id
        self._dm_rooms: Dict[str, str] = {}

    def set_dm_rooms(self, dm_rooms: Dict[str, str]):
        self._dm_rooms = dm_rooms

    def convert(self, raw_event: Dict, room_id: str = "", is_dm: bool = False) -> Optional[Dict]:
        if not isinstance(raw_event, dict):
            return None

        event_type = raw_event.get("type", "")
        event_id = raw_event.get("event_id", str(uuid.uuid4()))

        origin_server_ts = raw_event.get("origin_server_ts", 0)
        if origin_server_ts:
            if origin_server_ts > 10**12:
                event_time = int(origin_server_ts / 1000)
            else:
                event_time = int(origin_server_ts)
        else:
            event_time = int(time.time())

        sender = raw_event.get("sender", "")
        unsigned = raw_event.get("unsigned")
        redacted_because = unsigned.get("redacted_because") if isinstance(unsigned, dict) else None
        # 已被撤回的原事件即使由 bot 发出也需要上报（撤回人可能是其他成员）
        if sender == self.bot_user_id and not isinstance(redacted_because, dict):
            return None

        # 基础事件结构（BaseConverter 骨架 + Matrix 语义覆盖）
        base_event = self.build_base_event(raw_event, event_type)
        base_event["id"] = str(event_id)
        base_event["time"] = event_time
        base_event["type"] = ""
        base_event["detail_type"] = ""
        base_event["self"]["user_id"] = self.bot_user_id

        if is_dm:
            base_event["detail_type"] = "private"
        else:
            base_event["detail_type"] = "group"

        if isinstance(redacted_because, dict):
            return self._handle_redacted_event(raw_event, base_event, room_id, is_dm)

        handler = getattr(self, f"_handle_{event_type.replace('.', '_')}", None)
        if handler:
            return handler(raw_event, base_event, room_id, is_dm)

        if event_type.startswith("m.room."):
            return self._handle_m_room_generic(raw_event, base_event, room_id, is_dm)

        return self._create_unknown_event(raw_event, event_id, event_type)

    def _handle_m_room_message(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        base_event["type"] = "message"
        base_event["message_id"] = str(raw_event.get("event_id", ""))
        base_event["user_id"] = raw_event.get("sender", "")
        base_event["user_nickname"] = raw_event.get("sender", "")

        content = raw_event.get("content", {})
        if not isinstance(content, dict):
            content = {}

        relates_to = content.get("m.relates_to")
        if not isinstance(relates_to, dict):
            relates_to = {}
        rel_type = relates_to.get("rel_type", "")

        # 事件替换（编辑）：m.relates_to.rel_type == m.replace 且携带 m.new_content；
        # 生效内容以 m.new_content 为准，顶层 content 仅为回退表示（body 带 "* " 前缀）
        new_content = content.get("m.new_content")
        is_replace = rel_type == "m.replace" and isinstance(new_content, dict)
        effective_content = new_content if is_replace else content

        message_segments = self._parse_message_content(effective_content, raw_event)

        # m.mentions（Matrix v1.11+ 规范）→ 标准 mention 段；@room 记为 user_id="all"
        mentions = effective_content.get("m.mentions")
        if not isinstance(mentions, dict):
            mentions = {}
        mentioned_ids = list(mentions.get("user_ids") or [])
        if mentions.get("room"):
            mentioned_ids.append("all")
        for uid in mentioned_ids:
            if isinstance(uid, str) and uid:
                message_segments.append({"type": "mention", "data": {"user_id": uid}})

        alt_message = self._generate_alt_message(message_segments)

        base_event["message"] = message_segments
        base_event["alt_message"] = alt_message

        if room_id:
            base_event["matrix_room_id"] = room_id
            if is_dm:
                pass
            else:
                base_event["group_id"] = room_id

        if rel_type == "m.in_reply_to":
            reply_event_id = relates_to.get("event_id", "")
            if reply_event_id:
                reply_seg = {"type": "reply", "data": {"message_id": reply_event_id}}
                base_event["message"].insert(0, reply_seg)
        elif rel_type == "m.thread":
            base_event["thread_id"] = relates_to.get("event_id", "")

        if is_replace:
            base_event["matrix_edit"] = True
            base_event["matrix_original_event_id"] = relates_to.get("event_id", "")

        return base_event

    def _handle_m_room_member(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        base_event["type"] = "notice"
        base_event["user_id"] = raw_event.get("sender", "")
        base_event["user_nickname"] = raw_event.get("sender", "")

        content = raw_event.get("content", {})
        prev_content = raw_event.get("unsigned", {}).get("prev_content", {})
        membership = content.get("membership", "")
        prev_membership = prev_content.get("membership", "")

        state_key = raw_event.get("state_key", "")
        target_user = state_key

        if membership == "join" and prev_membership != "join":
            base_event["detail_type"] = "group_member_increase"
            base_event["user_id"] = target_user
            displayname = content.get("displayname", target_user)
            base_event["user_nickname"] = displayname
            base_event["operator_id"] = raw_event.get("sender", "")
            base_event["group_id"] = room_id
            base_event["matrix_room_id"] = room_id
        elif membership in ("leave", "ban") and prev_membership == "join":
            base_event["detail_type"] = "group_member_decrease"
            base_event["user_id"] = target_user
            base_event["user_nickname"] = content.get("displayname", target_user)
            base_event["operator_id"] = raw_event.get("sender", "")
            base_event["group_id"] = room_id
            base_event["matrix_room_id"] = room_id
        else:
            base_event["detail_type"] = "matrix_member_update"
            base_event["user_id"] = target_user
            base_event["group_id"] = room_id
            base_event["matrix_room_id"] = room_id
            base_event["matrix_membership"] = membership

        return base_event

    def _handle_m_reaction(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        base_event["type"] = "notice"
        base_event["detail_type"] = "matrix_reaction"
        base_event["user_id"] = raw_event.get("sender", "")
        base_event["matrix_room_id"] = room_id
        if not is_dm:
            base_event["group_id"] = room_id

        content = raw_event.get("content", {})
        relates_to = content.get("m.relates_to", {})
        base_event["matrix_reaction_event_id"] = relates_to.get("event_id", "")
        base_event["matrix_reaction_key"] = relates_to.get("key", "")

        return base_event

    def _handle_redacted_event(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        # 已被撤回的原事件：服务端仅保留脱敏字段，并在 unsigned.redacted_because 附带撤回事件
        because = raw_event["unsigned"]["redacted_because"]
        because_content = because.get("content")
        if not isinstance(because_content, dict):
            because_content = {}

        base_event["type"] = "notice"
        base_event["detail_type"] = "matrix_redaction"
        base_event["user_id"] = because.get("sender") or raw_event.get("sender", "")
        base_event["matrix_room_id"] = room_id
        if not is_dm:
            base_event["group_id"] = room_id
        base_event["matrix_redacted_event_id"] = str(raw_event.get("event_id", ""))
        base_event["matrix_redaction_reason"] = str(because_content.get("reason", "") or "")

        return base_event

    def _handle_m_room_redaction(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        base_event["type"] = "notice"
        base_event["detail_type"] = "matrix_redaction"
        base_event["user_id"] = raw_event.get("sender", "")
        base_event["matrix_room_id"] = room_id
        if not is_dm:
            base_event["group_id"] = room_id

        content = raw_event.get("content", {})
        if not isinstance(content, dict):
            content = {}
        # redacts：房间版本 1-10 位于事件顶层，房间版本 11+ 移入 content.redacts
        redacts = raw_event.get("redacts", "") or content.get("redacts", "")
        base_event["matrix_redacted_event_id"] = redacts
        base_event["matrix_redaction_reason"] = str(content.get("reason", "") or "")

        return base_event

    def _handle_m_room_generic(self, raw_event: Dict, base_event: Dict, room_id: str, is_dm: bool) -> Dict:
        event_type = raw_event.get("type", "")
        base_event["type"] = "notice"
        base_event["detail_type"] = f"matrix_{event_type.replace('.', '_').replace('m_room_', '')}"
        base_event["user_id"] = raw_event.get("sender", "")
        base_event["matrix_room_id"] = room_id
        if not is_dm:
            base_event["group_id"] = room_id

        return base_event

    def _parse_message_content(self, content: Dict, raw_event: Dict) -> List[Dict]:
        segments = []
        msgtype = content.get("msgtype", "m.text")
        body = content.get("body", "")
        formatted_body = content.get("formatted_body", "")

        if msgtype in ("m.text", "m.notice", "m.emote"):
            seg_data = {"text": body}
            if formatted_body:
                seg_data["html"] = formatted_body
            segments.append({"type": "text", "data": seg_data})

        elif msgtype == "m.image":
            url = content.get("url", "")
            enc_file = content.get("file") if not url else None
            data = {
                "filename": body,
                "info": content.get("info", {}),
            }
            if enc_file:
                data["url"] = enc_file.get("url", "")
                data["matrix_encrypted_file"] = enc_file
                data["encrypted"] = True
            else:
                data["url"] = url
                data["matrix_mxc"] = url
            segments.append({"type": "image", "data": data})

        elif msgtype == "m.audio":
            url = content.get("url", "")
            enc_file = content.get("file") if not url else None
            data = {
                "filename": body,
                "info": content.get("info", {}),
            }
            if enc_file:
                data["url"] = enc_file.get("url", "")
                data["matrix_encrypted_file"] = enc_file
                data["encrypted"] = True
            else:
                data["url"] = url
                data["matrix_mxc"] = url
            # 标准消息段名为 audio（OB12/ErisPulse 规范；"voice" 是发送方法名，不是段名）
            segments.append({"type": "audio", "data": data})

        elif msgtype == "m.video":
            url = content.get("url", "")
            enc_file = content.get("file") if not url else None
            data = {
                "filename": body,
                "info": content.get("info", {}),
            }
            if enc_file:
                data["url"] = enc_file.get("url", "")
                data["matrix_encrypted_file"] = enc_file
                data["encrypted"] = True
            else:
                data["url"] = url
                data["matrix_mxc"] = url
            segments.append({"type": "video", "data": data})

        elif msgtype == "m.file":
            url = content.get("url", "")
            enc_file = content.get("file") if not url else None
            data = {
                "filename": body,
                "info": content.get("info", {}),
            }
            if enc_file:
                data["url"] = enc_file.get("url", "")
                data["matrix_encrypted_file"] = enc_file
                data["encrypted"] = True
            else:
                data["url"] = url
                data["matrix_mxc"] = url
            segments.append({"type": "file", "data": data})

        elif msgtype == "m.location":
            geo_uri = content.get("geo_uri", "")
            # geo URI 形如 geo:37.78,-122.39;u=35（可带海拔/精度参数，取前两个坐标）
            latitude, longitude = 0.0, 0.0
            if geo_uri.startswith("geo:"):
                coords = geo_uri[4:].split(";")[0].split(",")
                if len(coords) >= 2:
                    try:
                        latitude = float(coords[0].strip())
                        longitude = float(coords[1].strip())
                    except ValueError as e:
                        # 坐标非数值软降级为 0.0，保留原始 geo URI 供下游自行解析
                        self.logger.debug(f"geo URI 坐标解析失败，回退 0.0 (uri={geo_uri!r}): {e}")
            segments.append({
                "type": "location",
                "data": {
                    "latitude": latitude,
                    "longitude": longitude,
                    "matrix_geo_uri": geo_uri,
                    "text": body,
                },
            })

        return segments

    def _create_unknown_event(self, raw_event: Dict, event_id: str, event_type: str) -> Dict:
        return {
            "id": event_id,
            "time": int(time.time()),
            "type": "unknown",
            "detail_type": "unknown",
            "platform": "matrix",
            "self": {"platform": "matrix", "user_id": self.bot_user_id},
            "matrix_raw": raw_event,
            "matrix_raw_type": event_type,
            "warning": f"Unsupported event type: {event_type}",
            "alt_message": "This event type is not supported by this system.",
        }

    def _generate_alt_message(self, segments: List[Dict]) -> str:
        parts = []
        for seg in segments:
            seg_type = seg["type"]
            data = seg.get("data", {})
            if seg_type == "text":
                parts.append(data.get("text", ""))
            elif seg_type == "image":
                parts.append("[图片]")
            elif seg_type in ("audio", "voice"):
                parts.append("[语音]")
            elif seg_type == "mention":
                mid = str(data.get("user_id", ""))
                parts.append(mid if mid.startswith("@") else f"@{mid}")
            elif seg_type == "video":
                parts.append("[视频]")
            elif seg_type == "file":
                parts.append(f"[文件:{data.get('filename', '')}]")
            elif seg_type == "location":
                parts.append("[位置]")
            elif seg_type == "reply":
                parts.append("[回复]")
        return " ".join(parts).strip()
