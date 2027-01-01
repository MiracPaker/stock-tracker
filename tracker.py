import json
import sys

from app.checker import check
from app.notifier import send

try:
    with open("state.json", encoding="utf-8") as file:
        state = json.load(file)
except (FileNotFoundError, json.JSONDecodeError):
    state = {}

results, errors = check()

for item in results:
    key = f"{item['url']}|{item['size']}"

    # Yalnızca "yok -> var" geçişinde bildirim gönder
    if item["instock"] and not state.get(key):
        if not send(f"🟢 STOĞA GİRDİ\n\n{item['name']}\n\nBeden: {item['size']}\n\n{item['url']}"):
            errors.append(f"{item['name']}: Telegram mesajı gönderilemedi")
            continue

    state[key] = item["instock"]
    print(item["name"], item["size"], "STOKTA" if item["instock"] else "yok")

with open("state.json", "w", encoding="utf-8") as file:
    json.dump(state, file, ensure_ascii=False, indent=2)

if errors:
    print("\n".join(errors))
    sys.exit(1)
