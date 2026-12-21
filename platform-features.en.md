[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Matrix Platform Features

MatrixAdapter is built on the [Matrix protocol](https://spec.matrix.org/), integrating all core functional modules of the Matrix protocol and providing unified event handling and message operation interfaces.

---

## Document Info

- Module version: 4.7.0
- Maintainer: ErisPulse
- Last updated: 2026-12-21

## Overview

- Platform: Matrix is an open decentralized communication protocol supporting private chats, groups and more
- Adapter name: MatrixAdapter
- Multi-account: multiple Matrix accounts can be configured simultaneously
- Connection: Long Polling (via the Matrix Sync API `/sync`)
- Authentication: based on access_token, or user_id + password login to obtain a token
- Chain modifiers: supports `.Reply()`, `.At()`, `.AtAll()` and other chained modifier methods
- OneBot12 compatibility: supports sending OneBot12-format messages

## Configuration

MatrixAdapter supports multi-account configuration; each account independently configures homeserver and authentication info.

```toml
# config.toml
# Account 1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Matrix server address (required)
access_token = "YOUR_ACCESS_TOKEN"          # Access token (either this or user_id+password)
user_id = ""                                # Matrix user ID (e.g. @bot:matrix.org)
password = ""                               # Matrix user password
auto_accept_invites = true                  # Whether to auto-accept room invites (optional, default true)
enabled = true                              # Whether to enable (optional, default true)

# Account 2
[Matrix_Adapter.accounts.bot2]
homeserver = "https://matrix.example.com"
access_token = "ANOTHER_TOKEN"
enabled = true
```

> Legacy compatibility: if an old single-account `[Matrix_Adapter]` configuration (containing access_token) is detected, it is automatically migrated to `accounts.default`.

**Configuration fields (per account):**
- `homeserver`: Matrix server address (required), defaults to `https://matrix.org`
- `access_token`: access token, obtainable from a Matrix client. If you already have a token, just fill it in
- `user_id`: Matrix user ID (e.g. `@bot:matrix.org`), used together with `password` to log in
- `password`: Matrix user password, used for auto-login to obtain an access_token
- `auto_accept_invites`: whether to auto-accept room invites, defaults to `true`
- `enabled`: whether to enable this account (optional, default true)
- `encryption_enabled`: whether to enable end-to-end encryption, defaults to `false`
- `trust_all_devices`: whether to auto-trust unverified devices (E2EE), defaults to `true`
- `device_id`: device ID (E2EE, usually auto-resolved, no need to fill in)
- `store_path`: crypto session store directory (E2EE), defaults to `data/matrix/<account_name>`

**Authentication methods:**
- Method 1 (recommended): provide `access_token` directly
- Method 2: provide `user_id` and `password`; the adapter automatically calls the login API to obtain a token

## v5 paradigm updates (4.2.0)

- **BaseConverter inheritance**: common converter fields are built by the framework's build_base_event
- **Api DSL**: get_self_info/get_user_info/get_group_info/get_group_list/get_group_member_list/leave_group/delete_message(redact) + meta actions
- **Message events add message_id** (event_id); the message registry supports delete_message
- **spawn_background task ownership**: sync/heartbeat tasks now use runtime.spawn_background
- **Soft framework dependency**: runtime detects ErisPulse>=2.7.1 and prompts; version logged at startup
- Matrix has no native button capability; the standard keyboard segment is gracefully ignored (no error)

## End-to-End Encryption (4.3.0)

Since 4.3.0 the adapter natively supports end-to-end encryption for encrypted rooms (based on matrix-nio[e2e] / vodozemac):

```toml
[Matrix_Adapter.accounts.default]
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # Enable (default false, existing deployments unaffected)
trust_all_devices = true        # Auto-trust unverified devices (default; false is strict mode)
```

- Messages in encrypted rooms are auto-decrypted/encrypted on receive/send; media is end-to-end encrypted (`m.file.encrypted`)
- `device_id` is auto-resolved and persisted; sessions are stored in `store_path` (default `data/matrix/<account_name>`, **do not delete**, otherwise historical messages cannot be decrypted)
- The event Mixin adds `event.is_encrypted()`; media segments carry `matrix_encrypted_file` (JWK), decryptable via `MatrixAdapter.decrypt_media()`
- Cross-signing and server-side key backup are not supported; requires Python >= 3.10
- When not enabled or matrix-nio is not installed, it automatically downgrades to plaintext mode

See the [End-to-End Encryption (E2EE)](#end-to-end-encryption-e2ee) section below and the [adapter README](https://github.com/ErisPulse/ErisPulse-MatrixAdapter) for details.

## Recall / edit (4.7.0)

Recall and edits are implemented strictly according to the redaction and event replacements specifications of the [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/):

- **Sending recalls**: `Send.Recall(message_id, reason="")` / `Api.delete_message(message_id, reason="")` calls `PUT /_matrix/client/v3/rooms/{roomId}/redact/{eventId}/{txnId}`; the request body may carry `reason` (visible to room members via the `m.room.redaction` event). Messages sent by the bot itself and received events are both registered as `event_id → room_id`; `Send.Edit` / `Send.Recall` prefer the room given by `To()` and fall back to the registry when it cannot be resolved
- **Sending edits**: `Send.Edit(message_id, text, content_type="text")` sends an `m.room.message` replacement event: `m.relates_to.rel_type = m.replace` with the complete new content in `m.new_content`, and a `* `-prefixed fallback body at the top level; `content_type` supports `text` / `notice` / `emote`; in encrypted rooms it is sent encrypted via nio with `m.relates_to` in the cleartext layer
- **Receiving recalls**: `m.room.redaction` supports room versions 1-10 (top-level `redacts`) and 11+ (`content.redacts`); `content.reason` is exposed as `matrix_redaction_reason`; room version 11+ redaction events are no longer dropped on the nio path
- **Receiving already-redacted events**: original events carrying `unsigned.redacted_because` are converted to `matrix_redaction` notices (`user_id` is the redactor)
- **Receiving edits**: only events with `m.relates_to.rel_type == m.replace` and `m.new_content` are marked `matrix_edit`; `message` / `alt_message` / `mention` segments come from `m.new_content`, not from the `* `-prefixed fallback body

## Standardization alignment

This section describes how the adapter aligns with the ErisPulse standardization specifications. See the SDK documents API Response Specification (`docs/zh-CN/standards/api-response.md`) and Send Method Specification (`docs/zh-CN/standards/send-method-spec.md`) for details.

### Multi-account handling (since 4.6.1)

- All events inject `self.account_id` (originating account name); access_token-login accounts complete multi-account handling and event return routing correctly even when `user_id` is empty

### Error code normalization (4.6.x)

- **Media upload/download failures and request timeouts unified to 33001** (network error)
- **Platform API failures unified to 34100** (platform error); the Matrix errcode is kept in the `message` and `matrix_raw` fields
- **Missing recall/edit context 10003**: `delete_message` / `Send.Recall` / `Send.Edit` return a parameter error when the message ownership context is not found

| retcode | Description |
|---------|------|
| 0 | Success |
| 10002 | Unsupported action (e.g. get_friend_list, Matrix has no friend concept; fragmented transfer actions unimplemented; `get_file` accepts only `mxc://` resource identifiers) |
| 10004 | Unsupported retrieval method (`get_file` requesting `url` / `path` for an mxc resource; mxc is not an HTTP address) |
| 10003 | Invalid send target (cannot resolve to a Matrix room), missing recall/edit context |
| 33001 | Network error (media upload/download failure, request timeout) |
| 34100 | Platform API failure (Matrix errcode kept in message and matrix_raw) |

### Send specification

- All Send methods read `send_context`: within an event chain the current event's originating account is used automatically; an account explicitly set via `Using()` takes precedence
- HTML method: `.Html(html, fallback)` sends rich-text messages; `HTML` is the canonical-spelling alias (`Html` retained for compatibility with existing modules)
- `get_group_list` fills in the `group_name` field for each item (consistent with `get_group_info`)

### Standard Api action examples

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")
result = await matrix.Api.get_self_info()            # /account/whoami
result = await matrix.Api.get_group_info(room_id)    # m.room.name
result = await matrix.Api.get_group_list()           # /joined_rooms (each item includes group_name)
await matrix.Api.delete_message(event_id, reason="optional reason")  # redact (registry completes room_id)
```

`upload_file` uploads to the content repository via `/media/v3/upload`, returning the `mxc://` content_uri as `file_id`;
`get_file` downloads bytes via `/media/v3/download` (only `type=data`; mxc is not an HTTP address, `type=url` returns 10004).
`upload_file_fragmented` / `get_file_fragmented` (including stage methods) return `retcode=10002` (the content repository has no fragmented endpoint),
and the framework falls back to the `sdk.file` local backend.

---

### Implemented platform capabilities

- **Events**: messages (m.room.message: text/image/file/audio-video/reply/edit), member increase/decrease (m.room.member), state events such as room name changes
- **Sessions**: private (DM rooms auto-discovered) / group (rooms); sending supports Text/Image/File/Voice/Video/Markdown/Raw_ob12
- **API**: whoami/profile/joined_rooms/room state/member list/leave/redact (see the Api DSL above)

---

## Supported message sending types

All sending methods use chained syntax, for example:
```python
from ErisPulse.Core import adapter
matrix = adapter.get("matrix")

await matrix.Send.To("group", room_id).Text("Hello World!")
```

Supported sending types include:
- `.Text(text: str)`: send a plain-text message.
- `.Image(file: bytes | str)`: send an image message; supports file path, URL, MXC URI, binary data.
- `.Voice(file: bytes | str)`: send a voice message; supports file path, URL, MXC URI, binary data.
- `.Video(file: bytes | str)`: send a video message; supports file path, URL, MXC URI, binary data.
- `.File(file: bytes | str, filename: str = "")`: send a file message; supports file path, URL, MXC URI, binary data.
- `.Notice(text: str)`: send a notice message (Matrix's m.notice type).
- `.Html(html: str, fallback: str = "")`: send an HTML-format message with rich-text content (`HTML` is the canonical-spelling alias).
- `.MergeForward(nodes, title="Merged chat history")`: send a merge-forward message (formatted_body blockquote form; the whitelist strips details/inline styles).
- `.Recall(message_id: str, reason: str = "")`: recall a message (Matrix redact, optional recall reason).
- `.Edit(message_id: str, text: str, content_type: str = "text")`: edit a sent message (Matrix `m.replace` event replacement; `content_type` supports `text`/`notice`/`emote`).
- `.Raw_ob12(message: List[Dict], **kwargs)`: send an OneBot12-format message.

### Chain modifier methods (composable)

Chain modifier methods return `self`, support chaining, and must be called before the final sending method:

- `.Reply(message_id: str)`: reply to a given message (via the Matrix `m.in_reply_to` relation).
- `.At(user_id: str)`: @ a given user (via the Matrix `m.mentions` field).
- `.AtAll()`: @ everyone in the room (via the Matrix `@room` mention).

### Chained call examples

```python
# Basic send (the "user" target accepts a user ID (@user:server, auto-resolves the DM room) or a room ID (!room:server))
await matrix.Send.To("user", "@alice:matrix.org").Text("Hello")

# Reply to a message
await matrix.Send.To("group", room_id).Reply("$event_id").Text("Reply message")

# @user
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("Hello")

# @everyone
await matrix.Send.To("group", room_id).AtAll().Text("Announcement")

# Combined: reply + @
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("Composite message")

# Send an HTML message
await matrix.Send.To("group", room_id).Html("<h1>Title</h1><p>Content</p>", fallback="Title\nContent")

# Send a notice message
await matrix.Send.To("group", room_id).Notice("System notice")
```

### OneBot12 message support

The adapter supports sending OneBot12-format messages for cross-platform message compatibility:

```python
# Send an OneBot12-format message
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await matrix.Send.To("user", dm_room_id).Raw_ob12(ob12_msg)

# With chain modifiers
ob12_msg = [{"type": "text", "data": {"text": "Reply message"}}]
await matrix.Send.To("group", room_id).Reply("$event_id").Raw_ob12(ob12_msg)

# Composite message
ob12_msg = [
    {"type": "text", "data": {"text": "Look at this image:"}},
    {"type": "image", "data": {"file": "https://example.com/image.png"}},
    {"type": "text", "data": {"text": "Nice, right?"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)

# Location message (standard location segment → Matrix m.location; split into a separate event when coexisting with text)
ob12_msg = [
    {"type": "text", "data": {"text": "I am here"}},
    {"type": "location", "data": {"latitude": 39.9, "longitude": 116.4, "title": "Beijing"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)
```

## Sending method return values

All sending methods return a Task object that can be awaited directly for the send result. Results follow the ErisPulse adapter standardized return specification:

```python
{
    "status": "ok",           // execution status: "ok" or "failed"
    "retcode": 0,             // return code
    "data": {...},            // response data
    "message_id": "$event_id", // Matrix event ID
    "message": "",            // error message
    "matrix_raw": {...}       // raw response data
}
```

See the [Standardization alignment](#standardization-alignment) section above for the error code specification.

## Platform-specific event types

Check `platform=="matrix"` before using these platform features

### Key differences

1. **Decentralized architecture**: Matrix is a decentralized communication protocol; user IDs use `@user:server.domain`, room IDs use `!room_id:server.domain`
2. **Room concept**: Matrix does not distinguish group chats from private chats; all conversations are "rooms". The adapter identifies private rooms automatically via DM (Direct Message) account data
3. **Long Polling sync**: uses the `/sync` API to long-poll for new events, not WebSocket
4. **MXC URI**: media files are referenced via the `mxc://server.domain/media_id` format
5. **HTML rich text**: supports sending HTML-format messages via `formatted_body`
6. **Reactions**: supports message-level reactions, distinct from traditional reply messages
7. **Message editing**: supports editing sent messages via the `m.replace` relation
8. **Message redaction**: supports recalling/deleting messages via `m.room.redaction`

### Extension fields

- All specific fields are marked with the `matrix_` prefix
- Raw data is kept in the `matrix_raw` field
- `matrix_raw_type` identifies the original Matrix event type (e.g. `m.room.message`, `m.room.member`)

### Special field examples

```python
# Group message
{
  "type": "message",
  "detail_type": "group",
  "user_id": "@user:matrix.org",
  "group_id": "!room_id:matrix.org",
  "matrix_room_id": "!room_id:matrix.org"
}

# Private message
{
  "type": "message",
  "detail_type": "private",
  "user_id": "@user:matrix.org",
  "matrix_room_id": "!dm_room_id:matrix.org"
}

# Reaction
{
  "type": "notice",
  "detail_type": "matrix_reaction",
  "matrix_reaction_event_id": "$reacted_msg_id",
  "matrix_reaction_key": "👍"
}

# Message redaction
{
  "type": "notice",
  "detail_type": "matrix_redaction",
  "matrix_redacted_event_id": "$deleted_msg_id",
  "matrix_redaction_reason": "spam"
}

# Message edit
{
  "type": "message",
  "detail_type": "group",
  "matrix_edit": true,
  "matrix_original_event_id": "$original_event_id"
}

# Thread message
{
  "type": "message",
  "detail_type": "group",
  "thread_id": "$thread_root_id"
}
```

### Message segment types

Matrix messages are auto-converted to the corresponding segments by `msgtype`:

| msgtype | Converted type | Description |
|---|---|---|
| m.text | `text` | Text message |
| m.notice | `text` | Notice message |
| m.emote | `text` | Emote message |
| m.image | `image` | Image message |
| m.audio | `audio` | Audio message (the standard segment name is `audio`; `voice` is a sending method name, not a segment name) |
| m.video | `video` | Video message |
| m.file | `file` | File message |
| m.location | `location` | Location message (latitude/longitude parsed from the geo URI) |

> Mentions: `m.mentions` in the message content (Matrix v1.11+ spec) is converted to the standard `mention` segment —
> `m.mentions.user_ids` → `mention(user_id=...)`, `m.mentions.room` → `mention(user_id="all")`.

Segment structure examples:

```json
// Text message (with HTML)
{
  "type": "text",
  "data": {
    "text": "Plain text content",
    "html": "<b>HTML content</b>"
  }
}

// Image message
{
  "type": "image",
  "data": {
    "url": "mxc://matrix.org/abc123",
    "filename": "photo.png",
    "matrix_mxc": "mxc://matrix.org/abc123",
    "info": {
      "mimetype": "image/png",
      "w": 800,
      "h": 600,
      "size": 123456
    }
  }
}

// Location message (latitude/longitude parsed from the geo URI)
{
  "type": "location",
  "data": {
    "latitude": 39.9,
    "longitude": 116.4,
    "matrix_geo_uri": "geo:39.9,116.4",
    "text": "Beijing"
  }
}
```

### Event Mixin methods

MatrixAdapter registers the following event mixin methods, callable directly in event handling:

| Method | Return type | Description |
|------|----------|------|
| `get_room_id()` | `str` | Get the room ID |
| `get_matrix_event_type()` | `str` | Get the original Matrix event type |
| `get_matrix_sender()` | `str` | Get the original sender ID |
| `get_reaction_key()` | `str` | Get the reaction emoji |
| `is_edited()` | `bool` | Whether the message is an edit |
| `is_notice()` | `bool` | Whether the message is of m.notice type |

```python
@message.on_message()
async def handle_message(event):
    if event.get("platform") != "matrix":
        return

    room_id = event.get_room_id()
    event_type = event.get_matrix_event_type()
    sender = event.get_matrix_sender()
    is_edited = event.is_edited()
    is_notice = event.is_notice()
```

## Sync API connection

### Sync flow

1. Authenticate with access_token or user_id + password
2. Call `/_matrix/client/v3/account/whoami` to obtain bot_user_id
3. Emit the connect meta event
4. Perform the initial sync (`/_matrix/client/v3/sync?timeout=0`) to obtain the `next_batch` token
5. Discover DM rooms (`/_matrix/client/v3/user/{user_id}/account_data/m.direct`)
6. Start the Long Polling sync loop (`/_matrix/client/v3/sync?since={next_batch}&timeout=30000`)
7. Process the new events returned by each sync, convert and emit them

### Heartbeat mechanism

- The adapter emits a `heartbeat` meta event every 30 seconds
- Emits a `connect` meta event on successful connection
- Emits a `disconnect` meta event on shutdown

### Room invites

- On receiving a room invite (a room in `invite` state), if `auto_accept_invites` is `true` (default), the adapter joins the room automatically
- Joining a room calls the `/_matrix/client/v3/join/{room_id}` endpoint

## End-to-End Encryption (E2EE)

Since 4.3.0 the adapter natively supports end-to-end encryption for encrypted rooms (based on matrix-nio[e2e] / vodozemac), enabled with `encryption_enabled = true`.

### How it works

- **Sync**: when enabled, sync runs through the nio E2EE session; device key upload, one-time key replenishment and to-device messages (Olm/Megolm session key distribution) are all handled automatically; `m.room.encrypted` events in the timeline are auto-decrypted to plaintext events before unified conversion
- **Sending**: when the target room is encrypted, the Megolm session is shared automatically and the payload encrypted; events that fail to decrypt are skipped with a warning logged
- **Media**: media uploads in encrypted rooms are end-to-end encrypted (`m.file.encrypted`); receiving-side media segments carry `matrix_encrypted_file` (JWK, with url/key/iv/hashes), and after downloading the ciphertext it can be decrypted via `MatrixAdapter.decrypt_media(ciphertext, key, iv, sha256)`
- **Devices**: `device_id` is auto-resolved (login response → `/whoami` → local persistence); password re-login reuses the same device; `trust_all_devices = true` (default) auto-trusts unverified devices (bot-scenario convention), `false` is strict mode
- **Downgrade**: when E2EE is not enabled or matrix-nio is not installed, it automatically falls back to the plaintext REST path, behaving exactly like older versions

### Module-side interface

- Event Mixin: `event.is_encrypted()` checks whether a message came from an encrypted room
- Media segment markers: `encrypted: true` and `matrix_encrypted_file` (JWK)
- Decryption helper: `MatrixAdapter.decrypt_media(file_bytes, key, iv, hash_value) -> bytes`

### Known limitations

- Cross-signing and server-side key backup (room key backup) are not supported
- After deleting the local session store directory (`store_path`, default `data/matrix/<account_name>`), historical messages cannot be decrypted
- Interactive SAS (emoji) verification is not yet supported; planned for a future release

## Usage examples

### Handling group messages

```python
from ErisPulse.Core.Event import message
from ErisPulse import sdk

matrix = sdk.adapter.get("matrix")

@message.on_message()
async def handle_group_msg(event):
    if event.get("platform") != "matrix":
        return
    if event.get("detail_type") != "group":
        return

    text = event.get_text()
    room_id = event.get("group_id")

    if text == "hello":
        await matrix.Send.To("group", room_id).Reply(
            event.get("message_id")
        ).Text("Hello!")
```

### Handling reactions

```python
from ErisPulse.Core.Event import notice

@notice.on_notice()
async def handle_reaction(event):
    if event.get("platform") != "matrix":
        return

    if event.get("detail_type") == "matrix_reaction":
        reaction_key = event.get("matrix_reaction_key")
        reacted_event_id = event.get("matrix_reaction_event_id")
        room_id = event.get_room_id()
        # Handle the reaction...
```

### Sending media messages

```python
# Send an image (URL)
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# Send an image (MXC URI)
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# Send an image (binary data)
with open("image.png", "rb") as f:
    image_bytes = f.read()
await matrix.Send.To("group", room_id).Image(image_bytes)

# Send an image (local file path)
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# Send a file (with filename)
await matrix.Send.To("group", room_id).File("/path/to/document.pdf", filename="document.pdf")
```

### Handling message edits

```python
@message.on_message()
async def handle_edited_message(event):
    if event.get("platform") != "matrix":
        return

    if event.is_edited():
        original_id = event.get("matrix_original_event_id")
        # Handle the edited message...
```

### Listening for member changes

```python
@notice.on_notice()
async def handle_member_change(event):
    if event.get("platform") != "matrix":
        return

    detail_type = event.get("detail_type")

    if detail_type == "group_member_increase":
        user_id = event.get("user_id")
        nickname = event.get("user_nickname")
        print(f"User {nickname} ({user_id}) joined the room")

    elif detail_type == "group_member_decrease":
        user_id = event.get("user_id")
        operator_id = event.get("operator_id")
        print(f"User {user_id} was removed, operator: {operator_id}")
```
