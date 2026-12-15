import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import signal
import threading

from .config import Settings
from .storage import Store
from .migrations import SCHEMA_VERSION
from .broker import MT5Broker, BrokerError
from .ledger import Reconciler, local_report
from .monitor import BrokerMonitor
from .data_engine import MarketRecorder
from .reporting import export_ledger
from .safety import SafetyGate
from .telegram import Controller, TelegramAPI


def main():
    parser = argparse.ArgumentParser(description='Demo-only, read-only Exness application')
    parser.add_argument('command', choices=('check', 'strategies', 'mt5-check', 'reconcile-check', 'capture-market', 'ledger-report', 'ledger-export', 'run', 'backup'))
    args = parser.parse_args()
    try:
        settings = Settings.from_env()
    except (ValueError, TypeError):
        parser.exit(1, 'Invalid private environment configuration. Live trading is prohibited.\n')
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler(
        settings.state_dir / 'application.log', maxBytes=2_000_000, backupCount=5)],
        format='%(asctime)s %(levelname)s %(message)s')
    lock = settings.state_dir / 'process.lock'
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        parser.exit(1, 'State directory locked. Verify no process is running before removing a stale process.lock.\n')
    store = broker = None
    try:
        os.write(descriptor, str(os.getpid()).encode())
        store = Store(settings.state_dir / 'bot.db')
        gate = SafetyGate(store)
        if args.command == 'check':
            integrity = store.db.execute('PRAGMA integrity_check').fetchone()[0]
            if integrity != 'ok' or store.db.execute('PRAGMA foreign_key_check').fetchall():
                raise RuntimeError('SQLite integrity check failed')
            print(json.dumps({'startup': 'ok', 'schema': SCHEMA_VERSION, 'database_integrity': integrity,
                              'mode': 'demo-read-only', 'primary_market': 'forex', 'forex_enabled': settings.forex.enabled,
                              'crypto_enabled': settings.crypto.enabled, 'risk_per_trade': settings.risk_per_trade, 'entries': 'blocked', 'mt5': 'not verified'}))
            return
        if args.command == 'strategies':
            from .strategies import describe
            print(json.dumps(describe(), indent=2, allow_nan=False))
            return
        if args.command == 'backup':
            path = settings.state_dir / ('backup-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.db')
            store.backup(path)
            print('Local SQLite backup created. Protect it with Windows ACLs and disk encryption.')
            return
        if args.command == 'ledger-report':
            print(json.dumps(local_report(store), indent=2, allow_nan=False))
            return
        if args.command == 'ledger-export':
            folder = export_ledger(store, settings.state_dir / 'reports')
            print('PRIVATE ledger export:', folder)
            return
        if os.name != 'nt':
            raise RuntimeError('MT5 integration requires Windows and an installed official MT5 terminal')
        import MetaTrader5 as mt5
        broker = MT5Broker(mt5, settings)
        if args.command in ('mt5-check', 'reconcile-check', 'capture-market'):
            broker.connect()
            if args.command == 'mt5-check':
                account = broker.account()
                print(json.dumps({'environment': 'DEMO', 'currency': account.currency, 'primary_market': 'forex',
                    'discovery': [asdict(r) for r in broker.discover()]}, indent=2))
            else:
                observation = Reconciler(broker, store, settings).run()
                if args.command == 'capture-market':
                    observation = MarketRecorder(broker, store).capture()
                print(json.dumps(observation, indent=2, allow_nan=False))
            return
        if (settings.state_dir / 'stop.request').exists():
            raise RuntimeError('A stop request exists; use the explicit Windows start wrapper to clear it')
        if not settings.token or settings.owner_id <= 0:
            raise RuntimeError('Set private Telegram token and numeric owner ID in environment')
        bound_owner = store.get('telegram_owner_id')
        if bound_owner is not None and bound_owner != settings.owner_id:
            raise RuntimeError('State directory belongs to a different Telegram owner')
        store.set('telegram_owner_id', settings.owner_id)
        api = TelegramAPI(settings.token)
        # Verify the real token before entering polling. Never print its URL or response.
        identity = api.call('getMe')
        bound_bot = store.get('telegram_bot_id')
        if bound_bot is not None and bound_bot != identity['id']:
            raise RuntimeError('State directory belongs to a different Telegram bot')
        store.set('telegram_bot_id', identity['id'])
        monitor = BrokerMonitor(broker, store, settings)
        recorder = MarketRecorder(broker, store)
        next_market_capture = 0
        import time
        controller = Controller(settings, store, gate, broker, monitor)
        stop = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        offset = store.get('telegram_offset', 0)
        initial = api.call('getUpdates', offset=-1, timeout=0, allowed_updates=['message'])
        if initial:
            offset = initial[-1]['update_id']+1
        store.notify('startup', 'Started: DEMO read-only. Entries blocked; broker state must be observed. /help')
        failures = 0
        while not stop.is_set():
            if (settings.state_dir / 'stop.request').exists():
                stop.set()
                break
            observation = monitor.tick()
            if observation is not None and time.monotonic() >= next_market_capture:
                try:
                    recorder.capture()
                except Exception as exc:
                    store.set('market_observation', {'available': False, 'failure_class': type(exc).__name__})
                    logging.warning('Market metadata observation failed (%s); entries blocked', type(exc).__name__)
                next_market_capture = time.monotonic()+300
            try:
                store.deliver_notifications(api, settings.owner_id)
                updates = api.call('getUpdates', offset=offset, timeout=10, allowed_updates=['message'])
                for update in updates:
                    if stop.is_set():
                        break
                    offset = update['update_id']+1
                    store.set('telegram_offset', offset)
                    try:
                        response = controller.handle(update)
                    except Exception:
                        gate.pause()
                        store.event('command_failure', {'entries': 'blocked'})
                        response = 'Operation failed; entries remain blocked. Check local terminal and ledger health.'
                    if response:
                        # Queue replies too: retries affect messages, never broker requests.
                        store.notify('command_response', response)
                store.deliver_notifications(api, settings.owner_id)
                failures = 0
                store.set('health', {'polling': 'ok', 'time': datetime.now(timezone.utc).isoformat()})
                day = datetime.now(timezone.utc).date().isoformat()
                if store.get('last_backup_day') != day:
                    backup_dir = settings.state_dir / 'backups'
                    backup_dir.mkdir(exist_ok=True)
                    store.backup(backup_dir / ('bot-'+day+'.db'))
                    store.set('last_backup_day', day)
            except Exception:
                gate.pause()
                failures += 1
                logging.error('Polling/notification/backup operation failed; entries blocked (details redacted)')
                stop.wait(min(60, 2**min(failures, 6)))
    except BrokerError as exc:
        # BrokerError messages are controlled local strings, never token URLs or passwords.
        logging.error('Read-only broker check refused; entries blocked')
        parser.exit(1, f'Read-only broker check refused: {exc}\n')
    except KeyboardInterrupt:
        print('Stopped. Positions unchanged; entries blocked.')
    except Exception as exc:
        logging.error('Application stopped (%s); details redacted', type(exc).__name__)
        parser.exit(1, f'Application stopped ({type(exc).__name__}). Check private environment and terminal configuration.\n')
    finally:
        try:
            if broker:
                broker.shutdown()
        finally:
            try:
                if store:
                    try:
                        store.set('reconciliation_session_valid', False)
                        store.event('shutdown', {'entries': 'blocked'})
                    finally:
                        store.close()
            finally:
                os.close(descriptor)
                lock.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
