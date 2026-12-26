# Учет и продление секретов DeskCheatSheet

В проекте DeskCheatSheet используется 16 секретов: 13 переменных в GitHub Actions Secrets (`Surimat/deskcheatsheet`) и 8 зашифрованных переменных в Cloudflare Pages (`deskcheatsheet`, окружение production), из которых 5 используются одновременно в обоих хранилищах.

Машиночитаемый реестр всех секретов хранится в файле [secrets_manifest.json](secrets_manifest.json).

Правило безопасности: в `secrets_manifest.json`, `SECRETS_GUIDE.md`, коде, логах и истории git НИКОГДА не сохраняются реальные значения токенов, паролей, ключей и секретов. В репозитории лежат только имена переменных и метаданные.

## Для владельца

Ежедневный отчет Telegram (`notify_telegram.py`) автоматически проверяет даты `expires_at` из `secrets_manifest.json` при каждом запуске автопилота:

1. За 21 день до истечения срока любого ключа статус отчета становится желтым, а в верхнем блоке появляется предупреждение с именем ключа, датой истечения, списком того, что сломается, и готовой фразой для агента.
2. Если до истечения осталось 0 или меньше дней, в верхнем блоке появляется критическое красное предупреждение.
3. В свернутом блоке "Технические детали" всегда есть 1 строка со статусом ключей и ближайшей датой продления.
4. Если в боте `@DeskCheatSheet_Statistic_bot` при нажатии кнопок возникает ошибка `GitHub API HTTP 401`, бот сам показывает готовую команду для агента.

Что делать владельцу при получении напоминания:

1. Откройте новый чат с ИИ-агентом в каталоге проекта DeskCheatSheet.
2. Скопируйте и отправьте готовую фразу из сообщения Telegram (или из колонки `owner_prompt_ru` в `secrets_manifest.json`), например:

```text
Продли секрет GITHUB_ACTION_TOKEN по инструкции из SECRETS_GUIDE.md и secrets_manifest.json
```

3. Если сервис (например, GitHub) запросит ввод кода 2FA или подтверждение пароля, подтвердите вход в открытой вкладке браузера и напишите агенту "готово". Все остальное (выпуск ключа, обновление хранилища, передеплой и проверку на HTTP 200) агент выполнит сам за 2 минуты.

## Сводная таблица всех секретов проекта

| Имя переменной | Где хранится | За что отвечает | Срок действия | Что сломается при истечении |
| - | - | - | - | - |
| `GITHUB_ACTION_TOKEN` | Cloudflare Pages (production) | Доступ бота `@DeskCheatSheet_Statistic_bot` (`functions/api/stat-bot.js`) к GitHub API (статус `daily_autopilot.yml`, очереди, ручной запуск) | 26.12.2027 (Fine-Grained PAT `deskcheatsheet-stat-bot`) | Кнопки сводки, очередей и внепланового запуска в `@DeskCheatSheet_Statistic_bot` вернут `HTTP 401` |
| `STAT_BOT_TOKEN` | Cloudflare Pages (production) | Токен Telegram-бота `@DeskCheatSheet_Statistic_bot` в `functions/api/stat-bot.js` | бессрочный | Бот `@DeskCheatSheet_Statistic_bot` перестанет отвечать на команды и кнопки |
| `STAT_BOT_WEBHOOK_SECRET` | Cloudflare Pages (production) | Заголовок `X-Telegram-Bot-Api-Secret-Token` для проверки webhook `/api/stat-bot` | бессрочный | Функция `/api/stat-bot` начнет отвечать `HTTP 403` на запросы Telegram |
| `CLOUDFLARE_ACCOUNT_ID` | GitHub Actions Secrets + Cloudflare Pages (production) | ID аккаунта Cloudflare для деплоя Pages и GraphQL Web Analytics | бессрочный | Сломается деплой `deploy_pages.yml` и чтение аналитики трафика |
| `CLOUDFLARE_API_TOKEN` | GitHub Actions Secrets | Деплой `dist/` и Functions в Cloudflare Pages (`deskcheatsheet-pages-deploy`) | бессрочный (`expires_on=null`) | Остановится деплой новых страниц и инструментов через `deploy_pages.yml` |
| `CLOUDFLARE_ANALYTICS_TOKEN` | GitHub Actions Secrets + Cloudflare Pages (production) | Чтение трафика Cloudflare Web Analytics (`deskcheatsheet-analytics-readonly`) | бессрочный (`expires_on=null`) | Пропадет статистика визитов за 24 часа и 7 дней в отчетах и боте |
| `CLOUDFLARE_RUM_SITE_TAG` | GitHub Actions Secrets + Cloudflare Pages (production) | Идентификатор сайта `deskcheatsheet.pages.dev` в Cloudflare Web Analytics | бессрочный | Метрики трафика вернут 0 или ошибку фильтрации GraphQL |
| `TELEGRAM_BOT_TOKEN` | GitHub Actions Secrets + Cloudflare Pages (production) | Ежедневные отчеты (`notify_telegram.py`) и форма обратной связи (`/api/contact`) | бессрочный | Перестанут приходить ежедневные отчеты и заявки с `/contact/` |
| `TELEGRAM_CHAT_ID` | GitHub Actions Secrets + Cloudflare Pages (production) | Числовой ID чата владельца для отчетов, `/api/contact` и доступа к `/api/stat-bot` | бессрочный | Прекратится доставка сообщений и авторизация владельца в боте |
| `GEMINI_API_KEY` | GitHub Actions Secrets | Генерация инструментов, статей и пополнение очередей в `cloud_daily.py` | бессрочный | Автопилот `publish-daily` перестанет создавать новый контент |
| `CATALOG_GH_TOKEN` | GitHub Actions Secrets | Синхронизация `Surimat/awesome-desk-cheatsheets` и публикация GitHub Gists | бессрочный (Classic PAT `deskcheatsheet-catalog-gists`, перевыпущен 26.12.2026) | Перестанет обновляться каталог на GitHub и остановятся публикации Gists |
| `DEVTO_API_KEY` | GitHub Actions Secrets | Автопубликация статей с `canonical_url` на Dev.to (`syndicate_articles.py`) | бессрочный | Остановится кросспостинг в `https://dev.to/deskcheatsheet` |
| `BLUESKY_HANDLE` | GitHub Actions Secrets | Имя аккаунта Bluesky (`deskcheatsheet.bsky.social`) для ATProto | бессрочный | Канал Bluesky будет пропущен или вернет ошибку входа |
| `BLUESKY_APP_PASSWORD` | GitHub Actions Secrets | App Password для публикации карточек с OG-превью в Bluesky | бессрочный | Остановятся публикации в `https://bsky.app/profile/deskcheatsheet.bsky.social` |
| `MASTODON_INSTANCE` | GitHub Actions Secrets | URL инстанса Mastodon (`https://mastodon.social`) | бессрочный | Канал Mastodon будет пропущен при синдикации |
| `MASTODON_ACCESS_TOKEN` | GitHub Actions Secrets | Токен приложения `DeskCheatSheet Autopilot` в Mastodon | бессрочный | Остановятся автопубликации в `https://mastodon.social/@deskcheatsheet` |

## Протокол продления для ИИ-агента

При получении задачи на продление или замену любого секрета выполняйте шаги строго по порядку:

1. Синхронизируйте локальный каталог с `origin/main`.
2. Прочитайте `secrets_manifest.json` и найдите запись по полю `name`. Проверьте поля `storage`, `renew_url`, `required_permissions`, `redeploy_required` и `verification_step`.
3. Выпустите новый ключ по ссылке `renew_url` строго с правами из `required_permissions` (минимально достаточный доступ). Если сервис требует 2FA или ввод пароля, остановитесь на экране подтверждения и попросите владельца подтвердить вход.
4. Проверьте новый ключ живым запросом из `verification_step` (ожидаемый статус `HTTP 200`), не печатая значение токена в логи и файлы.
5. Сохраните новое значение в целевое хранилище из поля `storage`:
   - Для `GitHub Actions Secrets`: выполните `gh secret set <NAME> -R Surimat/deskcheatsheet` через стандартный ввод, без передачи значения в аргументах командной строки и без сохранения на диск.
   - Для `Cloudflare Pages (production)`: обновите зашифрованный секрет `type: "secret_text"` через MCP `cloudflare-remote` (`PATCH /accounts/{account_id}/pages/projects/deskcheatsheet`, передавая только обновляемый ключ в `deployment_configs.production.env_vars`, чтобы не затереть остальные 7 секретов).
   - Если в `storage` указаны оба хранилища (`GitHub Actions Secrets + Cloudflare Pages (production)`), обновите оба синхронно.
6. Если `redeploy_required` равно `true`, обязательно запустите `deploy_pages.yml` в ветке `main` (`workflow_dispatch`) и дождитесь зеленого статуса `success`, чтобы Cloudflare Pages применил обновленный секрет в живых функциях.
7. Обновите дату `expires_at` (формат `YYYY-MM-DD`, либо `null` для бессрочных) и `expiry_note_ru` в `secrets_manifest.json`, а также дату в сводной таблице `SECRETS_GUIDE.md`.
8. Проведите аудит на 0 утечек реальных значений токенов в измененных файлах, закоммитьте и запушьте обновления документации в `main`.
9. Сообщите владельцу, что ключ обновлен, деплой прошел успешно и какие проверки вернули `HTTP 200`.

## Обязательное правило при добавлении нового секрета

При подключении любого нового внешнего канала, API или функции (например, Pinterest API v5, нового webhook или нового токена облака) ИИ-агент обязан в том же коммите:

1. Добавить новую запись в `secrets_manifest.json` со всеми 12 обязательными полями (`name`, `storage`, `service`, `purpose_ru`, `breaks_if_expired_ru`, `expires_at`, `warn_days_before`, `renew_url`, `required_permissions`, `redeploy_required`, `verification_step`, `owner_prompt_ru`).
2. Добавить строку в сводную таблицу в `SECRETS_GUIDE.md` и обновить счетчики секретов в шапке документа.
3. Убедиться, что в git и логах нет реального значения нового секрета.
