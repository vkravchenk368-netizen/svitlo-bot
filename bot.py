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

def get_schedules():
    # Источник 1: GitHub-зеркало официальных графиков ДТЭК Днепропетровской области (открытый JSON)
    urls = [
        "https://" + "https://githubusercontent.com",
        "https://" + "https://githubusercontent.com"
    ]
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
            data = json.loads(raw)
            print("Успешно загружен JSON из:", u)
            return data
        except Exception as e:
            print("Не удалось загрузить", u, e)
    return None

def main():
    now = datetime.now(timezone(timedelta(hours=2)))
    today_str = now.strftime("%Y-%m-%d")
    now_mins = now.hour * 60 + now.minute
    print(f"Текущее время (Киев): {now.strftime('%H:%M')} ({today_str})")

    data = get_schedules()
    if not data:
        print("Не удалось получить данные ни из одного источника.")
        return

    # Разбираем расписание на сегодня из JSON
    by_slot = {}
    fact = data.get("fact", {}).get("data", {})
    # Берем сегодняшнюю метку времени (начало суток по Киеву)
    today_ts = None
    for ts_key in fact.keys():
        dt = datetime.fromtimestamp(int(ts_key), timezone(timedelta(hours=2)))
        if dt.strftime("%Y-%m-%d") == today_str:
            today_ts = ts_key
            break

    if not today_ts and fact:
        today_ts = sorted(fact.keys())[-1]

    if today_ts:
        day_data = fact[today_ts]
        for group_key, hours_map in day_data.items():
            # Очищаем имя группы (например GPV1.1 -> 1.1)
            q = re.sub(r"[^0-9.]", "", group_key)
            if not q:
                continue
            # Проверяем переход со света (yes) на отключение (no / maybe / first / second)
            for h in range(1, 25):
                val = str(hours_map.get(str(h), "yes"))
                prev_val = str(hours_map.get(str(h - 1), "yes")) if h > 1 else "yes"
                start_min = None
                # Час h в формате ДТЭК означает интервал с (h-1):00 до h:00
                if val in ("no", "first") and prev_val not in ("no", "second"):
                    start_min = (h - 1) * 60
                elif val == "second":
                    start_min = (h - 1) * 60 + 30
                if start_min is not None:
                    diff = start_min - now_mins
                    slot_str = f"{start_min // 60:02d}:{start_min % 60:02d}"
                    print(f"Группа {q}: найдено отключение в {slot_str} (через {diff} мин)")
                    if 5 <= diff <= 45:
                        by_slot.setdefault(slot_str, []).append(q)

    if not by_slot:
        print("Нет отключений в ближайшие 5-45 минут.")
        return

    state = json.load(open(STATE_FILE, "r")) if os.path.exists(STATE_FILE) else {}
    changed = False

    for slot, groups in sorted(by_slot.items()):
        groups = sorted(set(groups), key=lambda x: [int(p) for p in x.split(".") if p.isdigit()])
        key = f"{today_str}_{slot}"
        if state.get(key):
            print(f"Для слота {slot} уже отправляли.")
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
        print(f"ОТПРАВЛЕНО в канал для {slot}: {groups}")
        state[key] = True
        changed = True

    if changed:
        json.dump(state, open(STATE_FILE, "w"))

if __name__ == "__main__":
    main()
