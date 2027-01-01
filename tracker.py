import json
import os
import sys

from app.checker import check
from app.notifier import send

try:
    with open("state.json", encoding="utf-8") as file:
        state = json.load(file)
except (FileNotFoundError, json.JSONDecodeError):
    state = {}

results, errors = check()
report = []

for item in results:
    key = f"{item['url']}|{item['size']}"
    status = "🟢 STOKTA" if item["instock"] else "🔴 stokta yok"
    report.append(f"{status} - {item['name']} ({item['size']})\n{item['url']}\n")
    print(report[-1])

    # Yalnızca "yok -> var" geçişinde bildirim gönder
    if item["instock"] and not state.get(key):
        if not send(f"🟢 STOĞA GİRDİ\n\n{item['name']}\n\nBeden: {item['size']}\n\n{item['url']}"):
            errors.append(f"{item['name']}: Telegram mesajı gönderilemedi")
            continue

    state[key] = item["instock"]

# Elle çalıştırınca (Run workflow) özet rapor gönder
if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
    lines = report + [f"⚠️ {error}"[:200] for error in errors]
    if not send("Kontrol sonucu\n\n" + "\n".join(lines)):
        errors.append("Özet mesajı Telegram'a gönderilemedi")

with open("state.json", "w", encoding="utf-8") as file:
    json.dump(state, file, ensure_ascii=False, indent=2)

if errors:
    print("\n".join(errors))
    sys.exit(1)
