[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-MatrixAdapter" />

# ErisPulse-MatrixAdapter

**Адаптер ErisPulse для Matrix — децентрализованный чат через long-polling sync**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

Адаптер протокола Matrix на фреймворке [ErisPulse](https://github.com/ErisPulse/ErisPulse/). Получает события через Long Polling Sync API и объединяет модули для сценариев личных чатов и групп, предоставляя единый интерфейс обработки событий и операций с сообщениями.

## Примеры использования

### Стандартные типы событий OneBot12

MatrixAdapter полностью совместим со стандартным форматом событий OneBot12, с некоторыми полями расширения:

| Тип события | detail_type | Описание |
|------------|-------------|-------------|
| Сообщение (личное) | private | Сообщение пользователя в DM-комнате |
| Сообщение (группа) | group | Сообщение пользователя в групповой комнате |
| Добавление участника | group_member_increase | Пользователь вошёл в комнату |
| Удаление участника | group_member_decrease | Пользователь вышел или забанен |
| Обновление информации участника | matrix_member_update | Информация об участнике комнаты изменилась |
| Реакция Matrix | matrix_reaction | Реакция на сообщение |
| Удаление Matrix | matrix_redaction | Сообщение отредактировано-удалено/удалено |
| Изменение названия комнаты Matrix | matrix_name | Название комнаты изменилось |
| Изменение темы комнаты Matrix | matrix_topic | Тема комнаты изменилась |
| Изменение аватара комнаты Matrix | matrix_avatar | Аватар комнаты изменился |
| Изменение уровней прав Matrix | matrix_power_levels | Права комнаты изменились |

---

## Отправка сообщений

```python
from ErisPulse import sdk
matrix = sdk.adapter.get("matrix")

# Отправка текстового сообщения
await matrix.Send.To("group", room_id).Text("Hello World!")

# Отправка сообщения с @упоминанием
await matrix.Send.To("group", room_id).At("@user:matrix.org").Text("Hello")

# Отправка сообщения с упоминанием всех
await matrix.Send.To("group", room_id).AtAll().Text("Объявление")

# Отправка ответа
await matrix.Send.To("group", room_id).Reply("$event_id").Text("Текст ответа")

# Отправка изображения (URL)
await matrix.Send.To("group", room_id).Image("https://example.com/image.png")

# Отправка изображения (MXC URI)
await matrix.Send.To("group", room_id).Image("mxc://matrix.org/abc123")

# Отправка изображения (бинарные данные)
with open("image.png", "rb") as f:
    image_data = f.read()
await matrix.Send.To("group", room_id).Image(image_data)

# Отправка изображения (локальный путь)
await matrix.Send.To("group", room_id).Image("/path/to/image.png")

# Отправка notice-сообщения (m.notice)
await matrix.Send.To("group", room_id).Notice("Системное уведомление")

# Отправка сообщения формата HTML
await matrix.Send.To("group", room_id).Html("<b>bold</b> <i>italic</i>", fallback="жирный курсив")

# Отправка файла (с именем)
await matrix.Send.To("group", room_id).File("/path/to/file.pdf", filename="document.pdf")

# Комбинация: ответ + упоминание
await matrix.Send.To("group", room_id).Reply("$event_id").At("@user:matrix.org").Text("Составное сообщение")

# Отправка сообщения формата OneBot12 через Raw_ob12
message = [
    {"type": "text", "data": {"text": "Первая строка"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
    {"type": "text", "data": {"text": "Вторая строка"}}
]
await matrix.Send.To("group", room_id).Raw_ob12(message)
```

---

## Настройка

При первом запуске конфигурация по умолчанию создаётся автоматически. MatrixAdapter поддерживает мультиаккаунтную конфигурацию.

```toml
# config.toml
# Аккаунт 1
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"          # Адрес сервера Matrix (обязательно)
access_token = "YOUR_ACCESS_TOKEN"          # Токен доступа (одно из access_token или user_id+password)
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

> Обратная совместимость: при обнаружении старой одноаккаунтной конфигурации `[Matrix_Adapter]` (с access_token) она автоматически мигрирует в `accounts.default`.

**Поля конфигурации (на аккаунт):**
- `homeserver`: адрес сервера Matrix (обязательно), по умолчанию `https://matrix.org`
- `access_token`: токен доступа, можно получить из настроек клиента Matrix (например Element)
- `user_id`: ID пользователя Matrix (например `@bot:matrix.org`), используется вместе с `password`
- `password`: пароль пользователя Matrix, для автовхода для получения access_token
- `auto_accept_invites`: автопринятие приглашений в комнаты, по умолчанию `true`
- `enabled`: включён ли этот аккаунт (необязательно, по умолчанию true)

**Способы аутентификации:**
- Способ 1 (рекомендуется): предоставить `access_token` напрямую
- Способ 2: предоставить `user_id` и `password`; адаптер вызовет API входа для автоматического получения токена

---

## Сквозное шифрование (E2EE)

Адаптер нативно поддерживает сквозное шифрование для зашифрованных комнат (на базе [matrix-nio](https://github.com/matrix-nio/matrix-nio), движок [vodozemac](https://pypi.org/project/vodozemac/)): сообщения и медиа в зашифрованных комнатах автоматически расшифровываются при получении и шифруются при отправке — изменения в модулях не требуются.

```toml
[Matrix_Adapter.accounts.default]
homeserver = "https://matrix.org"
user_id = "@bot:matrix.org"
password = "YOUR_PASSWORD"
encryption_enabled = true       # Включить E2EE (по умолчанию false)
trust_all_devices = true        # Автодоверие непроверенным устройствам (по умолчанию true)
# device_id = "XXXXXXXXXX"      # Необязательно: вручную только если сервер не сообщает его
# store_path = "data/matrix/default"  # Необязательно: каталог хранения криптосессий
```

**Поля шифрования (на аккаунт):**
- `encryption_enabled`: включить E2EE, по умолчанию `false` (существующие plaintext-развёртывания не затронуты)
- `trust_all_devices`: автоматически доверять непроверенным устройствам, по умолчанию `true` (обычная практика ботов). `false` — строгий режим: непроверенные устройства не получат ключи комнаты для новых сообщений
- `device_id`: ID устройства, в большинстве случаев разрешается автоматически (ответ входа → `/whoami` → сохраняется). Ручное указание нужно только на серверах, которые его не сообщают
- `store_path`: каталог хранения криптосессий, по умолчанию `data/matrix/<account_name>`

**Как это работает:**
- `device_id` разрешается при входе и сохраняется (в `store_path/device.json`); повторный вход по паролю использует то же устройство, избегая накопления устройств
- Sync идёт через E2EE-сессию: загрузка ключей устройства, пополнение одноразовых ключей, to-device сообщения и расшифровка Megolm обрабатываются автоматически
- Отправка в зашифрованную комнату автоматически разделяет сессию Megolm и шифрует полезную нагрузку; загрузка медиа в зашифрованных комнатах шифруется сквозным образом (`m.file.encrypted`)
- Модули могут вызывать `event.is_encrypted()` для проверки, из зашифрованной ли комнаты сообщение; зашифрованные медиа-сегменты несут `matrix_encrypted_file` (JWK), а шифротекст можно расшифровать через `MatrixAdapter.decrypt_media(bytes, key, iv, sha256)`

**Важные примечания:**
1. Требуются Python >= 3.10 и `matrix-nio[e2e] >= 0.26` (устанавливаются автоматически как зависимость)
2. Кросс-подпись и серверные резервные копии ключей не поддерживаются; исторические сообщения нельзя расшифровать при удалении локального каталога (`store_path`) — не удаляйте его
3. Интерактивная SAS-проверка (эмодзи) планируется в будущем релизе; текущая модель доверия по умолчанию — «доверять всем устройствам»
4. События, которые не удалось расшифровать, пропускаются с записью предупреждения

---

## Специфичные возможности Matrix

Специфичные возможности платформы (децентрализованная архитектура, концепции комнат, синхронизация Long Polling, MXC URI, HTML-ричтекст, реакции, редактирование сообщений и описания полей расширения) см. в [документе возможностей платформы Matrix](platform-features.md).

Подробное сопоставление преобразования событий см. в [документе сопоставления](CoverToOnebot12.md).

## Примеры прослушивания событий

### Использование модуля Event (рекомендуется)

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_message(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "private":
            # Обработка личного сообщения
            pass
        elif detail_type == "group":
            # Обработка группового сообщения
            pass

@notice.on_notice()
async def handle_notice(event):
    if event["platform"] == "matrix":
        detail_type = event["detail_type"]
        if detail_type == "matrix_reaction":
            # Обработка реакции
            reaction_key = event.get("matrix_reaction_key", "")
        elif detail_type == "matrix_redaction":
            # Обработка удаления сообщения
            redacted_id = event.get("matrix_redacted_event_id", "")
        elif detail_type == "group_member_increase":
            # Обработка входа участника
            user_id = event.get("user_id", "")
```

### Использование стандартных событий OneBot12

```python
@sdk.adapter.on("message")
async def handle_message(event):
    if event["platform"] == "matrix":
        bot_id = event["self"]["user_id"]
        print(f"Сообщение от бота: {bot_id}")

@sdk.adapter.on("notice")
async def handle_notice(event):
    if event["platform"] == "matrix":
        # Обработка notice-события Matrix
        pass
```

### Использование методов Event Mixin

```python
@message.on_message()
async def handle_message(event):
    if event.get("platform") != "matrix":
        return

    room_id = event.get_room_id()               # Получить ID комнаты
    event_type = event.get_matrix_event_type()  # Получить исходный тип события Matrix
    sender = event.get_matrix_sender()          # Получить ID отправителя
    is_edited = event.is_edited()               # Является ли сообщение редактированием
    is_notice = event.is_notice()               # Тип m.notice ли
    is_encrypted = event.is_encrypted()         # Из E2EE-комнаты ли
```

## Примечания

1. Зарегистрируйте все обработчики до вызова `startup()`.
2. Matrix — децентрализованный протокол. ID пользователей в формате `@user:server.domain`, ID комнат в формате `!room_id:server.domain`.
3. Matrix не различает групповые и личные чаты — все беседы это «комнаты». Адаптер автоматически определяет личные чаты по данным DM-аккаунта.
4. Адаптер получает события через Long Polling (API `/sync`), а не WebSocket.
5. Медиафайлы ссылаются через URI `mxc://`; адаптер поддерживает автоматическую загрузку и скачивание.
6. При выходе вызывайте `shutdown()` для освобождения ресурсов.
7. Поддерживается автопринятие приглашений в комнаты (можно отключить через конфигурацию `auto_accept_invites`).
8. Сообщения формата HTML поддерживаются через метод `.Html()`.
9. Поддерживаются ответы на сообщения (`.Reply()`) и упоминания пользователей (`.At()`, `.AtAll()`).
10. При включённом сквозном шифровании не удаляйте каталог `store_path` (см. раздел «Сквозное шифрование»).

---

## Ссылки

- [Основной репозиторий ErisPulse](https://github.com/ErisPulse/ErisPulse/)
- [Спецификация протокола Matrix](https://spec.matrix.org/)
- [Matrix Client-Server API](https://spec.matrix.org/v1.11/client-server-api/)
- [Руководство разработчика модулей](https://www.erisdev.com/#docs/developer-guide/README.md)
