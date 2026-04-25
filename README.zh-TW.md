[English](README.md) | [簡體中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-MatrixAdapter" />

# ErisPulse-MatrixAdapter

**ErisPulse Matrix 適配器 — 去中心化協議，Long Polling 同步**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---


## 簡介
MatrixAdapter 是基於 [ErisPulse](https://github.com/ErisPulse/ErisPulse/) 架構的 Matrix 協議適配器，通過 Long Polling Sync API 接收事件，整合了私聊、群組等多種場景的功能模塊，提供統一的事件處理和訊息操作接口。

## 使用示例

### OneBot12標準事件類型

MatrixAdapter 適配器完全相容 OneBot12 標準事件格式，並提供了一些擴展欄位：

| 事件類型 | detail_type | 說明 |
|----------|-------------|------|
| 訊息事件（私聊） | private | DM房間中用戶發送的訊息 |
| 訊息事件（群組） | group | 群組房間中用戶發送的訊息 |
| 群成員增加 | group_member_increase | 用戶加入房間 |
| 群成員減少 | group_member_decrease | 用戶離開/被封禁 |
| 成員訊息更新 | matrix_member_update | 房間成員訊息變更 |
| Matrix表情回應 | matrix_reaction | 訊息表情回應 |
| Matrix訊息撤回 | matrix_redaction | 訊息被撤回/刪除 |
| Matrix房間名稱變更 | matrix_name | 房間名稱變更 |
| Matrix房間話題變更 | matrix_topic | 房間話題變更 |
| Matrix房間頭像變更 | matrix_avatar | 房間頭像變更 |
| Matrix權限等級變更 | matrix_power_levels | 房間權限變更 |

---

## 訊息發送示例

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")

# 發送文字訊息
await matrix.Send.To("group", room_id).Text("Hello World!")

# 發送帶@的訊息
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("你好")

# 發送帶@所有人的訊息
await matrix.Send.To("group", room_id).AtAll().Text("公告通知")

# 發送回覆訊息
await matrix.Send.To("group", room_id).Reply("$event_id").Text("回覆內容")

# 發送圖片（URL）
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# 發送圖片（MXC URI）
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# 發送圖片（二進位資料）
with open("image.png", "rb") as f:
    image_data = f.read()
await matrix.Send.To("group", room_id).Image(image_data)

# 發送圖片（本地文件路徑）
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# 發送通知訊息（m.notice）
await matrix.Send.To("group", room_id).Notice("系統通知")

# 發送HTML格式訊息
await matrix.Send.To("group", room_id).Html("<b>加粗</b> <i>斜體</i>", fallback="加粗 斜體")

# 發送文件（帶文件名）
await matrix.Send.To("group", room_id).File("/path/to/file.pdf", filename="文件.pdf")

# 組合使用：回覆 + @
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("複合訊息")

# 使用 Raw_ob12 發送 OneBot12 格式訊息
message = [
    {"type": "text", "data": {"text": "第一行"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
    {"type": "text", "data": {"text": "第二行"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(message)
```

---

### 配置說明

首次運行會自動生成預設配置。MatrixAdapter 支持多帳戶配置。

```toml
# config.toml
# 帳戶1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Matrix伺服器地址（必填）
access_token = "YOUR_ACCESS_TOKEN"          # 訪問令牌（與 user_id+password 二選一）
user_id = ""                                # Matrix用戶ID（如 @bot:matrix.org）
password = ""                               # Matrix用戶密碼
auto_accept_invites = true                  # 是否自動接受房間邀請（可選，預設為true）
enabled = true                              # 是否啟用（可選，預設為true）

# 帳戶2
[Matrix_Adapter.accounts.bot2]
homeserver = "https://matrix.example.com"
access_token = "ANOTHER_TOKEN"
enabled = true
```

> 相容舊配置：若檢測到舊的單帳戶 `[Matrix_Adapter]` 配置（含 access_token），會自動遷移為 `accounts.default`。

**配置項說明（每個帳戶）：**
- `homeserver`：Matrix伺服器地址（必填），預設為 `https://matrix.org`
- `access_token`：訪問令牌，可從Matrix客戶端（如 Element）的設置中獲取
- `user_id`：Matrix用戶ID（如 `@bot:matrix.org`），與 `password` 配合使用
- `password`：Matrix用戶密碼，用於自動登錄獲取 access_token
- `auto_accept_invites`：是否自動接受房間邀請，預設為 `true`
- `enabled`：是否啟用該帳戶（可選，預設為true）

**認證方式：**
- 方式一（推薦）：直接提供 `access_token`
- 方式二：提供 `user_id` 和 `password`，適配器會自動調用登錄接口獲取 token

---

## 端到端加密（E2EE）

適配器原生支持加密房間的端到端加密（基於 [matrix-nio](https://github.com/matrix-nio/matrix-nio)，底層使用 [vodozemac](https://pypi.org/project/vodozemac/)）：加密房間的訊息與媒體在接收時自動解密、發送時自動加密，模塊無需任何改動。

```toml
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # 啟用端到端加密（預設 false）
trust_all_devices = true        # 自動信任未驗證設備（預設 true）
# device_id = "XXXXXXXXXX"      # 可選：僅在伺服器不返回時手動指定
# store_path = "data/matrix/default"  # 可選：加密會話儲存目錄
```

**加密相關配置（每個帳戶）：**
- `encryption_enabled`：啟用端到端加密，預設 `false`（存量明文部署不受影響）
- `trust_all_devices`：自動信任未驗證設備，預設 `true`（bot 場景慣例）；設為 `false` 進入嚴格模式——未驗證設備將無法解密新訊息
- `device_id`：設備 ID，多數情況自動獲取（登錄響應 → `/whoami` → 本地持久化），僅伺服器不返回時需手動指定
- `store_path`：加密會話儲存目錄，預設 `data/matrix/<帳戶名>`

**工作原理：**
- 登錄時解析並持久化 `device_id`（`store_path/device.json`），密碼重登會復用同一設備，避免設備堆積
- 同步走 E2EE 會話：設備密鑰上傳、一次性密鑰補充、to-device 訊息、Megolm 解密全部自動完成
- 向加密房間發送訊息時自動分享 Megolm 會話並加密載荷；加密房間的媒體上傳為端到端加密（`m.file.encrypted`）
- 模塊可通過 `event.is_encrypted()` 判斷訊息是否來自加密房間；加密媒體段攜帶 `matrix_encrypted_file`（JWK），可配合 `MatrixAdapter.decrypt_media(bytes, key, iv, sha256)` 解密密文

**注意事項：**
1. 需要 Python >= 3.10 與 `matrix-nio[e2e] >= 0.26`（已作為依賴自動安裝）
2. 不支持交叉籤名與伺服器端密鑰備份；本地會話目錄（`store_path`）刪除後歷史訊息將無法解密，請勿刪除
3. 交互式 SAS（emoji）驗證計劃在後續版本提供，當前預設信任策略為"自動信任所有設備"
4. 解密失敗的事件會被跳過並記錄警告日誌

---

## Matrix平台特有功能

請參考 [Matrix平台特性文件](platform-features.md) 了解Matrix平台的特有功能，包括去中心化架構、房間概念、Long Polling同步、MXC URI、HTML富文字、表情回應、訊息編輯、擴展欄位說明等內容。

詳細的事件轉換對照請參考 [轉換對照文件](CoverToOnebot12.md)。

## 事件監聽示例

### 使用 Event 模塊（推薦）

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_message(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "private":
            # 處理私聊訊息
            pass
        elif detail_type == "group":
            # 處理群組訊息
            pass

@notice.on_notice()
async def handle_notice(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "matrix_reaction":
            # 處理表情回應
            reaction_key = event.get("matrix_reaction_key", "")
        elif detail_type == "matrix_redaction":
            # 處理訊息撤回
            redacted_id = event.get("matrix_redacted_event_id", "")
        elif detail_type == "group_member_increase":
            # 處理成員加入
            user_id = event.get("user_id", "")
```

### 使用 OneBot12 標準事件

```python
@sdk.adapter.on("message")
async def handle_message(event):
    if event["platform"] == "matrix":
        bot_id = event["self"]["user_id"]
        print(f"訊息來自Bot: {bot_id}")

@sdk.adapter.on("notice")
async def handle_notice(event):
    if event["platform"] == "matrix":
        # 處理Matrix通知事件
        pass
```

### 使用 Event Mixin 方法

```python
@message.on_message()
async def handle_message(event):
    if event.get("platform") != "matrix":
        return

    room_id = event.get_room_id()           # 獲取房間ID
    event_type = event.get_matrix_event_type()  # 獲取原始Matrix事件類型
    sender = event.get_matrix_sender()      # 獲取發送者ID
    is_edited = event.is_edited()           # 是否為編輯訊息
    is_notice = event.is_notice()           # 是否為 m.notice 類型
    is_encrypted = event.is_encrypted()     # 是否來自端到端加密房間
```

## 注意事項：

1. Matrix 是去中心化協議，用戶ID格式為 `@user:server.domain`，房間ID格式為 `!room_id:server.domain`
2. Matrix 不區分群聊和私聊，所有會話都是"房間"。適配器通過 DM 帳戶資料自動識別私聊
3. 適配器使用 Long Polling（`/sync` API）獲取事件，而非 WebSocket
4. 媒體文件通過 `mxc://` URI 引用，適配器支持自動上傳和下載
5. 支持自動接受房間邀請（可通過 `auto_accept_invites` 配置關閉）
6. 啟用端到端加密後，請勿刪除 `store_path` 目錄（詳見「端到端加密」章節）

---

### 參考連結

- [ErisPulse 主庫](https://github.com/ErisPulse/ErisPulse/)
- [Matrix 協議規範](https://spec.matrix.org/)
- [Matrix Client-Server API](https://spec.matrix.org/v1.11/client-server-api/)
- [模塊開發指南](https://www.erisdev.com/#docs/developer-guide/README.md)
