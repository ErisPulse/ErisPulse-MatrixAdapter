[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Matrix プラットフォーム特性ドキュメント

MatrixAdapter は [Matrix プロトコル](https://spec.matrix.org/) 上に構築され、Matrix プロトコルのすべてのコア機能モジュールを統合し、統一されたイベント処理とメッセージ操作インターフェースを提供します。

---

## ドキュメント情報

- 対応モジュールバージョン: 4.7.0
- メンテナー: ErisPulse
- 最終更新: 2026-12-21

## 基本情報

- プラットフォーム概要：Matrix はオープンな分散型通信プロトコルで、プライベートチャット・グループなどに対応
- アダプター名：MatrixAdapter
- マルチアカウント対応：複数の Matrix アカウントを同時設定可能
- 接続方式：Long Polling（Matrix Sync API `/sync` 経由）
- 認証方式：access_token ベース、または user_id + password ログインでトークン取得
- チェーン修飾対応：`.Reply()`、`.At()`、`.AtAll()` などのチェーン修飾メソッドに対応
- OneBot12 互換：OneBot12 形式メッセージの送信に対応

## 設定説明

MatrixAdapter はマルチアカウント設定に対応し、各アカウントは homeserver と認証情報を独立設定。

```toml
# config.toml
# アカウント 1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Matrix サーバーアドレス（必須）
access_token = "YOUR_ACCESS_TOKEN"          # アクセストークン（これまたは user_id+password のいずれか）
user_id = ""                                # Matrix ユーザー ID（例 @bot:matrix.org）
password = ""                               # Matrix ユーザーパスワード
auto_accept_invites = true                  # ルーム招待を自動承認するか（任意、デフォルト true）
enabled = true                              # 有効にするか（任意、デフォルト true）

# アカウント 2
[Matrix_Adapter.accounts.bot2]
homeserver = "https://matrix.example.com"
access_token = "ANOTHER_TOKEN"
enabled = true
```

> 旧設定互換：旧シングルアカウント `[Matrix_Adapter]` 設定（access_token を含む）が検出されると `accounts.default` に自動移行。

**設定項目説明（アカウントごと）：**
- `homeserver`：Matrix サーバーアドレス（必須）、デフォルト `https://matrix.org`
- `access_token`：アクセストークン、Matrix クライアントから取得可能。既にトークンがあれば直接記入
- `user_id`：Matrix ユーザー ID（例 `@bot:matrix.org`）、`password` と併用してログイン
- `password`：Matrix ユーザーパスワード、自動ログインで access_token を取得するために使用
- `auto_accept_invites`：ルーム招待を自動承認するか、デフォルト `true`
- `enabled`：このアカウントを有効にするか（任意、デフォルト true）
- `encryption_enabled`：エンドツーエンド暗号化を有効にするか、デフォルト `false`
- `trust_all_devices`：未検証デバイスを自動信頼するか（E2EE）、デフォルト `true`
- `device_id`：デバイス ID（E2EE、通常自動取得、記入不要）
- `store_path`：暗号セッション保存ディレクトリ（E2EE）、デフォルト `data/matrix/<アカウント名>`

**認証方式：**
- 方式 1（推奨）：`access_token` を直接提供
- 方式 2：`user_id` と `password` を提供；アダプターがログイン API を自動呼び出しトークン取得

## v5 パラダイム更新（4.2.0）

- **BaseConverter 継承**：コンバーター共通フィールドはフレームワークの build_base_event が構築
- **Api DSL**：get_self_info/get_user_info/get_group_info/get_group_list/get_group_member_list/leave_group/delete_message(redact) + メタアクション
- **メッセージイベントに message_id を補完**（event_id）；メッセージ登録表が delete_message を支える
- **spawn_background タスク帰属**：同期/ハートビートタスクは runtime.spawn_background を使用
- **フレームワーク軟依存**：実行時に ErisPulse>=2.7.1 を検出して通知；起動時にバージョンをログ出力
- Matrix にネイティブボタン能力はなく、標準 keyboard セグメントは優雅に無視（エラーなし）

## エンドツーエンド暗号化（4.3.0）

4.3.0 以降アダプターは暗号化ルームのエンドツーエンド暗号化をネイティブ対応（matrix-nio[e2e] / vodozemac ベース）：

```toml
[Matrix_Adapter.accounts.default]
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # 有効化（デフォルト false、既存デプロイは影響なし）
trust_all_devices = true        # 未検証デバイスを自動信頼（デフォルト；false は厳格モード）
```

- 暗号化ルームのメッセージ送受信は自動復号/暗号化、メディアはエンドツーエンド暗号化（`m.file.encrypted`）
- `device_id` は自動解決・永続化；セッションは `store_path` に保存（デフォルト `data/matrix/<アカウント名>`、**削除禁止**、さもなくば履歴メッセージを復号できない）
- イベント Mixin に `event.is_encrypted()` を追加；メディアセグメントは `matrix_encrypted_file`（JWK）を保持、`MatrixAdapter.decrypt_media()` で復号可能
- クロス署名とサーバー側キーバックアップは非対応；Python >= 3.10 が必要
- 未有効または matrix-nio 未インストール時は自動で平文モードに降格

詳細は下文の[エンドツーエンド暗号化（E2EE）](#エンドツーエンド暗号化e2ee)節と[アダプター README](https://github.com/ErisPulse/ErisPulse-MatrixAdapter)を参照。

## 撤回 / 編集（4.7.0）

撤回と編集は [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/) の redaction と event replacements 規範に厳密に従って実装されています：

- **撤回の送信**：`Send.Recall(message_id, reason="")` / `Api.delete_message(message_id, reason="")` は `PUT /_matrix/client/v3/rooms/{roomId}/redact/{eventId}/{txnId}` を呼び出し、リクエストボディに `reason` を任意で含められます（`m.room.redaction` イベント経由でルームメンバーに公開）。bot 自身が送信したメッセージと受信イベントの両方を `event_id → room_id` として登録し、`Send.Edit` / `Send.Recall` は `To()` で指定されたルームを優先し、解決できない場合は登録表にフォールバックします
- **編集の送信**：`Send.Edit(message_id, text, content_type="text")` は `m.room.message` 置換イベントを送信します：`m.relates_to.rel_type = m.replace` と完全な新内容の `m.new_content`、トップレベルは `* ` 接頭辞のフォールバックボディ；`content_type` は `text` / `notice` / `emote` に対応；暗号化ルームでは nio 経由で暗号化送信され、`m.relates_to` は平文層に置かれます
- **撤回の受信**：`m.room.redaction` はルームバージョン 1-10（トップレベル `redacts`）と 11+（`content.redacts`）の両方に対応；`content.reason` は `matrix_redaction_reason` として出力；nio パスでルームバージョン 11+ の撤回イベントが破棄されなくなりました
- **撤回済み原イベントの受信**：`unsigned.redacted_because` を持つ原イベントは `matrix_redaction` 通知に変換されます（`user_id` は撤回者）
- **編集の受信**：`m.relates_to.rel_type == m.replace` かつ `m.new_content` を持つイベントのみ `matrix_edit` として識別；`message` / `alt_message` / `mention` セグメントは `m.new_content` から取得し、`* ` 接頭辞のフォールバック本文は出力しません

## 標準化アラインメント

本節はアダプターが ErisPulse 標準化規範に整合する動作を説明します。規範詳細は SDK ドキュメント《API レスポンス規範》（`docs/zh-CN/standards/api-response.md`）と《送信メソッド規範》（`docs/zh-CN/standards/send-method-spec.md`）を参照。

### マルチアカウント受理（4.6.1 以降）

- 全イベントに `self.account_id`（送信元アカウント名）を注入；access_token ログインアカウントは `user_id` が空でもマルチアカウント受理とイベント回路由を正しく完了

### エラーコード正規化（4.6.x）

- **メディアアップロード/ダウンロード失敗とリクエストタイムアウトは 33001 に統一**（ネットワークエラー）
- **プラットフォーム API 失敗は 34100 に統一**（プラットフォームエラー）、Matrix errcode は `message` と `matrix_raw` フィールドに保持
- **撤回/編集コンテキスト欠落 10003**：`delete_message` / `Send.Recall` / `Send.Edit` はメッセージ帰属コンテキストが見つからないとパラメータエラーを返す

| retcode | 説明 |
|---------|------|
| 0 | 成功 |
| 10002 | 非対応アクション（例 get_friend_list、Matrix に友達概念なし；分割転送アクション未実装；`get_file` は `mxc://` リソース識別子のみ受付） |
| 10004 | 非対応の取得方式（mxc リソースに `get_file` で `url` / `path` を要求；mxc は HTTP アドレスではない） |
| 10003 | 送信ターゲット無効（Matrix ルームに解決できない）、撤回/編集コンテキスト欠落 |
| 33001 | ネットワークエラー（メディアアップロード/ダウンロード失敗、リクエストタイムアウト） |
| 34100 | プラットフォーム API 失敗（Matrix errcode は message と matrix_raw に保持） |

### Send 規範

- Send 全メソッドが `send_context` を読む：イベントチェーン内では現在のイベント送信元アカウントを自動使用；`Using()` 明示指定アカウントが優先
- HTML メソッド：`.Html(html, fallback)` はリッチテキストメッセージを送信；`HTML` は規範綴りエイリアス（`Html` は既存モジュール互換のため保留）
- `get_group_list` は各項目に `group_name` フィールドを補完（`get_group_info` と一致）

### 標準 Api アクション例

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")
result = await matrix.Api.get_self_info()            # /account/whoami
result = await matrix.Api.get_group_info(room_id)    # m.room.name
result = await matrix.Api.get_group_list()           # /joined_rooms（各項目に group_name を含む）
await matrix.Api.delete_message(event_id, reason="任意の理由")  # redact（登録表が room_id を補完）
```

`upload_file` は `/media/v3/upload` 経由でコンテンツリポジトリにアップロードし、`mxc://` content_uri を `file_id` として返す；
`get_file` は `/media/v3/download` 経由でバイトをダウンロード（`type=data` のみ；mxc は HTTP アドレスではなく、`type=url` は 10004 を返す）。
`upload_file_fragmented` / `get_file_fragmented`（段階メソッド含む）は `retcode=10002` を返す（コンテンツリポジトリに分割インターフェースなし）、
フレームワークは `sdk.file` ローカルバックエンドにフォールバック。

---

### 実装済みプラットフォーム能力

- **イベント**：メッセージ（m.room.message：テキスト/画像/ファイル/音声動画/返信/編集）、メンバー増減（m.room.member）、ルーム名変更などの状態イベント
- **セッション**：プライベート（DM ルーム自動発見）/ グループ（ルーム）；送信は Text/Image/File/Voice/Video/Markdown/Raw_ob12 対応
- **API**：whoami/profile/joined_rooms/ルーム状態/メンバーリスト/leave/redact（上方の Api DSL 参照）

---

## 対応メッセージ送信タイプ

すべての送信メソッドはチェーン構文で実装、例：
```python
from ErisPulse.Core import adapter
matrix = adapter.get("matrix")

await matrix.Send.To("group", room_id).Text("Hello World!")
```

対応送信タイプ：
- `.Text(text: str)`：プレーンテキストメッセージ送信。
- `.Image(file: bytes | str)`：画像メッセージ送信、ファイルパス・URL・MXC URI・バイナリデータ対応。
- `.Voice(file: bytes | str)`：音声メッセージ送信、ファイルパス・URL・MXC URI・バイナリデータ対応。
- `.Video(file: bytes | str)`：動画メッセージ送信、ファイルパス・URL・MXC URI・バイナリデータ対応。
- `.File(file: bytes | str, filename: str = "")`：ファイルメッセージ送信、ファイルパス・URL・MXC URI・バイナリデータ対応。
- `.Notice(text: str)`：通知メッセージ送信（Matrix の m.notice タイプ）。
- `.Html(html: str, fallback: str = "")`：HTML 形式メッセージ送信、リッチテキスト内容対応（`HTML` は規範綴りエイリアス）。
- `.MergeForward(nodes, title="チャット履歴まとめ")`：まとめ転送メッセージ送信（formatted_body blockquote 引用ブロック形態；ホワイトリストが details/インラインスタイルを剥離）。
- `.Recall(message_id: str, reason: str = "")`：メッセージ撤回（Matrix redact、撤回理由を任意で指定可能）。
- `.Edit(message_id: str, text: str, content_type: str = "text")`：送信済みメッセージ編集（Matrix `m.replace` イベント置換、`content_type` は `text`/`notice`/`emote` に対応）。
- `.Raw_ob12(message: List[Dict], **kwargs)`：OneBot12 形式メッセージ送信。

### チェーン修飾メソッド（組み合わせ可能）

チェーン修飾メソッドは `self` を返し、チェーン呼び出しに対応し、最終送信メソッドの前に呼ぶ必要がある：

- `.Reply(message_id: str)`：指定メッセージに返信（Matrix `m.in_reply_to` 関係経由）。
- `.At(user_id: str)`：指定ユーザーを @（Matrix `m.mentions` フィールドで実装）。
- `.AtAll()`：ルーム内全員を @（Matrix `@room` メンションで実装）。

### チェーン呼び出し例

```python
# 基本送信（"user" ターゲットはユーザー ID（@user:server、DM ルーム自動逆引き）またはルーム ID（!room:server）に対応）
await matrix.Send.To("user", "@alice:matrix.org").Text("こんにちは")

# メッセージに返信
await matrix.Send.To("group", room_id).Reply("$event_id").Text("返信メッセージ")

# @ユーザー
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("こんにちは")

# @全員
await matrix.Send.To("group", room_id).AtAll().Text("公告通知")

# 組み合わせ：返信 + @
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("複合メッセージ")

# HTML メッセージ送信
await matrix.Send.To("group", room_id).Html("<h1>タイトル</h1><p>内容</p>", fallback="タイトル\n内容")

# 通知メッセージ送信
await matrix.Send.To("group", room_id).Notice("システム通知")
```

### OneBot12 メッセージ対応

アダプターはクロスプラットフォームメッセージ互換のため OneBot12 形式メッセージの送信に対応：

```python
# OneBot12 形式メッセージ送信
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await matrix.Send.To("user", dm_room_id).Raw_ob12(ob12_msg)

# チェーン修飾と併用
ob12_msg = [{"type": "text", "data": {"text": "返信メッセージ"}}]
await matrix.Send.To("group", room_id).Reply("$event_id").Raw_ob12(ob12_msg)

# 複雑メッセージ
ob12_msg = [
    {"type": "text", "data": {"text": "この画像を見て："}},
    {"type": "image", "data": {"file": "https://example.com/image.png"}},
    {"type": "text", "data": {"text": "いいでしょ？"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)

# 位置メッセージ（標準 location セグメント → Matrix m.location；テキストと共存時は独立イベントに分割）
ob12_msg = [
    {"type": "text", "data": {"text": "ここにいるよ"}},
    {"type": "location", "data": {"latitude": 39.9, "longitude": 116.4, "title": "北京市"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)
```

## 送信メソッドの戻り値

すべての送信メソッドは Task オブジェクトを返し、直接 await で送信結果を取得可能。戻り値は ErisPulse アダプター標準化戻り値規範に準拠：

```python
{
    "status": "ok",           // 実行状態: "ok" または "failed"
    "retcode": 0,             // 戻りコード
    "data": {...},            // レスポンスデータ
    "message_id": "$event_id", // Matrix イベント ID
    "message": "",            // エラー情報
    "matrix_raw": {...}       // 生レスポンスデータ
}
```

エラーコード規範は上文の[標準化アラインメント](#標準化アラインメント)節を参照。

## プラットフォーム固有イベントタイプ

本プラットフォーム特性使用前に `platform=="matrix"` 検出が必要

### 主な相違点

1. **分散型アーキテクチャ**：Matrix は分散型通信プロトコル、ユーザー ID 形式は `@user:server.domain`、ルーム ID 形式は `!room_id:server.domain`
2. **ルーム概念**：Matrix はグループチャットとプライベートチャットを区別せず、すべての会話は「ルーム」。アダプターは DM（Direct Message）アカウントデータでプライベートルームを自動識別
3. **Long Polling 同期**：WebSocket ではなく `/sync` API でロングポーリングして新イベントを取得
4. **MXC URI**：メディアファイルは `mxc://server.domain/media_id` 形式で参照
5. **HTML リッチテキスト**：`formatted_body` 経由で HTML 形式メッセージ送信に対応
6. **絵文字リアクション**：メッセージレベルの絵文字リアクション（Reaction）に対応、従来の返信メッセージとは異なる
7. **メッセージ編集**：`m.replace` 関係経由で送信済みメッセージの編集に対応
8. **メッセージ撤回**：`m.room.redaction` 経由でメッセージの撤回/削除に対応

### 拡張フィールド

- すべての固有フィールドは `matrix_` 接頭辞で識別
- 生データは `matrix_raw` フィールドに保持
- `matrix_raw_type` は元 Matrix イベントタイプを識別（例 `m.room.message`、`m.room.member`）

### 特殊フィールド例

```python
# グループメッセージ
{
  "type": "message",
  "detail_type": "group",
  "user_id": "@user:matrix.org",
  "group_id": "!room_id:matrix.org",
  "matrix_room_id": "!room_id:matrix.org"
}

# プライベートメッセージ
{
  "type": "message",
  "detail_type": "private",
  "user_id": "@user:matrix.org",
  "matrix_room_id": "!dm_room_id:matrix.org"
}

# 絵文字リアクション
{
  "type": "notice",
  "detail_type": "matrix_reaction",
  "matrix_reaction_event_id": "$reacted_msg_id",
  "matrix_reaction_key": "👍"
}

# メッセージ撤回
{
  "type": "notice",
  "detail_type": "matrix_redaction",
  "matrix_redacted_event_id": "$deleted_msg_id",
  "matrix_redaction_reason": "spam"
}

# メッセージ編集
{
  "type": "message",
  "detail_type": "group",
  "matrix_edit": true,
  "matrix_original_event_id": "$original_event_id"
}

# スレッドメッセージ
{
  "type": "message",
  "detail_type": "group",
  "thread_id": "$thread_root_id"
}
```

### メッセージセグメントタイプ

Matrix メッセージは `msgtype` に応じて対応するセグメントに自動変換：

| msgtype | 変換タイプ | 説明 |
|---|---|---|
| m.text | `text` | テキストメッセージ |
| m.notice | `text` | 通知メッセージ |
| m.emote | `text` | 動作メッセージ |
| m.image | `image` | 画像メッセージ |
| m.audio | `audio` | 音声メッセージ（標準セグメント名は `audio`；`voice` は送信メソッド名でセグメント名ではない） |
| m.video | `video` | 動画メッセージ |
| m.file | `file` | ファイルメッセージ |
| m.location | `location` | 位置メッセージ（latitude/longitude は geo URI から解析） |

> メンション（mention）：メッセージ content 内の `m.mentions`（Matrix v1.11+ 規範）は標準 `mention` セグメントに変換——
> `m.mentions.user_ids` → `mention(user_id=...)`、`m.mentions.room` → `mention(user_id="all")`。

メッセージセグメント構造例：

```json
// テキストメッセージ（HTML 付き）
{
  "type": "text",
  "data": {
    "text": "プレーンテキスト内容",
    "html": "<b>HTMLコンテンツ</b>"
  }
}

// 画像メッセージ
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

// 位置メッセージ（latitude/longitude は geo URI から解析）
{
  "type": "location",
  "data": {
    "latitude": 39.9,
    "longitude": 116.4,
    "matrix_geo_uri": "geo:39.9,116.4",
    "text": "北京市"
  }
}
```

### Event Mixin メソッド

MatrixAdapter は以下のイベントミックスインメソッドを登録し、イベント処理内で直接呼び出し可能：

| メソッド | 戻り値型 | 説明 |
|------|----------|------|
| `get_room_id()` | `str` | ルーム ID 取得 |
| `get_matrix_event_type()` | `str` | 元 Matrix イベントタイプ取得 |
| `get_matrix_sender()` | `str` | 元送信者 ID 取得 |
| `get_reaction_key()` | `str` | リアクション絵文字取得 |
| `is_edited()` | `bool` | メッセージが編集メッセージか判定 |
| `is_notice()` | `bool` | メッセージが m.notice タイプか判定 |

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

## Sync API 接続

### 同期フロー

1. access_token または user_id + password で認証
2. `/_matrix/client/v3/account/whoami` を呼び bot_user_id 取得
3. connect メタイベントを発出
4. 初期同期（`/_matrix/client/v3/sync?timeout=0`）を実行し `next_batch` トークン取得
5. DM ルームを発見（`/_matrix/client/v3/user/{user_id}/account_data/m.direct`）
6. Long Polling 同期ループを開始（`/_matrix/client/v3/sync?since={next_batch}&timeout=30000`）
7. 各同期が返す新イベントを処理し変換・発出

### ハートビート機構

- アダプターは 30 秒ごとに `heartbeat` メタイベントを発出
- 接続成功時に `connect` メタイベントを発出
- 終了時に `disconnect` メタイベントを発出

### ルーム招待

- ルーム招待（`invite` 状態のルーム）受信時、`auto_accept_invites` が `true`（デフォルト）ならアダプターが自動でルームに参加
- ルーム参加は `/_matrix/client/v3/join/{room_id}` インターフェースを呼び出し

## エンドツーエンド暗号化（E2EE）

アダプターは 4.3.0 以降暗号化ルームのエンドツーエンド暗号化をネイティブ対応（matrix-nio[e2e] / vodozemac ベース）、`encryption_enabled = true` で有効化。

### 動作機構

- **同期**：有効化後同期は nio E2EE セッション経由、デバイスキーアップロード・ワンタイムキー補充・to-device メッセージ（Olm/Megolm セッションキー分配）をすべて自動処理；timeline 内の `m.room.encrypted` イベントは平文イベントに自動復号してから統一変換
- **送信**：ターゲットルームが暗号化ルームなら Megolm セッションを自動共有しペイロードを暗号化；復号失敗イベントは警告をログしてスキップ
- **メディア**：暗号化ルームのメディアアップロードはエンドツーエンド暗号化（`m.file.encrypted`）；受信側メディアセグメントは `matrix_encrypted_file`（JWK、url/key/iv/hashes 含む）を保持、暗文ダウンロード後 `MatrixAdapter.decrypt_media(ciphertext, key, iv, sha256)` で復号可能
- **デバイス**：`device_id` は自動解決（ログイン応答 → `/whoami` → ローカル永続化）、パスワード再ログインは同一デバイスを再利用；`trust_all_devices = true`（デフォルト）は未検証デバイスを自動信頼（bot シナリオの慣例）、`false` は厳格モード
- **降格**：E2EE 未有効または matrix-nio 未インストール時は平文 REST パスに自動フォールバック、動作は旧版と完全一致

### モジュール側インターフェース

- イベント Mixin：`event.is_encrypted()` でメッセージが暗号化ルーム由来か判定
- メディアセグメントマーク：`encrypted: true` と `matrix_encrypted_file`（JWK）
- 復号ヘルパー：`MatrixAdapter.decrypt_media(file_bytes, key, iv, hash_value) -> bytes`

### 既知の制限

- クロス署名（cross-signing）とサーバー側キーバックアップ（room key backup）は非対応
- ローカルセッション保存ディレクトリ（`store_path`、デフォルト `data/matrix/<アカウント名>`）削除後は履歴メッセージを復号できない
- 対話型 SAS（emoji）検証は未対応、後続バージョンで提供予定

## 使用例

### グループメッセージ処理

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

### 絵文字リアクション処理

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
        # 絵文字リアクションを処理...
```

### メディアメッセージ送信

```python
# 画像送信（URL）
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# 画像送信（MXC URI）
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# 画像送信（バイナリデータ）
with open("image.png", "rb") as f:
    image_bytes = f.read()
await matrix.Send.To("group", room_id).Image(image_bytes)

# 画像送信（ローカルファイルパス）
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# ファイル送信（ファイル名付き）
await matrix.Send.To("group", room_id).File("/path/to/document.pdf", filename="ドキュメント.pdf")
```

### メッセージ編集処理

```python
@message.on_message()
async def handle_edited_message(event):
    if event.get("platform") != "matrix":
        return

    if event.is_edited():
        original_id = event.get("matrix_original_event_id")
        # 編集メッセージを処理...
```

### メンバー変更リスニング

```python
@notice.on_notice()
async def handle_member_change(event):
    if event.get("platform") != "matrix":
        return

    detail_type = event.get("detail_type")

    if detail_type == "group_member_increase":
        user_id = event.get("user_id")
        nickname = event.get("user_nickname")
        print(f"ユーザー {nickname} ({user_id}) がルームに参加")

    elif detail_type == "group_member_decrease":
        user_id = event.get("user_id")
        operator_id = event.get("operator_id")
        print(f"ユーザー {user_id} が削除、操作者: {operator_id}")
```
