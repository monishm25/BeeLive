import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"), override=True)

token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

if not token or not chat_id:
    raise SystemExit(
        "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in backend/.env."
    )

payload = {
    "chat_id": chat_id,
    "text": (
        "BeeLive connection test successful.\n"
        "Your backend can send Telegram notifications."
    ),
}

request = Request(
    f"https://api.telegram.org/bot{token}/sendMessage",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

try:
    with urlopen(request, timeout=15) as response:
        result = json.load(response)

    if result.get("ok"):
        print("SUCCESS: Check your Telegram bot chat.")
    else:
        print("Telegram did not confirm delivery.")

except HTTPError as error:
    explanations = {
        400: "Check TELEGRAM_CHAT_ID.",
        401: "Check the replacement bot token.",
        403: "Open your bot, unblock it if necessary, and press Start.",
        429: "Too many requests. Wait before trying again.",
    }

    print(
        f"Telegram HTTP {error.code}: "
        + explanations.get(error.code, "Telegram request failed.")
    )

except (URLError, TimeoutError):
    print("Cannot reach Telegram. Check your internet connection.")