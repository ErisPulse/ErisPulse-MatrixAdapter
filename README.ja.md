[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-MatrixAdapter" />

# ErisPulse-MatrixAdapter

**ErisPulse Matrix アダプター — Long Polling 同期による分散型チャット**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

[ErisPulse](https://github.com/ErisPulse/ErisPulse/) フレームワーク上に構築された Matrix プロトコルアダプター。Long Polling Sync API でイベントを受信し、プライベートチャットやグループなど複数シナリオのモジュールを統合、イベント処理とメッセージ操作の統一インターフェースを提供します。

## 使用例

### OneBot12 標準イベントタイプ

MatrixAdapter は OneBot12 標準イベント形式に完全互換で、いくつかの拡張フィールドを持ちます：

| イベントタイプ | detail_type | 説明 |
|------------|-------------|-------------|
| メッセージ（プライベート） | private | DM ルームでユーザーが送信したメッセージ |
| メッセージ（グループ） | group | グループルームでユーザーが送信したメッセージ |
| グループメンバー増加 | group_member_increase | ユーザーがルームに参加 |
| グループメンバー減少 | group_member_decrease | ユーザーが退出または BAN |
| メンバー情報更新 | matrix_member_update | ルームメンバー情報が変更 |
| Matrix リアクション | matrix_reaction | メッセージへのリアクション |
| Matrix 削除 | matrix_redaction | メッセージが編集削除/削除された |
| Matrix ルーム名変更 | matrix_name | ルーム名が変更 |
| Matrix ルームトピック変更 | matrix_topic | ルームトピックが変更 |
| Matrix ルームアバター変更 | matrix_avatar | ルームアバターが変更 |
| Matrix 権限レベル変更 | matrix_power_levels | ルーム権限が変更 |

---

## メッセージ送信

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")

# テキストメッセージ送信
await matrix.Send.To("group", room_id).Text("Hello World!")

# @メンション付きメッセージ送信
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("Hello")

# 全員にメンションするメッセージ送信
await matrix.Send.To("group", room_id).AtAll().Text("公告")

# 返信メッセージ送信
await matrix.Send.To("group", room_id).Reply("$event_id").Text("返信内容")

# 画像送信（URL）
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# 画像送信（MXC URI）
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# 画像送信（バイナリデータ）
with open("image.png", "rb") as f:
    image_data = f.read()
await matrix.Send.To("group", room_id).Image(image_data)

# 画像送信（ローカルファイルパス）
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# notice メッセージ送信（m.notice）
await matrix.Send.To("group", room_id).Notice("システム通知")

# HTML 形式メッセージ送信
await matrix.Send.To("group", room_id).Html("<b>bold</b> <i>italic</i>", fallback="太字 斜体")

# ファイル送信（ファイル名付き）
await matrix.Send.To("group", room_id).File("/path/to/file.pdf", filename="document.pdf")

# 組み合わせ使用：返信 + メンション
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("組み合わせメッセージ")

# Raw_ob12 で OneBot12 形式メッセージを送信
message = [
    {"type": "text", "data": {"text": "1 行目"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
    {"type": "text", "data": {"text": "2 行目"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(message)
```

---

## 設定

初回実行時にデフォルト設定が自動生成されます。MatrixAdapter はマルチアカウント設定に対応。

```toml
# config.toml
# アカウント 1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Matrix サーバーアドレス（必須）
access_token = "YOUR_ACCESS_TOKEN"          # アクセストークン（access_token または user_id+password のいずれか）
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

> 後方互換：旧シングルアカウント `[Matrix_Adapter]` 設定（access_token を含む）が検出されると `accounts.default` に自動移行されます。

**設定フィールド（アカウントごと）：**
- `homeserver`：Matrix サーバーアドレス（必須）、デフォルト `https://matrix.org`
- `access_token`：アクセストークン、Matrix クライアント（例 Element）の設定から取得可能
- `user_id`：Matrix ユーザー ID（例 `@bot:matrix.org`）、`password` と併用
- `password`：Matrix ユーザーパスワード、自動ログインで access_token を取得するために使用
- `auto_accept_invites`：ルーム招待を自動承認するか、デフォルト `true`
- `enabled`：このアカウントを有効にするか（任意、デフォルト true）

**認証方式：**
- 方式 1（推奨）：`access_token` を直接提供
- 方式 2：`user_id` と `password` を提供；アダプターがログイン API を呼んでトークンを自動取得

---

## エンドツーエンド暗号化（E2EE）

アダプターは暗号化ルームのエンドツーエンド暗号化をネイティブ対応（[matrix-nio](https://github.com/matrix-nio/matrix-nio) ベース、[vodozemac](https://pypi.org/project/vodozemac/) 駆動）：暗号化ルームのメッセージとメディアは受信時自動復号・送信時自動暗号化——モジュール側の変更は不要。

```toml
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # E2EE を有効化（デフォルト false）
trust_all_devices = true        # 未検証デバイスを自動信頼（デフォルト true）
# device_id = "XXXXXXXXXX"      # 任意：サーバーが報告しない場合のみ手動指定
# store_path = "data/matrix/default"  # 任意：暗号セッション保存ディレクトリ
```

**暗号化フィールド（アカウントごと）：**
- `encryption_enabled`：E2EE を有効化、デフォルト `false`（既存の平文デプロイは影響なし）
- `trust_all_devices`：未検証デバイスを自動信頼、デフォルト `true`（ボットの一般的プラクティス）。`false` で厳格モード——未検証デバイスは新メッセージのルームキーを受け取らない
- `device_id`：デバイス ID、大多数の場合自動解決（ログイン応答 → `/whoami` → 永続化）。報告しないサーバーでのみ手動指定が必要
- `store_path`：暗号セッション保存ディレクトリ、デフォルト `data/matrix/<account_name>`

**動作原理：**
- `device_id` はログイン時に解決され永続化（`store_path/device.json`）；パスワード再ログインは同一デバイスを再利用しデバイス堆積を回避
- Sync は E2EE セッション経由で実行：デバイスキーアップロード、ワンタイムキー補充、to-device メッセージと Megolm 復号を自動処理
- 暗号化ルームへの送信は Megolm セッションを自動共有しペイロードを暗号化；暗号化ルームのメディアアップロードはエンドツーエンド暗号化（`m.file.encrypted`）
- モジュールは `event.is_encrypted()` でメッセージが暗号化ルーム由来か確認可能；暗号化メディアセグメントは `matrix_encrypted_file`（JWK）を保持し、暗文は `MatrixAdapter.decrypt_media(bytes, key, iv, sha256)` で復号可能

**重要な注意：**
1. Python >= 3.10 と `matrix-nio[e2e] >= 0.26` が必要（依存として自動インストール）
2. クロス署名とサーバー側キーバックアップは非対応；ローカル保存ディレクトリ（`store_path`）を削除すると履歴メッセージを復号できない——削除しないこと
3. 対話型 SAS（絵文字）検証は将来のリリースで予定；現在の信頼モデルはデフォルト「全デバイスを信頼」
4. 復号に失敗したイベントは警告をログしてスキップ

---

## Matrix 固有機能

プラットフォーム固有能力（分散型アーキテクチャ、ルーム概念、Long Polling 同期、MXC URI、HTML リッチテキスト、リアクション、メッセージ編集、拡張フィールド説明など）は [Matrix プラットフォーム特性ドキュメント](platform-features.md) を参照。

詳細なイベント変換対照は [変換対照ドキュメント](CoverToOnebot12.md) を参照。

## イベントリスニング例

### Event モジュール使用（推奨）

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_message(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "private":
            # プライベートメッセージ処理
            pass
        elif detail_type == "group":
            # グループメッセージ処理
            pass

@notice.on_notice()
async def handle_notice(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "matrix_reaction":
            # リアクション処理
            reaction_key = event.get("matrix_reaction_key", "")
        elif detail_type == "matrix_redaction":
            # メッセージ削除処理
            redacted_id = event.get("matrix_redacted_event_id", "")
        elif detail_type == "group_member_increase":
            # メンバー参加処理
            user_id = event.get("user_id", "")
```

### OneBot12 標準イベント使用

```python
@sdk.adapter.on("message")
async def handle_message(event):
    if event["platform"] == "matrix":
        bot_id = event["self"]["user_id"]
        print(f"メッセージ送信元 Bot: {bot_id}")

@sdk.adapter.on("notice")
async def handle_notice(event):
    if event["platform"] == "matrix":
        # Matrix notice イベント処理
        pass
```

### Event Mixin メソッド使用

```python
@message.on_message()
async def handle_message(event):
    if event.get("platform") != "matrix":
        return

    room_id = event.get_room_id()               # ルーム ID 取得
    event_type = event.get_matrix_event_type()  # 生 Matrix イベントタイプ取得
    sender = event.get_matrix_sender()          # 送信者 ID 取得
    is_edited = event.is_edited()               # メッセージが編集か
    is_notice = event.is_notice()               # m.notice タイプか
    is_encrypted = event.is_encrypted()         # E2EE ルーム由来か
```

## 注意事項

1. `startup()` 呼び出し前にすべてのハンドラーを登録してください。
2. Matrix は分散型プロトコル。ユーザー ID は `@user:server.domain` 形式、ルーム ID は `!room_id:server.domain` 形式。
3. Matrix はグループチャットとプライベートチャットを区別しない——すべての会話は「ルーム」。アダプターは DM アカウントデータでプライベートチャットを自動識別。
4. アダプターは WebSocket ではなく Long Polling（`/sync` API）でイベントを受信。
5. メディアファイルは `mxc://` URI で参照；アダプターは自動アップロード・ダウンロードに対応。
6. プログラム終了時 `shutdown()` を呼びリソース解放を確実に。
7. ルーム招待の自動承認に対応（`auto_accept_invites` 設定で無効化可能）。
8. HTML 形式メッセージは `.Html()` メソッドで対応。
9. メッセージ返信（`.Reply()`）とユーザーメンション（`.At()`、`.AtAll()`）に対応。
10. エンドツーエンド暗号化有効時は `store_path` ディレクトリを削除しないこと（「エンドツーエンド暗号化」節参照）。

---

## 参考リンク

- [ErisPulse メインリポジトリ](https://github.com/ErisPulse/ErisPulse/)
- [Matrix プロトコル仕様](https://spec.matrix.org/)
- [Matrix Client-Server API](https://spec.matrix.org/v1.11/client-server-api/)
- [モジュール開発ガイド](https://www.erisdev.com/#docs/developer-guide/README.md)
