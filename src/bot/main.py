"""Entry point: starts the Telegram bot.

Run from the project root with:
    python -m src.bot.main
"""
from __future__ import annotations

import logging

from telegram import BotCommand
from telegram.ext import Application, ApplicationBuilder

from src.bot import handlers
from src.core import config


# Shown in Telegram's "/" menu, so users can tap a command instead of typing it.
_MENU = [
    BotCommand("help", "मैं क्या कर सकता हूँ / What I can do"),
    BotCommand("addmed", "दवा जोड़ें / Add a medicine"),
    BotCommand("meds", "आपकी दवाइयाँ / Your medicines"),
    BotCommand("family", "परिवार जोड़ें / Link family for alerts"),
    BotCommand("cancel", "रोकें / Stop"),
]


async def _set_menu(app: Application) -> None:
    try:
        await app.bot.set_my_commands(_MENU)
    except Exception:
        logging.getLogger(__name__).warning("could not set the command menu", exc_info=True)


def _warm_factcheck() -> None:
    """Load the fact-check model in the background, so the first forward is fast."""
    import threading

    from src.helpers import factcheck

    def warm():
        log = logging.getLogger(__name__)
        try:
            if factcheck.available():
                factcheck.embed(["warm up"])
                log.info("fact-check database ready")
            else:
                log.warning("fact-check database not built yet: news forwards will get "
                            "\"couldn't verify\". Run scripts/fetch_factchecks_google_api.py "
                            "then scripts/build_factcheck_index.py")
        except Exception:
            log.warning("could not load the fact-check database", exc_info=True)

    threading.Thread(target=warm, daemon=True).start()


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
           .post_init(_set_menu)
           .build())
    handlers.register(app)
    _warm_factcheck()

    print("Saathi-Rakshak bot is running. Press Ctrl+C to stop.")
    # run_polling blocks here, asking Telegram for new messages in a loop.
    app.run_polling()


if __name__ == "__main__":
    main()
