import html
import os
import re
from pathlib import Path
from time import sleep

import requests
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

# ================= CONFIG =================
load_dotenv(Path(__file__).resolve().parent / ".env")

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
INTERVAL = 60 * 60
TIMEOUT = 25
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

SITES = (
    {
        "name": "maxkorzh.asia",
        "url": "https://maxkorzh.asia/",
        "extract": "maxkorzh",
    },
    {
        "name": "iTicket",
        "url": "https://iticket.com.tr/en/events/concerts/istanbul/max-korzh-bileti",
        "extract": "iticket",
    },
    {
        "name": "Fridayticket",
        "url": "https://tr.fridayticket.com/ru/istanbul/maks-korz-48369.html",
        "extract": "friday",
    },
)
# ==========================================

# last successful-or-failed signature per site; None until first read
_seen = {}


def _clean(value):
    text = html.unescape(re.sub(r"<[^>]+>", "", value))
    return re.sub(r"\s+", " ", text).strip()


def extract_maxkorzh(page):
    match = re.search(
        r"data-elem-id='1733822901046'[\s\S]*?"
        r'tn-atom__button-text">(.*?)</span>',
        page,
    )
    if not match:
        raise LookupError("sold-out button missing")
    return _clean(match.group(1))


def extract_iticket(page):
    matches = re.findall(
        r'<button[^>]*class="[^"]*(?:hero-d-cta|event-mobile-info__cta)[^"]*"[^>]*>'
        r"(.*?)</button>",
        page,
        flags=re.I | re.S,
    )
    if len(matches) < 2:
        raise LookupError("buy buttons missing")
    return " / ".join(_clean(item) for item in matches)


def extract_friday(page):
    match = re.search(
        r'<h1 class="heading-main[^"]*">[\s\S]*?</h1>\s*<div>(.*?)</div>',
        page,
        flags=re.I,
    )
    if not match:
        raise LookupError("status under title missing")
    return _clean(match.group(1))


EXTRACTORS = {
    "maxkorzh": extract_maxkorzh,
    "iticket": extract_iticket,
    "friday": extract_friday,
}


def read_site(site):
    last = None
    for attempt in (1, 2):
        try:
            response = requests.get(
                site["url"],
                headers={"User-Agent": UA, "Accept-Language": "en,ru;q=0.8"},
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            response.encoding = response.apparent_encoding or "utf-8"
            text = EXTRACTORS[site["extract"]](response.text)
            if not text:
                raise LookupError("watched spot empty")
            return {"name": site["name"], "url": site["url"], "text": text, "error": None}
        except Exception as exc:
            last = exc
            print(f"{site['name']} attempt {attempt}: {exc}")
            if attempt == 1:
                sleep(2)
    return {
        "name": site["name"],
        "url": site["url"],
        "text": None,
        "error": f"{type(last).__name__}: {last}",
    }


def check_all():
    return [read_site(site) for site in SITES]


def _sig(reading):
    if reading["error"]:
        return ("err", reading["error"])
    return ("ok", reading["text"])


def format_startup(readings):
    lines = ["Korzh monitor — first check", ""]
    for reading in readings:
        lines.append(_line(reading))
        lines.append(reading["url"])
        lines.append("")
    return "\n".join(lines).strip()


def format_changes(changes):
    lines = ["Korzh monitor — change", ""]
    for prev, reading in changes:
        lines.append(reading["name"])
        lines.append(f"was: {_value(prev)}")
        lines.append(f"now: {_value(reading)}")
        lines.append(reading["url"])
        lines.append("")
    return "\n".join(lines).strip()


def _value(reading):
    if reading is None:
        return "—"
    if reading["error"]:
        return f"unreadable ({reading['error']})"
    return reading["text"]


def _line(reading):
    if reading["error"]:
        return f"{reading['name']}: unreadable ({reading['error']})"
    return f"{reading['name']}: {reading['text']}"


def diff_readings(readings):
    changed = []
    for reading in readings:
        prev = _seen.get(reading["name"])
        if prev is None or _sig(prev) != _sig(reading):
            changed.append((prev, reading))
        _seen[reading["name"]] = reading
    return changed


async def send_chat(app, text):
    await app.bot.send_message(chat_id=int(CHAT_ID), text=text)


async def run_check(app, startup=False):
    readings = check_all()
    for reading in readings:
        print(_line(reading))
    if startup or not _seen:
        await send_chat(app, format_startup(readings))
        for reading in readings:
            _seen[reading["name"]] = reading
        return
    changed = diff_readings(readings)
    if changed:
        await send_chat(app, format_changes(changed))


async def check_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    readings = check_all()
    for reading in readings:
        print(_line(reading))
        _seen[reading["name"]] = reading
    await send_chat(context.application, format_startup(readings).replace(
        "Korzh monitor — first check",
        "Korzh monitor — check",
        1,
    ))


def setup_scheduler(app):
    async def job(context):
        try:
            await run_check(app, startup=not _seen)
        except Exception as exc:
            print(f"hourly check failed: {exc}")

    # first=INTERVAL: the startup report is sent from post_init.
    # first=0 is set before the scheduler starts and gets skipped as a misfire.
    app.job_queue.run_repeating(job, interval=INTERVAL, first=INTERVAL)


async def post_init(app):
    try:
        await run_check(app, startup=True)
    except Exception as exc:
        print(f"startup check failed: {exc}")


def main():
    if not TOKEN or not CHAT_ID:
        raise SystemExit("Set TELEGRAM_TOKEN and CHAT_ID in korzh-monitor-bot/.env")
    app = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler(["start", "check"], check_cmd))
    setup_scheduler(app)
    print("Bot started...")
    app.run_polling()


if __name__ == "__main__":
    main()
