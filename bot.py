import os
import re
import json
import urllib.request
from datetime import datetime, timedelta, timezone

BOT_TOKEN ="9246073509:AAEs4SESGrDjrUbCrfzwQvOMqhsYRt9G1II"
CHANNEL_ID = "@nashe_verkhivtsevo"
STATE_FILE = "state.json"

def get_kyiv_time():
    return datetime.now(timezone(timedelta(hours=2)))

def fetch_html(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def send_telegram(text):
    if not BOT_TOKEN:
        print("Нет BOT_TOKEN!")
        return
                url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"


    data = json.dumps({
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        print("Отправлено в Telegram:", resp.status)

def main():
    now = get_kyiv_time()
    target = now + timedelta(minutes=15)
    rounded_min = round(target.minute / 5) * 5
    if rounded_min == 60:
        return
    check_slot = f"{target.hour:02d}:{rounded_min:02d}"
    today_str = now.strftime("%Y-%m-%d")
    print(f"Проверка на {today_str}, целевое время отключения: {check_slot}")

    try:
                html = fetch_html("https://" + "alerts.energy/dnipropetrovska-oblast/dtek-oblenergo")

    except Exception as e:
        print("Ошибка загрузки страницы:", e)
        return

    clean_text = re.sub(r"<[^>]+>", " ", html)
    clean_text = re.sub(r"\s+", " ", clean_text)

    groups_to_warn = []
    for i in range(1, 19):
        group_name = f"{i}.1"
        pattern = rf"(?:Черга|Група|Queue)?\s*{i}\.1\b([\s\S]{{0,250}}?)(?=(?:Черга|Група|Queue)?\s*{i+1}\.1\b|ЦЕК|Укрзалізниця|$)"
        match = re.search(pattern, clean_text, re.IGNORECASE)
        if match:
            intervals = re.findall(r"\b\d{2}:\d{2}\s*[-–—]\s*\d{2}:\d{2}\b", match.group(1))
            for interval in intervals:
                start_time = re.split(r"[-–—]", interval)[0].strip()
                if start_time == check_slot:
                    groups_to_warn.append(group_name)
                    break

    if not groups_to_warn:
        print("На это время отключений нет.")
        return

    state = {}
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            state = {}

    alert_key = f"{today_str}_{check_slot}"
    if state.get(alert_key):
        print("Предупреждение для этого слота уже отправлено.")
        return

    msg = (
        f"⏳ <b>Увага! Через 15 хвилин (о {check_slot}) за графіком ДТЕК очікується відключення світла в таких групах:</b>\n\n"
        f"⚡ <b>{', '.join(groups_to_warn)}</b>\n\n"
        f"Готуємося та заряджаємо гаджети! 🔋\n\n"
        f"👉 Підписатися на НАШЕ ВЕРХІВЦЕВЕ: https://t.me"
    )
    send_telegram(msg)
    state[alert_key] = True
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)

if __name__ == "__main__":
    main()
    send_telegram("Тест")

