# job_parcer
hhlnkdnycmbntr
# job_parcer

Telegram-кнопка запускает поиск свежих Product-вакансий на HH.ru:

- кнопка в Telegram вызывает Cloudflare Worker;
- Worker запускает GitHub Actions через `repository_dispatch`;
- workflow получает вакансии за последние 24 часа;
- дубликаты удаляются по ID вакансии;
- Junior и Project Manager исключаются;
- результат отправляется в Telegram личным сообщением.

## Secrets

GitHub Actions:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Cloudflare Worker:

- `TELEGRAM_BOT_TOKEN`
- `GITHUB_PAT`
- `GITHUB_REPOSITORY` в формате `owner/repository`
- `ALLOWED_CHAT_ID`

## Deploy

### GitHub Actions

1. Добавьте secrets в Settings → Secrets and variables → Actions.
2. Вкладка Actions → Run product job search проверяет ручной запуск.

### Cloudflare Worker

Установите Wrangler и разверните Worker:

```bash
npm install -g wrangler
cd cloudflare
wrangler login
wrangler deploy
wrangler secret put TELEGRAM_BOT_TOKEN
wrangler secret put GITHUB_PAT
wrangler secret put GITHUB_REPOSITORY
wrangler secret put ALLOWED_CHAT_ID
```

Затем установите Telegram webhook на URL Worker:

```bash
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook" \
  -d "url=https://job-search-telegram-button.<subdomain>.workers.dev/telegram"
```
