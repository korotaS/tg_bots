# korzh-monitor-bot

Hourly check of three Max Korzh Istanbul ticket pages. Watches the sold-out spot only.

- maxkorzh.asia — button `data-elem-id=1733822901046` (`SOLD OUT`)
- iTicket — desktop and mobile buy buttons (`Sold out`)
- Fridayticket — line under the event title (`Продажа билетов остановлена`)

First check after start always sends the current text. Later checks stay quiet while that text is unchanged, and message when it changes.

`/start` and `/check` — send current text now.

`.env`: `TELEGRAM_TOKEN`, `CHAT_ID`.
