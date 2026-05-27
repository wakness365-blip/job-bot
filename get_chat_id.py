import os
import sys

import requests
from dotenv import load_dotenv


def main() -> int:
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN is missing. Add it to .env first.", file=sys.stderr)
        return 1

    url = f"https://api.telegram.org/bot{token}/getUpdates"

    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"Could not call Telegram getUpdates: {error}", file=sys.stderr)
        if getattr(error, "response", None) is not None:
            print(f"Telegram response: {error.response.text}", file=sys.stderr)
        return 1

    updates = response.json().get("result", [])
    chat_ids = []

    for update in updates:
        message = update.get("message") or update.get("edited_message")
        if not message:
            continue

        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        if chat_id is not None and chat_id not in chat_ids:
            chat_ids.append(chat_id)

    if not chat_ids:
        print("No chat_id found yet.")
        print("Open Telegram, send /start to your bot, then run this script again.")
        return 1

    print("Found chat_id values:")
    for chat_id in chat_ids:
        print(chat_id)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
