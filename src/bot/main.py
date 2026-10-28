"""Entry point: starts the Telegram bot.

Run from the project root with:
    python -m src.bot.main
"""
from __future__ import annotations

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

    app = ApplicationBuilder().token(config.TELEGRAM_BOT_TOKEN).build()
    handlers.register(app)

    print("Saathi-Rakshak bot is running. Press Ctrl+C to stop.")
    # run_polling blocks here, asking Telegram for new messages in a loop.
    app.run_polling()


if __name__ == "__main__":
    main()
