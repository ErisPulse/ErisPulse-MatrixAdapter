# 更新日志

所有版本更新遵循 [语义化版本控制](https://semver.org/lang/zh-CN/) 规范。

---

## [4.7.0] - 2026-12-21

### 新增

- **`Send.Recall(message_id, reason="")` / `Send.Edit(message_id, text, content_type="text")`**：
  撤回走 `PUT /_matrix/client/v3/rooms/{roomId}/redact/{eventId}/{txnId}`（请求体可携带
  `reason`）；编辑按事件替换规范发送 `m.replace` 关系事件（`m.new_content` + 顶层
  `* ` 回退体，`content_type` 支持 `text`/`notice`/`emote`），加密房间经 nio 加密发送
  且 `m.relates_to` 置于明文层
- **`Api.delete_message(message_id, reason="")`**：可选撤回原因；`call_api("delete_message", ...)`
  路由到标准撤回动作（此前会落到无效 URL）
- **出站消息登记**：明文与 E2EE 发送成功（含位置拆分事件）后登记 `event_id → room_id`，
  `delete_message` / `Recall` / `Edit` 可作用于 bot 自身发出的消息；`Recall` / `Edit`
  优先使用 `To()` 房间，无法解析时回退登记表
- **平台扩展字段 `matrix_redaction_reason`**：`matrix_redaction` 通知携带
  `m.room.redaction` 的 `reason`（被撤回原事件的 `redacted_because` 同样带出）

### 修复

- **房间版本 11+ 撤回事件丢失**：`m.room.redaction` 的 `redacts` 兼容顶层（房间版本 1-10）
  与 `content.redacts`（房间版本 11+）；nio 路径下被校验为 `BadEvent` 而丢弃的 v11+ 撤回事件
  现原样透传
- **已被撤回的原事件**：同步返回的脱敏原事件（`unsigned.redacted_because`）转换为
  `matrix_redaction` 通知（`user_id` 为撤回人），不再按空内容消息处理；bot 自身发出后被
  他人撤回的消息同样上报
- **编辑事件按规范解析**：仅 `m.relates_to.rel_type == m.replace` 且携带 `m.new_content`
  的事件标记 `matrix_edit`；`message` / `alt_message` / `mention` 段取自 `m.new_content`，
  不再输出带 `* ` 前缀的回退正文

## [4.6.7] - 2026-12-11

### 新增

- 声明 `min_sdk_version = "2.7.1"`：ErisPulse 低于该版本时加载期报错并跳过本适配器。

## [4.6.6] - 2026/12/11

### 修复

- 异常路径不再静默吞掉：access_token 校验失败/异常改为 warning 留痕（含账户上下文），同步退出/关闭清理、nio 客户端关闭、device_id 读取、非 JSON 响应与 geo 坐标解析失败均 debug 留痕软降级，API 超时/失败响应行为不变；日志不输出可能含敏感信息的响应体。

## [4.6.5] - 2026/12/11

### 修复

- 同步循环不再因连续 5 次失败/异常或初始同步失败而永久停止：失败退避（5s 起、60s 封顶、±20% 抖动）达上限后冷却 300s 继续试探，初始同步失败同样退避重试（含重新登录），成功同步后计数清零。

## [4.6.4] - 2026/12/11

### 变更

- `upload_file` 经内容仓库上传并返回 `mxc://` content_uri 作为 `file_id`；`get_file` 经 `media/v3/download` 下载字节（mxc 非 HTTP，`type=url` 返回 `10004`）。分片动作仍返回 `10002`。

## [4.6.3] - 2026/12/11

### 变更

- `call_api` 对 `upload_file` / `get_file` 及分片传输动作返回 `retcode=10002`（适配器未实现标准文件资源登记；消息段媒体仍经内部 `/media/v3/upload` 上传，框架在 10002 时回退 `sdk.file` 本地后端）；Matrix API 真实失败仍透传 `34100` 并保留 `matrix_raw`。

## [4.6.2] - 2026/12/07

### 修复（邀请自动接受）

- **房间邀请无法自动接受**：matrix-nio 解析邀请房间成员事件时以 `pop` 取出
  `content`（`InviteMemberEvent.from_dict`），`source` 中不再含 `content`，
  适配器按 `content.membership == "invite"` 匹配恒为假——所有经 nio（E2EE）
  路径的邀请均不会自动加入。现转换时从事件属性回填 `content`
- `bot_id` 未取得（whoami 失败窗口）时邀请同样无法匹配：`state_key` 匹配在
  `bot_id` 为空时跳过（`rooms.invite` 中的房间本即本账户被邀请）
- **Element 私聊邀请**：邀请成员事件携带 `is_direct` 时，接受后写入运行时
  DM 房间表并回写本账户 `m.direct` account_data（此前新 DM 房间消息会被
  误判为群聊）
- 同步节拍快于入房完成时不再重复发起 join

---

## [4.6.0] - 2026/11/06

### 新增（OneBot12 协议映射对齐）

- **标准私聊发送路径**：`Send.To("user", "@user:server")` 现在自动反查 DM 房间表得到私聊房间；
  `!room:server` 房间 ID 直接使用；无法定位房间时返回标准错误 `retcode=10003`（此前用户 ID 被直接当
  房间 ID 使用，请求必然 404）
- **标准 API 动作补齐**：新增 `set_group_name`（PUT m.room.name）、`get_group_member_info`
  （GET m.room.member）；`get_friend_list` 明确返回 `retcode=10002`（Matrix 无好友概念）
- **位置消息双向支持**：接收侧从 geo URI 解析出 latitude/longitude（此前恒为 0.0）；发送侧支持标准
  `location` 段（转 m.location 事件，与文本共存时按序拆分为独立事件）
- 接收侧解析 `m.mentions`（Matrix v1.11+）为标准 `mention` 段，`@room` 映射 `user_id="all"`——
  模块的 `must_at_bot` / `has_mention` 判定现在对 Matrix 生效

### 修复

- **接收侧音频段名纠正**：`m.audio` 产出段名由非标准的 `voice` 改为 OB12 标准的 `audio`（发送侧不受影响）
- **API 响应 retcode 恒为 int**：Matrix 的 `errcode` 是字符串（如 `M_FORBIDDEN`），此前失败时被直接
  填入 retcode 违反 OneBot12 返回码规范；现恒降级为 `34000`，原始 errcode 保留在 `message` 与 `matrix_raw`
- 群组 API 动作参数名由 `room_id` 更正为规范的 `group_id`（`get_group_info` / `get_group_member_list` /
  `leave_group` 等；关键字调用请改用 `group_id=`）
- `get_group_member_list` 元素补齐 `user_name` / `user_displayname` 字段（此前仅有 `user_id`），
  并过滤已退出/被封禁成员；`get_user_info` / `get_self_info` 补 `user_displayname`
- matrix-nio 未安装时适配器导入崩溃（`NioSession` 类型注解在类定义期求值）——E2EE 缺失时
  应回退明文模式而非抛 NameError

### 兼容性说明

- 依赖接收 `voice` 段名的模块请改判 `audio`（标准段名，与 Telegram 等适配器一致）
- 以关键字调用群组 API（如 `get_group_info(room_id=...)`）请改为 `group_id=...`

---

## [4.3.0] - 2026/10/04

### 新增

- **端到端加密（E2EE）原生支持**（基于 matrix-nio[e2e] 0.26+ / vodozemac）
  - 加密房间消息接收自动解密（Megolm），发送自动加密（含 Megolm 会话分享）
  - 加密房间媒体上传/接收为端到端加密（`m.file.encrypted`），提供 `MatrixAdapter.decrypt_media()` 解密辅助
  - 设备密钥上传、一次性密钥补充、to-device 消息处理全自动
  - `device_id` 自动解析与持久化（登录响应 → `/whoami` → 本地 `store_path/device.json`），密码重登复用同一设备
  - 新增配置项：`encryption_enabled`（默认关闭）、`trust_all_devices`（默认自动信任）、`device_id`、`store_path`
  - 事件 Mixin 新增 `is_encrypted()`，媒体段新增 `matrix_encrypted_file`（JWK）与 `encrypted` 标记
  - E2EE 未启用或 matrix-nio 缺失时自动降级明文模式，存量部署零影响

### 变更

- 新增运行时依赖 `matrix-nio[e2e]>=0.26.0`（含 vodozemac 预编译 wheel，全平台含 Windows 无需编译 libolm）
- 补齐缺失的 LICENSE 文件与 `[build-system]` 构建配置

### 限制说明

- 不支持交叉签名与服务器端密钥备份；本地会话存储（`store_path`）删除后历史消息无法解密
- 交互式 SAS（emoji）验证暂未支持，计划后续版本提供

---

## [4.1.0] - 2026/07/08

### 修复

- 修复 `MatrixAccountConfig` 未声明 `bot_id` 字段导致启动报错的问题
  - `bot_id` 不再写入配置 dataclass，改为运行时从登录响应获取并存储于 `_account_runtime` 字典

### 变更

- 配置字段 metadata 迁移至新格式：`description` 支持 i18n，`webui` 键更名 `ui`
- 新增 `_schema_meta.group_labels` 分组显示名（Dashboard 分区标题）
- **全面国际化**：所有日志/错误消息通过 `i18n.t()` 输出，注册 zh-CN/en 双语翻译
