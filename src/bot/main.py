"""Entry point: starts the Telegram bot.

Run from the project root with:
    python -m src.bot.main
"""
from __future__ import annotations

import logging

from telegram.ext import ApplicationBuilder

from src.bot import handlers
from src.core import config


def main() -> None:
    if not config.is_configured():
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is missing.\n"
            "Fix: copy .env.example to .env and paste your BotFather token:\n"
            "    cp .env.example .env"
        )

    # Show errors in the terminal; keep the HTTP library quiet otherwise.
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # concurrent_updates: handle several messages at once, so one slow Claude
    # check doesn't make every other message wait. Longer timeouts: a slow
    # network to Telegram must not turn into "couldn't read that".
    app = (ApplicationBuilder().token(config.TELEGRAM_BOT_TOKEN)
           .concurrent_updates(True)
           .connect_timeout(15).read_timeout(30).write_timeout(30)
           .build())
    handlers.register(app)

    print("Saathi-Rakshak bot is running. Press Ctrl+C to stop.")
    # run_polling blocks here, asking Telegram for new messages in a loop.
    app.run_polling()


if __name__ == "__main__":
    main()
