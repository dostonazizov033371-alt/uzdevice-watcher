"""Сторож для автопилота @uzdevicee.

Каждые 5 минут (GitHub Actions) проверяет:
  1) официальные обновления CS2 в Steam;
  2) посты о больших матчах топ-команд в публичных новостных Telegram-каналах.
Если найдено новое — пишет wake.json, workflow коммитит его, и это будит облачный автопилот.
Claude здесь не используется. Состояние (что уже видели) хранится в state.json (кэш Actions).
"""

import json
import os
import re
import sys
import time
import urllib.request

STATE = "state.json"
WAKE = "wake.json"
STEAM = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=730&count=5&maxlength=200"
CHANNELS = ["cs3news", "newcsgo", "raiznews", "cscis"]
MIN_WAKE_GAP = 15 * 60  # не будить автопилот чаще раза в 15 минут
UA = "uzdevice-watcher/1.0 (+https://github.com/dostonazizov033371-alt/uzdevice-watcher)"

TEAMS = r"falcons|furia|spirit|vitality|aurora|navi|na'vi|mouz|g2|mongolz|parivision|" \
        r"фалконс|фурия|спирит|виталити|аврора|нави|маус|монголз|паривижн"
STAGE = r"финал|полуфинал|четвертьфинал|плей-?офф|playoff|grand final|semi-?final|quarter-?final|" \
        r"чемпион|выход\w* в|вылет\w*|обыгр\w*|побе[дж]\w*|проиграл\w*|выиграл\w*|начина\w*|стартует|live"
SCORE = r"\b\d{1,2}\s?[:\-–]\s?\d{1,2}\b"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def steam_check(state, events):
    try:
        items = json.loads(get(STEAM))["appnews"]["newsitems"]
    except Exception as e:  # сеть упала — просто пропускаем
        print("steam error:", e)
        return
    valve = [i for i in items if i.get("feedlabel") == "Community Announcements"]
    if not valve:
        return
    newest = max(valve, key=lambda i: i["date"])
    last = state.get("steam_gid")
    state["steam_gid"] = newest["gid"]
    if last is None:
        return  # первый запуск: только запоминаем
    if newest["gid"] != last and time.time() - newest["date"] < 24 * 3600:
        events.append(f"CS2 update: {newest['title']}")


def telegram_check(state, events):
    seen = state.setdefault("tg", {})
    for ch in CHANNELS:
        try:
            html = get(f"https://t.me/s/{ch}")
        except Exception as e:
            print(ch, "error:", e)
            continue
        posts = []
        for block in html.split('class="tgme_widget_message_wrap')[1:]:
            m = re.search(r'data-post="[^/"]+/(\d+)"', block)
            t = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
            if m:
                text = re.sub(r"<[^>]+>", " ", t.group(1)) if t else ""
                posts.append((int(m.group(1)), text))
        if not posts:
            continue
        last = seen.get(ch)
        seen[ch] = max(p[0] for p in posts)
        if last is None:
            continue  # первый запуск: только запоминаем
        for pid, text in posts:
            if pid <= last:
                continue
            low = text.lower()
            if re.search(TEAMS, low) and (re.search(STAGE, low) or re.search(SCORE, low)):
                events.append(f"Big match post in {ch}/{pid}")


def main():
    state = load_state()
    events = []
    steam_check(state, events)
    telegram_check(state, events)

    wake = False
    now = time.time()
    if events and now - state.get("last_wake", 0) >= MIN_WAKE_GAP:
        wake = True
        state["last_wake"] = now
        with open(WAKE, "w", encoding="utf-8") as f:
            json.dump({"time": int(now), "events": events[:10]}, f, ensure_ascii=False, indent=1)
        with open("wake_reason.txt", "w", encoding="utf-8") as f:
            f.write("wake: " + "; ".join(events)[:200])

    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)

    print("events:", events, "wake:", wake)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"wake={'true' if wake else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
