import os, re, json, urllib.request
from datetime import datetime, timedelta, timezone

BOT_TOKEN = "9246073509:AAEs4SESGrDjrUbCrfzwQvOMqhsYRt9G1II"


def send_telegram(text):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    data = json.dumps({
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15)

def main():
    now = datetime.now(timezone(timedelta(hours=2)))
    today_str = now.strftime("%Y-%m-%d")
    now_mins = now.hour * 60 + now.minute
    base_url = "https://" + "alerts.energy/dnipropetrovska-oblast/dtek-oblenergo/"

    by_slot = {}
    for i in range(1, 19):
        q = f"{i}.1"
        try:
            req = urllib.request.Request(base_url + q, headers={"User-Agent": "Mozilla/5.0"})
            html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        except Exception:
            continue

        m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
        text = m.group(1) if m else re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))[:1500]
        if "відключень немає" in text.lower():
            continue

        part = re.split(r"вікна без відключень|без відключень|прибрано|режим", text, flags=re.I)[0]
        for iv in re.findall(r"\b(\d{2}:\d{2})\s*[-–—]\s*\d{2}:\d{2}\b", part):
            hh, mm = map(int, iv.split(":"))
            diff = (hh * 60 + mm) - now_mins
            if 5 <= diff <= 45:
                by_slot.setdefault(iv, []).append(q)

    if not by_slot:
        return

    state = json.load(open(STATE_FILE, "r")) if os.path.exists(STATE_FILE) else {}
    changed = False

    for slot, groups in sorted(by_slot.items()):
        key = f"{today_str}_{slot}"
        if state.get(key):
            continue
        hh, mm = map(int, slot.split(":"))
        mins_left = (hh * 60 + mm) - now_mins
        msg = (
            f"⏳ <b>Увага! Через {mins_left} хвилин (о {slot}) за графіком ДТЕК очікується відключення світла в таких групах:</b>\n\n"
            f"⚡ <b>{', '.join(groups)}</b>\n\n"
            f"Готуємося та заряджаємо гаджети! 🔋\n\n"
            f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: https://" + "t.me/nashe_verkhivtsevo"
        )
        send_telegram(msg)
        state[key] = True
        changed = True

    if changed:
        json.dump(state, open(STATE_FILE, "w"))

if __name__ == "__main__":
    main()
