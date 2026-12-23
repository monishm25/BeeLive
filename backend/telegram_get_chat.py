import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"), override=True)

token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

if not token or token == "YOUR_NEW_TOKEN":
    raise SystemExit("Set TELEGRAM_BOT_TOKEN in backend/.env first.")

url = f"https://api.telegram.org/bot{token}/getUpdates"

try:
    with urlopen(url, timeout=15) as response:
        result = json.load(response)
except HTTPError as error:
    raise SystemExit(
        f"Telegram returned HTTP {error.code}. "
        "Check your token and bot configuration."
    )
except (URLError, TimeoutError):
    raise SystemExit("Cannot reach Telegram. Check your internet connection.")

chats = {}

for update in result.get("result", []):
    chat = update.get("message", {}).get("chat", {})

    if chat.get("type") == "private":
        chats[chat["id"]] = (
            chat.get("username")
            or chat.get("first_name")
            or "Private chat"
        )

if not chats:
    print("No chat found. Send Hello BeeLive to your bot and run again.")
else:
    for chat_id, name in chats.items():
        print(f"Chat: {name} | Chat ID: {chat_id}")