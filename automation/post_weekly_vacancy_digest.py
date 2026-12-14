#!/usr/bin/env python3
"""Publish only currently open, recently verified vacancies from vacancy.html.

To approve an open card after checking the issuing authority's notice, add:
  data-official-url="https://…"
  data-verified-on="YYYY-MM-DD" (date the notice was checked in India)
The visible final application date is mandatory. Verification lasts seven
calendar days, including the day it was checked. Without any eligible cards,
the job succeeds without sending a Telegram message. --dry-run never posts.
"""
import argparse
import datetime
import re
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

VACANCY_HTML = Path(__file__).resolve().parents[1] / "vacancy.html"
MAX_CARDS = 15
MAX_VERIFICATION_AGE = 6
MONTHS = dict(zip(
    "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    range(1, 13),
))
MONTHS.update({"फ़रवरी": 2, "सितम्बर": 9, "अक्तूबर": 10, "नवम्बर": 11, "दिसम्बर": 12})
OFFICIAL_HOSTS = {"ibps.in", "joinindianarmy.nic.in", "sbi.co.in", "bank.sbi"}


def parse_deadline(text):
    # Require a single unambiguous final date; do not guess if the format changes.
    match = re.fullmatch(
        r"(?:📅\s*)?अंतिम तिथि\s*:\s*(\d{1,2})\s+([^\s]+)\s+(\d{4})"
        r"(?:\s*\((?:विस्तारित|संशोधित)\))?\s*[।.]?", text.strip()
    )
    if not match or match[2] not in MONTHS:
        return None
    try:
        return datetime.date(int(match[3]), MONTHS[match[2]], int(match[1]))
    except ValueError:
        return None


def verified_notice(card, today):
    value = card.get("data-verified-on", "")
    url = card.get("data-official-url", "")
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return None
        checked = datetime.date.fromisoformat(value)
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        allowed_host = host.endswith((".gov.in", ".nic.in")) or host.removeprefix("www.") in OFFICIAL_HOSTS
        if (not 0 <= (today - checked).days <= MAX_VERIFICATION_AGE
                or parsed.scheme != "https" or not allowed_host or parsed.username
                or parsed.password or parsed.path in ("", "/")
                or any(char.isspace() for char in url)):
            return None
    except ValueError:
        return None
    return url


def eligible_cards(filename, today):
    soup = BeautifulSoup(Path(filename).read_text(encoding="utf-8"), "html.parser")
    cards = []
    seen = set()
    for card in soup.select('a.vcard[data-status="open"]'):
        date_labels = [x.get_text(" ", strip=True) for x in card.select(".vmeta span")
                       if "अंतिम तिथि" in x.get_text()]
        deadline = parse_deadline(date_labels[0]) if len(date_labels) == 1 else None
        if deadline is None or deadline < today:
            continue
        notice = verified_notice(card, today)
        title = card.find("h3")
        state = card.get("data-state", "").strip()
        name = title.get_text(" ", strip=True) if title else ""
        key = (name, state, notice)
        if not notice or not name or not state or key in seen:
            continue
        seen.add(key)
        cards.append((deadline, name, state, notice))
    return sorted(cards)


def main():
    import os

    cli = argparse.ArgumentParser()
    cli.add_argument("--dry-run", action="store_true", help="Preview only. Never send.")
    args = cli.parse_args()
    today = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).date()
    cards = eligible_cards(VACANCY_HTML, today)
    if not cards:
        print("No open vacancies with a current, verified deadline. Telegram not contacted.")
        return

    message = f"📋 सत्यापित भर्ती अपडेट | {today:%d/%m/%Y}\n\n🟢 आवेदन जारी"
    for deadline, name, state, notice in cards[:MAX_CARDS]:
        line = f"\n\n• {name} ({state})\nअंतिम तिथि: {deadline:%d/%m/%Y}\nआधिकारिक नोटिस: {notice}"
        if len(message) + len(line) > 3900:
            break
        message += line
    if "आधिकारिक नोटिस:" not in message:
        print("No complete vacancy entry fits. Telegram not contacted.")
        return
    if args.dry_run:
        print(message)
        return

    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise SystemExit("Telegram configuration is missing.")
    # Do not include the request URL or raw response body in job logs.
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": message, "disable_web_page_preview": "true"},
            timeout=30,
        )
        if not response.ok or not response.json().get("ok"):
            raise SystemExit(f"Telegram did not accept the post (HTTP {response.status_code}).")
    except (requests.RequestException, ValueError):
        raise SystemExit("Telegram request failed.") from None
    print("Verified vacancy digest accepted by Telegram.")


if __name__ == "__main__":
    main()
