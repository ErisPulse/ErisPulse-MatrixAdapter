[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Возможности платформы Matrix

MatrixAdapter построен на [протоколе Matrix](https://spec.matrix.org/), объединяет все основные функциональные модули протокола Matrix и предоставляет единые интерфейсы обработки событий и операций с сообщениями.

---

## Информация о документе

- Версия модуля: 4.7.0
- Сопровождающий: ErisPulse
- Обновлено: 2026-12-21

## Общие сведения

- Платформа: Matrix — открытый децентрализованный протокол связи, поддерживающий личные чаты, группы и другое
- Имя адаптера: MatrixAdapter
- Несколько аккаунтов: можно одновременно настроить несколько аккаунтов Matrix
- Подключение: Long Polling (через Matrix Sync API `/sync`)
- Аутентификация: на основе access_token или входа user_id + password для получения токена
- Цепочечные модификаторы: поддерживает `.Reply()`, `.At()`, `.AtAll()` и другие цепочечные методы
- Совместимость с OneBot12: поддержка отправки сообщений формата OneBot12

## Конфигурация

MatrixAdapter поддерживает мультиаккаунтную конфигурацию; каждый аккаунт независимо настраивает homeserver и данные аутентификации.

```toml
# config.toml
# Аккаунт 1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Адрес сервера Matrix (обязательно)
access_token = "YOUR_ACCESS_TOKEN"          # Токен доступа (либо это, либо user_id+password)
user_id = ""                                # ID пользователя Matrix (например @bot:matrix.org)
password = ""                               # Пароль пользователя Matrix
auto_accept_invites = true                  # Автопринятие приглашений в комнаты (необязательно, по умолчанию true)
enabled = true                              # Включён ли (необязательно, по умолчанию true)

# Аккаунт 2
[Matrix_Adapter.accounts.bot2]
homeserver = "https://matrix.example.com"
access_token = "ANOTHER_TOKEN"
enabled = true
```

> Совместимость со старым: при обнаружении старой одноаккаунтной конфигурации `[Matrix_Adapter]` (с access_token) она автоматически мигрирует в `accounts.default`.

**Поля конфигурации (на аккаунт):**
- `homeserver`: адрес сервера Matrix (обязательно), по умолчанию `https://matrix.org`
- `access_token`: токен доступа, можно получить из клиента Matrix. Если токен уже есть, просто впишите его
- `user_id`: ID пользователя Matrix (например `@bot:matrix.org`), используется вместе с `password` для входа
- `password`: пароль пользователя Matrix, для автовхода для получения access_token
- `auto_accept_invites`: автопринятие приглашений в комнаты, по умолчанию `true`
- `enabled`: включён ли этот аккаунт (необязательно, по умолчанию true)
- `encryption_enabled`: включать ли сквозное шифрование, по умолчанию `false`
- `trust_all_devices`: автодоверие непроверенным устройствам (E2EE), по умолчанию `true`
- `device_id`: ID устройства (E2EE, обычно разрешается автоматически, заполнять не нужно)
- `store_path`: каталог хранения криптосессий (E2EE), по умолчанию `data/matrix/<имя_аккаунта>`

**Способы аутентификации:**
- Способ 1 (рекомендуется): предоставить `access_token` напрямую
- Способ 2: предоставить `user_id` и `password`; адаптер автоматически вызовет API входа для получения токена

## Обновления парадигмы v5 (4.2.0)

- **Наследование BaseConverter**: общие поля конвертера строятся фреймворковым build_base_event
- **Api DSL**: get_self_info/get_user_info/get_group_info/get_group_list/get_group_member_list/leave_group/delete_message(redact) + мета-действия
- **События сообщений дополняются message_id** (event_id); реестр сообщений поддерживает delete_message
- **Принадлежность задач spawn_background**: задачи синхронизации/сердцебиения теперь используют runtime.spawn_background
- **Мягкая зависимость от фреймворка**: runtime проверяет ErisPulse>=2.7.1 и подсказывает; версия логируется при запуске
- В Matrix нет нативных кнопок; стандартный сегмент keyboard изящно игнорируется (без ошибки)

## Сквозное шифрование (4.3.0)

С 4.3.0 адаптер нативно поддерживает сквозное шифрование зашифрованных комнат (на базе matrix-nio[e2e] / vodozemac):

```toml
[Matrix_Adapter.accounts.default]
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # Включить (по умолчанию false, существующие развёртывания не затронуты)
trust_all_devices = true        # Автодоверие непроверенным устройствам (по умолчанию; false — строгий режим)
```

- Сообщения в зашифрованных комнатах автоматически расшифровываются/шифруются при получении/отправке; медиа шифруется сквозным образом (`m.file.encrypted`)
- `device_id` автоматически разрешается и сохраняется; сессии хранятся в `store_path` (по умолчанию `data/matrix/<имя_аккаунта>`, **не удаляйте**, иначе исторические сообщения нельзя расшифровать)
- Mixin событий добавляет `event.is_encrypted()`; медиа-сегменты несут `matrix_encrypted_file` (JWK), расшифровываемый через `MatrixAdapter.decrypt_media()`
- Кросс-подпись и серверное резервирование ключей не поддерживаются; требуется Python >= 3.10
- Если не включено или matrix-nio не установлен, автоматически понижается до plaintext-режима

Подробности см. в разделе [Сквозное шифрование (E2EE)](#сквозное-шифрование-e2ee) ниже и в [README адаптера](https://github.com/ErisPulse/ErisPulse-MatrixAdapter).

## Отзыв / редактирование (4.7.0)

Отзыв и редактирование реализованы строго по спецификациям redaction и event replacements [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/):

- **Отправка отзыва**: `Send.Recall(message_id, reason="")` / `Api.delete_message(message_id, reason="")` вызывает `PUT /_matrix/client/v3/rooms/{roomId}/redact/{eventId}/{txnId}`; в теле запроса можно передать `reason` (виден участникам комнаты через событие `m.room.redaction`). Сообщения, отправленные самим ботом, и полученные события регистрируются как `event_id → room_id`; `Send.Edit` / `Send.Recall` предпочитают комнату, указанную в `To()`, и при невозможности её определить возвращаются к реестру
- **Отправка редактирования**: `Send.Edit(message_id, text, content_type="text")` отправляет событие замены `m.room.message`: `m.relates_to.rel_type = m.replace` и полное новое содержимое в `m.new_content`, а на верхнем уровне — резервное тело с префиксом `* `; `content_type` поддерживает `text` / `notice` / `emote`; в зашифрованных комнатах отправка идёт через nio с размещением `m.relates_to` в открытом слое
- **Получение отзыва**: `m.room.redaction` поддерживает версии комнат 1-10 (верхнеуровневое `redacts`) и 11+ (`content.redacts`); `content.reason` выводится как `matrix_redaction_reason`; события отзыва версий комнат 11+ больше не отбрасываются на пути nio
- **Получение уже отозванных событий**: исходные события с `unsigned.redacted_because` преобразуются в уведомления `matrix_redaction` (`user_id` — автор отзыва)
- **Получение редактирования**: помечаются `matrix_edit` только события с `m.relates_to.rel_type == m.replace` и `m.new_content`; сегменты `message` / `alt_message` / `mention` берутся из `m.new_content`, резервное тело с префиксом `* ` больше не выводится

## Выравнивание по стандарту

Этот раздел описывает соответствие адаптера спецификациям стандартизации ErisPulse. Подробности см. в документах SDK «Спецификация ответа API» (`docs/zh-CN/standards/api-response.md`) и «Спецификация методов отправки» (`docs/zh-CN/standards/send-method-spec.md`).

### Мультиаккаунтная обработка (с 4.6.1)

- Во все события внедряется `self.account_id` (имя исходного аккаунта); аккаунты входа по access_token корректно завершают мультиаккаунтную обработку и обратную маршрутизацию событий даже при пустом `user_id`

### Нормализация кодов ошибок (4.6.x)

- **Сбои загрузки/скачивания медиа и таймауты запросов унифицированы в 33001** (сетевая ошибка)
- **Сбои API платформы унифицированы в 34100** (ошибка платформы); Matrix errcode сохраняется в полях `message` и `matrix_raw`
- **Отсутствие контекста отзыва/редактирования 10003**: `delete_message` / `Send.Recall` / `Send.Edit` возвращают ошибку параметра, если контекст принадлежности сообщения не найден

| retcode | Описание |
|---------|------|
| 0 | Успех |
| 10002 | Неподдерживаемое действие (например get_friend_list, в Matrix нет концепции друзей; действия фрагментированной передачи не реализованы; `get_file` принимает только идентификаторы ресурсов `mxc://`) |
| 10004 | Неподдерживаемый способ получения (`get_file` запрашивает `url` / `path` для mxc-ресурса; mxc не HTTP-адрес) |
| 10003 | Недопустимая цель отправки (не разрешается в комнату Matrix), отсутствие контекста отзыва/редактирования |
| 33001 | Сетевая ошибка (сбой загрузки/скачивания медиа, таймаут запроса) |
| 34100 | Сбой API платформы (Matrix errcode в message и matrix_raw) |

### Спецификация Send

- Все методы Send читают `send_context`: в цепочке событий автоматически используется исходный аккаунт текущего события; аккаунт, явно заданный через `Using()`, приоритетнее
- HTML-метод: `.Html(html, fallback)` отправляет ричтекст-сообщения; `HTML` — псевдоним канонического написания (`Html` сохранён для совместимости с существующими модулями)
- `get_group_list` дополняет поле `group_name` для каждого элемента (согласованно с `get_group_info`)

### Примеры стандартных Api-действий

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")
result = await matrix.Api.get_self_info()            # /account/whoami
result = await matrix.Api.get_group_info(room_id)    # m.room.name
result = await matrix.Api.get_group_list()           # /joined_rooms (каждый элемент содержит group_name)
await matrix.Api.delete_message(event_id, reason="необязательная причина")  # redact (реестр дополняет room_id)
```

`upload_file` загружает в репозиторий содержимого через `/media/v3/upload`, возвращая `mxc://` content_uri как `file_id`;
`get_file` скачивает байты через `/media/v3/download` (только `type=data`; mxc не HTTP-адрес, `type=url` возвращает 10004).
`upload_file_fragmented` / `get_file_fragmented` (включая поэтапные методы) возвращают `retcode=10002` (в репозитории содержимого нет фрагментированного эндпоинта),
и фреймворк откатывается к локальному бэкенду `sdk.file`.

---

### Реализованные возможности платформы

- **События**: сообщения (m.room.message: текст/изображение/файл/аудио-видео/ответ/редактирование), добавление/удаление участников (m.room.member), события состояния вроде изменения названия комнаты
- **Сессии**: личные (DM-комнаты обнаруживаются автоматически) / групповые (комнаты); отправка поддерживает Text/Image/File/Voice/Video/Markdown/Raw_ob12
- **API**: whoami/profile/joined_rooms/состояние комнаты/список участников/leave/redact (см. Api DSL выше)

---

## Поддерживаемые типы отправки сообщений

Все методы отправки используют цепочечный синтаксис, например:
```python
from ErisPulse.Core import adapter
matrix = adapter.get("matrix")

await matrix.Send.To("group", room_id).Text("Hello World!")
```

Поддерживаемые типы отправки:
- `.Text(text: str)`: отправить текстовое сообщение.
- `.Image(file: bytes | str)`: отправить изображение; поддерживает путь к файлу, URL, MXC URI, бинарные данные.
- `.Voice(file: bytes | str)`: отправить голосовое сообщение; поддерживает путь к файлу, URL, MXC URI, бинарные данные.
- `.Video(file: bytes | str)`: отправить видео-сообщение; поддерживает путь к файлу, URL, MXC URI, бинарные данные.
- `.File(file: bytes | str, filename: str = "")`: отправить файл; поддерживает путь к файлу, URL, MXC URI, бинарные данные.
- `.Notice(text: str)`: отправить notice-сообщение (тип Matrix m.notice).
- `.Html(html: str, fallback: str = "")`: отправить сообщение формата HTML с ричтекст-содержимым (`HTML` — псевдоним канонического написания).
- `.MergeForward(nodes, title="Объединённая история чата")`: отправить сообщение сводной пересылки (форма formatted_body blockquote; белый список срезает details/inline-стили).
- `.Recall(message_id: str, reason: str = "")`: отозвать сообщение (Matrix redact, необязательная причина отзыва).
- `.Edit(message_id: str, text: str, content_type: str = "text")`: отредактировать отправленное сообщение (замена события Matrix `m.replace`; `content_type` поддерживает `text`/`notice`/`emote`).
- `.Raw_ob12(message: List[Dict], **kwargs)`: отправить сообщение формата OneBot12.

### Цепочечные методы-модификаторы (комбинируются)

Цепочечные методы-модификаторы возвращают `self`, поддерживают цепочки и должны вызываться до финального метода отправки:

- `.Reply(message_id: str)`: ответ на указанное сообщение (через отношение Matrix `m.in_reply_to`).
- `.At(user_id: str)`: @ указанного пользователя (через поле Matrix `m.mentions`).
- `.AtAll()`: @ всех в комнате (через упоминание Matrix `@room`).

### Примеры цепочечных вызовов

```python
# Базовая отправка (цель "user" принимает ID пользователя (@user:server, автопоиск DM-комнаты) или ID комнаты (!room:server))
await matrix.Send.To("user", "@alice:matrix.org").Text("Привет")

# Ответ на сообщение
await matrix.Send.To("group", room_id).Reply("$event_id").Text("Сообщение-ответ")

# @пользователь
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("Привет")

# @все
await matrix.Send.To("group", room_id).AtAll().Text("Объявление")

# Комбинация: ответ + @
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("Составное сообщение")

# Отправка HTML-сообщения
await matrix.Send.To("group", room_id).Html("<h1>Заголовок</h1><p>Содержимое</p>", fallback="Заголовок\nСодержимое")

# Отправка notice-сообщения
await matrix.Send.To("group", room_id).Notice("Системное уведомление")
```

### Поддержка сообщений OneBot12

Адаптер поддерживает отправку сообщений формата OneBot12 для кроссплатформенной совместимости:

```python
# Отправка сообщения формата OneBot12
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await matrix.Send.To("user", dm_room_id).Raw_ob12(ob12_msg)

# С цепочечными модификаторами
ob12_msg = [{"type": "text", "data": {"text": "Сообщение-ответ"}}]
await matrix.Send.To("group", room_id).Reply("$event_id").Raw_ob12(ob12_msg)

# Составное сообщение
ob12_msg = [
    {"type": "text", "data": {"text": "Посмотрите на это изображение:"}},
    {"type": "image", "data": {"file": "https://example.com/image.png"}},
    {"type": "text", "data": {"text": "Неплохо, правда?"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)

# Сообщение-местоположение (стандартный сегмент location → Matrix m.location; при сосуществовании с текстом выделяется в отдельное событие)
ob12_msg = [
    {"type": "text", "data": {"text": "Я здесь"}},
    {"type": "location", "data": {"latitude": 39.9, "longitude": 116.4, "title": "Пекин"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(ob12_msg)
```

## Возвращаемые значения методов отправки

Все методы отправки возвращают объект Task, который можно напрямую await для получения результата. Результаты следуют стандартизованной спецификации возврата адаптеров ErisPulse:

```python
{
    "status": "ok",           // статус выполнения: "ok" или "failed"
    "retcode": 0,             // код возврата
    "data": {...},            // данные ответа
    "message_id": "$event_id", // ID события Matrix
    "message": "",            // сообщение об ошибке
    "matrix_raw": {...}       // сырые данные ответа
}
```

Спецификация кодов ошибок см. в разделе [Выравнивание по стандарту](#выравнивание-по-стандарту) выше.

## Специфичные типы событий платформы

Перед использованием этих возможностей проверяйте `platform=="matrix"`

### Ключевые отличия

1. **Децентрализованная архитектура**: Matrix — децентрализованный протокол связи; ID пользователей в формате `@user:server.domain`, ID комнат в формате `!room_id:server.domain`
2. **Концепция комнаты**: Matrix не различает групповые и личные чаты; все беседы — «комнаты». Адаптер автоматически определяет личные комнаты по данным DM (Direct Message) аккаунта
3. **Синхронизация Long Polling**: использует API `/sync` для long-polling новых событий, а не WebSocket
4. **MXC URI**: медиафайлы ссылаются в формате `mxc://server.domain/media_id`
5. **HTML-ричтекст**: поддерживает отправку сообщений формата HTML через `formatted_body`
6. **Реакции**: поддерживает реакции уровня сообщения, отличные от традиционных ответов
7. **Редактирование сообщений**: поддерживает редактирование отправленных сообщений через отношение `m.replace`
8. **Удаление сообщений**: поддерживает отзыв/удаление сообщений через `m.room.redaction`

### Поля расширения

- Все специфичные поля помечены префиксом `matrix_`
- Сырые данные сохраняются в поле `matrix_raw`
- `matrix_raw_type` идентифицирует исходный тип события Matrix (например `m.room.message`, `m.room.member`)

### Примеры специальных полей

```python
# Групповое сообщение
{
  "type": "message",
  "detail_type": "group",
  "user_id": "@user:matrix.org",
  "group_id": "!room_id:matrix.org",
  "matrix_room_id": "!room_id:matrix.org"
}

# Личное сообщение
{
  "type": "message",
  "detail_type": "private",
  "user_id": "@user:matrix.org",
  "matrix_room_id": "!dm_room_id:matrix.org"
}

# Реакция
{
  "type": "notice",
  "detail_type": "matrix_reaction",
  "matrix_reaction_event_id": "$reacted_msg_id",
  "matrix_reaction_key": "👍"
}

# Удаление сообщения
{
  "type": "notice",
  "detail_type": "matrix_redaction",
  "matrix_redacted_event_id": "$deleted_msg_id",
  "matrix_redaction_reason": "spam"
}

# Редактирование сообщения
{
  "type": "message",
  "detail_type": "group",
  "matrix_edit": true,
  "matrix_original_event_id": "$original_event_id"
}

# Сообщение треда
{
  "type": "message",
  "detail_type": "group",
  "thread_id": "$thread_root_id"
}
```

### Типы сегментов сообщения

Сообщения Matrix автоматически преобразуются в соответствующие сегменты по `msgtype`:

| msgtype | Тип после преобразования | Описание |
|---|---|---|
| m.text | `text` | Текстовое сообщение |
| m.notice | `text` | Notice-сообщение |
| m.emote | `text` | Сообщение-действие |
| m.image | `image` | Сообщение-изображение |
| m.audio | `audio` | Аудио-сообщение (стандартное имя сегмента `audio`; `voice` — имя метода отправки, не сегмента) |
| m.video | `video` | Видео-сообщение |
| m.file | `file` | Сообщение-файл |
| m.location | `location` | Сообщение-местоположение (latitude/longitude из geo URI) |

> Упоминания: `m.mentions` в содержимом сообщения (спецификация Matrix v1.11+) преобразуется в стандартный сегмент `mention` —
> `m.mentions.user_ids` → `mention(user_id=...)`, `m.mentions.room` → `mention(user_id="all")`.

Примеры структуры сегментов:

```json
// Текстовое сообщение (с HTML)
{
  "type": "text",
  "data": {
    "text": "Обычный текстовый контент",
    "html": "<b>HTML-контент</b>"
  }
}

// Сообщение-изображение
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

// Сообщение-местоположение (latitude/longitude из geo URI)
{
  "type": "location",
  "data": {
    "latitude": 39.9,
    "longitude": 116.4,
    "matrix_geo_uri": "geo:39.9,116.4",
    "text": "Пекин"
  }
}
```

### Методы Event Mixin

MatrixAdapter регистрирует следующие методы-примеси событий, вызываемые напрямую при обработке:

| Метод | Тип возврата | Описание |
|------|----------|------|
| `get_room_id()` | `str` | Получить ID комнаты |
| `get_matrix_event_type()` | `str` | Получить исходный тип события Matrix |
| `get_matrix_sender()` | `str` | Получить исходный ID отправителя |
| `get_reaction_key()` | `str` | Получить эмодзи реакции |
| `is_edited()` | `bool` | Является ли сообщение редактированием |
| `is_notice()` | `bool` | Является ли сообщение типом m.notice |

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

## Подключение Sync API

### Процесс синхронизации

1. Аутентификация по access_token или user_id + password
2. Вызов `/_matrix/client/v3/account/whoami` для получения bot_user_id
3. Отправка мета-события connect
4. Начальная синхронизация (`/_matrix/client/v3/sync?timeout=0`) для получения токена `next_batch`
5. Обнаружение DM-комнат (`/_matrix/client/v3/user/{user_id}/account_data/m.direct`)
6. Запуск цикла синхронизации Long Polling (`/_matrix/client/v3/sync?since={next_batch}&timeout=30000`)
7. Обработка новых событий каждой синхронизации, преобразование и отправка

### Механизм сердцебиения

- Адаптер отправляет мета-событие `heartbeat` каждые 30 секунд
- При успешном подключении отправляет мета-событие `connect`
- При завершении отправляет мета-событие `disconnect`

### Приглашения в комнаты

- При получении приглашения (комната в состоянии `invite`), если `auto_accept_invites` = `true` (по умолчанию), адаптер автоматически входит в комнату
- Вход в комнату вызывает эндпоинт `/_matrix/client/v3/join/{room_id}`

## Сквозное шифрование (E2EE)

С 4.3.0 адаптер нативно поддерживает сквозное шифрование зашифрованных комнат (на базе matrix-nio[e2e] / vodozemac), включается `encryption_enabled = true`.

### Механизм работы

- **Синхронизация**: при включении sync идёт через E2EE-сессию nio; загрузка ключей устройства, пополнение одноразовых ключей и to-device сообщения (распространение ключей сессий Olm/Megolm) обрабатываются автоматически; события `m.room.encrypted` в timeline автоматически расшифровываются в plaintext перед единым преобразованием
- **Отправка**: если целевая комната зашифрована, сессия Megolm разделяется автоматически и полезная нагрузка шифруется; события, которые не удалось расшифровать, пропускаются с записью предупреждения
- **Медиа**: загрузка медиа в зашифрованных комнатах шифруется сквозным образом (`m.file.encrypted`); медиа-сегменты на стороне получения несут `matrix_encrypted_file` (JWK, с url/key/iv/hashes), после скачивания шифротекста его можно расшифровать через `MatrixAdapter.decrypt_media(ciphertext, key, iv, sha256)`
- **Устройства**: `device_id` разрешается автоматически (ответ входа → `/whoami` → локальное сохранение); повторный вход по паролю использует то же устройство; `trust_all_devices = true` (по умолчанию) автодоверяет непроверенным устройствам (принято в bot-сценариях), `false` — строгий режим
- **Понижение**: если E2EE не включено или matrix-nio не установлен, автоматически откатывается к plaintext REST-пути, ведя себя точно как старые версии

### Интерфейс на стороне модуля

- Mixin событий: `event.is_encrypted()` проверяет, из зашифрованной ли комнаты сообщение
- Маркеры медиа-сегментов: `encrypted: true` и `matrix_encrypted_file` (JWK)
- Помощник расшифровки: `MatrixAdapter.decrypt_media(file_bytes, key, iv, hash_value) -> bytes`

### Известные ограничения

- Кросс-подпись (cross-signing) и серверное резервирование ключей (room key backup) не поддерживаются
- После удаления локального каталога хранения сессий (`store_path`, по умолчанию `data/matrix/<имя_аккаунта>`) исторические сообщения нельзя расшифровать
- Интерактивная SAS-проверка (emoji) пока не поддерживается; планируется в будущем релизе

## Примеры использования

### Обработка групповых сообщений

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

### Обработка реакций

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
        # Обработка реакции...
```

### Отправка медиа-сообщений

```python
# Отправка изображения (URL)
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# Отправка изображения (MXC URI)
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# Отправка изображения (бинарные данные)
with open("image.png", "rb") as f:
    image_bytes = f.read()
await matrix.Send.To("group", room_id).Image(image_bytes)

# Отправка изображения (локальный путь)
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# Отправка файла (с именем)
await matrix.Send.To("group", room_id).File("/path/to/document.pdf", filename="документ.pdf")
```

### Обработка редактирований сообщений

```python
@message.on_message()
async def handle_edited_message(event):
    if event.get("platform") != "matrix":
        return

    if event.is_edited():
        original_id = event.get("matrix_original_event_id")
        # Обработка отредактированного сообщения...
```

### Прослушивание изменений участников

```python
@notice.on_notice()
async def handle_member_change(event):
    if event.get("platform") != "matrix":
        return

    detail_type = event.get("detail_type")

    if detail_type == "group_member_increase":
        user_id = event.get("user_id")
        nickname = event.get("user_nickname")
        print(f"Пользователь {nickname} ({user_id}) вошёл в комнату")

    elif detail_type == "group_member_decrease":
        user_id = event.get("user_id")
        operator_id = event.get("operator_id")
        print(f"Пользователь {user_id} удалён, оператор: {operator_id}")
```
