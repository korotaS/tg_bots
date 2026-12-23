# tg_bots

Small Telegram bots. Each folder is its own app.

Copy `.env.example` to `.env`. `TELEGRAM_TOKEN` and `CHAT_ID` for every bot. `DEEPSEEK_API_KEY` for push-ups and football. Then:

```bash
cd <bot-dir>
uv sync
uv run python bot.py
```

- [push-ups-bot](push-ups-bot) — daily push-up tally
- [football-matches-bot](football-matches-bot) — daily UEFA match digest
- [korzh-monitor-bot](korzh-monitor-bot) — hourly Max Korzh sold-out watch

Push to `main` rebuilds changed bots on the VPS (`/opt/tg_bots`). `.env` files live only on the host, not in git.
