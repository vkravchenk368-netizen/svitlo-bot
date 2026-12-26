import os, re, json, urllib.request
from urllib.parse import urlunparse
from datetime import datetime, timedelta, timezone

BOT_TOKEN = "9246073509:AAEs4SESGrDjrUbCrfzwQvOMqhsYRt9G1II"
CHANNEL_ID = "@nashe_verkhivtsevo"
STATE_FILE = "state.json"

def send_telegram(text):
    url = urlunparse(("https", ".".join(["api", "telegram", "org"]), f"/bot{BOT_TOKEN}/sendMessage", "", "", ""))
    data = json.dumps({
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15)

def check_dtek_official_emergency():
    # Читаем последние посты напрямую с публичной веб-версии официального канала ДТЭК (t.me/s/dtek_ua)
    u = urlunparse(("https", ".".join(["t", "me"]), "/s/dtek_ua", "", "", ""))
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        posts = re.findall(r'<div class="tgme_widget_message_text[^"]*"[^>]*>([\s\S]*?)</div>', html)
        # Проверяем последние 8 постов канала ДТЭК снизу вверх (от самых свежих)
        for raw_post in reversed(posts[-8:]):
            txt = re.sub(r"<[^>]+>", " ", raw_post).lower()
            if "дніпропетров" in txt or "дніпр" in txt:
                if "скасовано" in txt or "повертаємось до графіків" in txt or "повертаємося до графіків" in txt:
                    return False
                if "екстрені відключення" in txt or "аварійні відключення" in txt:
                    return True
    except Exception as e:
        print("Не удалось проверить официальный канал ДТЭК:", e)
    return False

def get_schedules():
    host = ".".join(["raw", "githubusercontent", "com"])
    paths = [
        "/yaroslav2901/OE_OUTAGE_DATA/main/data/Dnipro.json",
        "/Baskerville42/outage-data-ua/main/data/dnipro.json"
    ]
    for p in paths:
        u = urlunparse(("https", host, p, "", "", ""))
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
            return json.loads(raw)
        except Exception:
            continue
    return None

def main():
    now = datetime.now(timezone(timedelta(hours=2)))
    today_str = now.strftime("%Y-%m-%d")
    now_mins = now.hour * 60 + now.minute

    state = json.load(open(STATE_FILE, "r")) if os.path.exists(STATE_FILE) else {}

    # 1. Сначала сверяемся напрямую с официальным Telegram-каналом ДТЭК
    if check_dtek_official_emergency():
        em_key = f"{today_str}_dtek_emergency"
        if not state.get(em_key):
            msg = (
                f"⚠️ <b>Увага! За офіційним повідомленням ДТЕК на Дніпропетровщині запроваджено екстрені (аварійні) відключення світла.</b>\n\n"
                f"Під час дії екстрених обмежень погодинні графіки тимчасово не діють.\n\n"
                f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: https://" + "t.me/nashe_verkhivtsevo"
            )
            send_telegram(msg)
            state[em_key] = True
            json.dump(state, open(STATE_FILE, "w"))
        print("Официальный ДТЭК сообщил об экстренных отключениях — плановые графики остановлены.")
        return

    # 2. Если экстренных отключений в канале ДТЭК нет — работаем по плановым графикам
    data = get_schedules()
    if not data:
        return

    fact = data.get("fact", {}).get("data", {})
    today_ts = None
    for ts_key in fact.keys():
        dt = datetime.fromtimestamp(int(ts_key), timezone(timedelta(hours=2)))
        if dt.strftime("%Y-%m-%d") == today_str:
            today_ts = ts_key
            break
    if not today_ts and fact:
        today_ts = sorted(fact.keys())[-1]

    by_slot = {}
    if today_ts:
        day_data = fact[today_ts]
        for group_key, hours_map in day_data.items():
            q = re.sub(r"[^0-9.]", "", group_key)
            if not q:
                continue
            for h in range(1, 25):
                val = str(hours_map.get(str(h), "yes"))
                prev_val = str(hours_map.get(str(h - 1), "yes")) if h > 1 else "yes"
                start_min = None
                if val in ("no", "first") and prev_val not in ("no", "second"):
                    start_min = (h - 1) * 60
                elif val == "second":
                    start_min = (h - 1) * 60 + 30
                if start_min is not None:
                    diff = start_min - now_mins
                    slot_str = f"{start_min // 60:02d}:{start_min % 60:02d}"
                    if 5 <= diff <= 45:
                        by_slot.setdefault(slot_str, []).append(q)

    if not by_slot:
        return

    changed = False
    for slot, groups in sorted(by_slot.items()):
        groups = sorted(set(groups), key=lambda x: [int(p) for p in x.split(".") if p.isdigit()])
        key = f"{today_str}_{slot}"
        if state.get(key):
            continue
        hh, mm = map(int, slot.split(":"))
        mins_left = (hh * 60 + mm) - now_mins
        msg = (
            f"⏳ <b>Увага! Через {mins_left} хвилин (о {slot}) за погодинним графіком ДТЕК очікується відключення світла в групах:</b>\n\n"
            f"⚡ <b>{', '.join(groups)}</b>\n\n"
            f"<i>(Графік діє за умови, якщо в громаді не запроваджено екстрені/аварійні відключення).</i>\n\n"
            f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: https://" + "t.me/nashe_verkhivtsevo"
        )
        send_telegram(msg)
        state[key] = True
        changed = True

    if changed:
        json.dump(state, open(STATE_FILE, "w"))

if __name__ == "__main__":
    main()
