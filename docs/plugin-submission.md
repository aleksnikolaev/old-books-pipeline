# Подача плагина Church Slavonic Reader в каталог Claude

Требования сверены с https://claude.com/docs/plugins/submit 29.12.2026.

## До подачи

1. Влить ветку `claude/church-slavonic-reader-plugin` в `main`. Каталог читает плагин из `main`, туда же ведут ссылки на README и политику.
2. Нужен платный план Claude: Pro, Max, Ultra, Team или Enterprise. На Team и Enterprise подаёт владелец организации.

## Шаги с телефона

В документации не сказано, работает ли портал на телефоне. Откройте его в браузере, а не в приложении Claude. Если кнопки не видны, включите в меню браузера «Версия для ПК».

1. Откройте https://claude.ai/directory/manage и войдите в свой аккаунт.
2. Нажмите **Submit new**, выберите **Plugin bundle**.
3. Заполните источник:
	- **Repository**: `aleksnikolaev/old-books-pipeline`
	- **Plugin path**: `plugins/church-slavonic-reader`
	- **Branch or tag**: оставьте пустым, это `main`
4. Нажмите **Validate**. Если появится ошибка, пришлите мне её снимок экрана.
5. **Listing details**: поля заполнятся сами из плагина. Проверьте имя `Church Slavonic Reader` и иконку.
6. **Data handling**: ответы в таблице ниже.
7. **Compliance**: укажите почту, на которую Anthropic напишет о заявке. Прочитайте и отметьте четыре подтверждения.
8. **Review and submit**: способ обновления **Scheduled check only**, он не требует настройки в GitHub. **Auto-publish passing versions** включите, если новые версии должны выходить без Вашего нажатия.
9. Нажмите **Submit for review**.

## Ответы Data handling

| Вопрос | Ответ |
|---|---|
| Читает или хранит личные данные | No |
| Отправляет данные в другие сервисы | No |
| Сколько хранит данные | Не хранит |
| Предназначен для людей младше 18 | No |

Если форма просит пояснение:

> The plugin is a set of written instructions and reference tables. It has no server, scripts, hooks or network requests. Page images are processed only by Claude in the user's own conversation.

## Тексты, если форма их спросит

Короткое описание:

> Read scans and photos of old Church Slavonic books (OCR for early printed Cyrillic): transliteration and translation into modern Russian. Перевод с церковнославянского по фото страницы.

Примеры запросов:

> Read this page from an old Psalter: give me the transliteration and a modern Russian translation.

> These are four pages of a Canonicon. Transliterate and translate them in order, and list every place you are not sure about.

> This is a title page. Who printed the book, where and in what year?

Как проверить (к запросу нужно приложить страницу):

> No account or setup is needed. Attach a photo or scan of a printed Church Slavonic page and send any of the example prompts.

Политика конфиденциальности:

> https://github.com/aleksnikolaev/old-books-pipeline/blob/main/plugins/church-slavonic-reader/PRIVACY.md

Поддержка:

> https://github.com/aleksnikolaev/old-books-pipeline/issues

## После подачи

| Статус | Что делать |
|---|---|
| Scanning, In review | Ждать |
| Needs changes | Прислать мне текст замечаний |
| Approved | Открыть карточку. Если публикация за Вами, нажать **Publish** |
| Published | Плагин в каталоге |

Срок проверки в документации не указан. В сутки можно подать до 10 заявок, отозванные тоже считаются. При каждом обновлении надо поднимать `version` в `plugin.json`.
