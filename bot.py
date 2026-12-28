import os
import json
import re
import urllib.request
from urllib.parse import urlunparse
from datetime import datetime, timezone, timedelta

BOT_TOKEN = (os.environ.get("BOT_TOKEN") or "").strip()
CHANNEL_ID = "@nashe_verkhivtsevo"
STATE_FILE = "state.json"

KYIV_TZ = timezone(timedelta(hours=2))

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def send_telegram(text):
    if not BOT_TOKEN:
        print("BOT_TOKEN is empty!")
        return
    host = ".".join(["api", "telegram", "org"])
    url = urlunparse(("https", host, f"/bot{BOT_TOKEN}/sendMessage", "", "", ""))
    payload = json.dumps({
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def check_dtek_official_emergency():
    try:
        host = ".".join(["t", "me"])
        url = urlunparse(("https", host, "/s/dtek_ua", "", "", ""))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        now_utc = datetime.now(timezone.utc)
        parts = html.split('class="tgme_widget_message_wrap')
        for part in reversed(parts[-8:]):
            tm = re.search(r'datetime="([^"]+)"', part)
            if tm:
                post_dt = datetime.fromisoformat(tm.group(1).replace("Z", "+00:00"))
                if (now_utc - post_dt).total_seconds() > 7200:
                    continue
            msg_m = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', part, re.DOTALL)
            if not msg_m:
                continue
            txt = re.sub(r"<[^>]+>", " ", msg_m.group(1)).lower()
            if "дніпропетров" in txt or "дніпр" in txt:
                if "скасовано" in txt or "повертаємося до графік" in txt:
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
    now = datetime.now(KYIV_TZ)
    today_str = now.strftime("%Y-%m-%d")
    now_mins = now.hour * 60 + now.minute
    state = load_state()

    if check_dtek_official_emergency():
        em_key = f"{today_str}_dtek_emergency"
        if not state.get(em_key):
            channel_link = urlunparse(("https", ".".join(["t", "me"]), "/nashe_verkhivtsevo", "", "", ""))
            msg = (
                f"⚠️ <b>Увага! За офіційним повідомленням ДТЕК, на Дніпропетровщині запроваджено екстрені відключення світла.</b>\n"
                f"Під час дії екстрених обмежень стабілізаційні графіки не діють.\n\n"
                f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: {channel_link}"
            )
            send_telegram(msg)
            state[em_key] = True
            save_state(state)
        return

    data = get_schedules()
    if not data:
        return

    fact = data.get("fact", {}).get("data", {})
    today_ts = None
    for ts_key in fact.keys():
        dt = datetime.fromtimestamp(int(ts_key), tz=KYIV_TZ)
        if dt.strftime("%Y-%m-%d") == today_str:
            today_ts = ts_key
            break

    if not today_ts:
        return

    by_slot = {}
    day_data = fact[today_ts]
    for group_key, hours_map in day_data.items():
        q = re.sub(r"[^0-9.]", "", group_key)
        if not q:
            continue
        for h in range(1, 25):
            val = str(hours_map.get(str(h), ""))
            prev_val = str(hours_map.get(str(h - 1), ""))
            start_min = None
            if val in ("no", "first") and prev_val not in ("no", "second"):
                start_min = (h - 1) * 60
            elif val == "second":
                start_min = (h - 1) * 60 + 30
            if start_min is not None:
                diff = start_min - now_mins
                slot_str = f"{start_min // 60:02d}:{start_min % 60:02d}"
                if 1 <= diff <= 60:
                    by_slot.setdefault(slot_str, []).append(q)

    if not by_slot:
        return

    changed = False
    channel_link = urlunparse(("https", ".".join(["t", "me"]), "/nashe_verkhivtsevo", "", "", ""))
    for slot, groups in sorted(by_slot.items()):
        groups = sorted(set(groups), key=lambda x: [int(p) for p in x.split(".") if p.isdigit()])
        key = f"{today_str}_{slot}"
        if state.get(key):
            continue
        hh, mm = map(int, slot.split(":"))
        mins_left = (hh * 60 + mm) - now_mins
        msg = (
            f"⏳ <b>Увага! Через {mins_left} хв (о {slot}) планове відключення світла ДТЕК для черг:</b>\n"
            f"⚡️ <b>{', '.join(groups)}</b>\n\n"
            f"<i>(Графік діє за умови, якщо не запроваджено екстрені обмеження)</i>\n\n"
            f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: {channel_link}"
        )
        send_telegram(msg)
        state[key] = True
        changed = True

    if changed:
        save_state(state)

if __name__ == "__main__":
    main()
