import argparse
from dataclasses import asdict
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import signal
import threading
from datetime import datetime, timezone

from .config import Settings
from .storage import Store
from .broker import MT5Broker
from .safety import SafetyGate
from .telegram import Controller, TelegramAPI


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("check", "mt5-check", "run", "backup"))
    args = parser.parse_args()
    settings = Settings.from_env()
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler(
        settings.state_dir / "application.log", maxBytes=2_000_000, backupCount=5)],
        format="%(asctime)s %(levelname)s %(message)s")
    # Prevent two local pollers from operating on the same state directory.
    lock = settings.state_dir / "process.lock"
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        parser.exit(1, "State directory is locked. Verify no process is running before removing a stale process.lock.\n")
    os.write(descriptor, str(os.getpid()).encode())
    store = broker = None
    try:
        store = Store(settings.state_dir / "bot.db")
        gate = SafetyGate(store)
        if args.command == "check":
            print(json.dumps({"startup": "ok", "schema": 1, "mode": "demo-read-only", "entries": "blocked", "mt5": "not verified"}))
            return
        if args.command == "backup":
            path = settings.state_dir / ("backup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + ".db")
            store.backup(path)
            print("Local SQLite backup created. Protect it with Windows ACLs and disk encryption.")
            return
        if os.name == "nt":
            import MetaTrader5 as mt5
            broker = MT5Broker(mt5, settings)
            broker.connect()
        elif args.command == "mt5-check":
            raise RuntimeError("Actual MT5 integration requires Windows and the installed MT5 terminal")
        if args.command == "mt5-check":
            account = broker.account()
            print(json.dumps({"environment": "DEMO", "currency": account.currency,
                "discovery": [asdict(r) for r in broker.discover()]}, indent=2))
            return
        if not settings.token or settings.owner_id <= 0:
            raise RuntimeError("Set a private Telegram token and numeric owner ID in environment variables")
        api = TelegramAPI(settings.token)
        controller = Controller(settings, store, gate, broker)
        stop = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        offset = store.get("telegram_offset", 0)
        # Fetch only fresh commands after a restart; do not replay queued admin messages.
        initial = api.call("getUpdates", offset=-1, timeout=0, allowed_updates=["message"])
        if initial:
            offset = initial[-1]["update_id"] + 1
        api.call("sendMessage", chat_id=settings.owner_id, text="Started: DEMO read-only. Entries blocked. /help")
        failures = 0
        while not stop.is_set():
            try:
                updates = api.call("getUpdates", offset=offset, timeout=25, allowed_updates=["message"])
                for update in updates:
                    # Persist consumption before handling: never replay an administrative action.
                    offset = update["update_id"] + 1
                    store.set("telegram_offset", offset)
                    try:
                        response = controller.handle(update)
                    except Exception:
                        gate.pause()
                        store.event("command_failure", {"entries": "blocked"})
                        response = "Operation failed; entries remain blocked. Check local MT5 connection."
                    if response:
                        api.call("sendMessage", chat_id=settings.owner_id, text=response)
                failures = 0
                store.set("health", {"polling": "ok", "time": datetime.now(timezone.utc).isoformat()})
            except Exception:
                gate.pause()
                failures += 1
                logging.error("Polling failed; entries blocked (exception details redacted)")
                stop.wait(min(60, 2 ** min(failures, 6)))
    except Exception as exc:
        logging.error("Application stopped (%s); details redacted", type(exc).__name__)
        parser.exit(1, f"Application stopped ({type(exc).__name__}). Check private environment and terminal configuration.\n")
    finally:
        if broker:
            broker.shutdown()
        if store:
            store.event("shutdown", {"entries": "blocked"})
            store.close()
        os.close(descriptor)
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
