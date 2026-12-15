"""Serialized, read-only connection recovery and broker observations."""
from datetime import datetime, timezone
import logging
import time

from .ledger import Reconciler


class BrokerMonitor:
    def __init__(self, broker, store, settings, interval=15):
        self.broker, self.store = broker, store
        self.reconciler = Reconciler(broker, store, settings)
        self.interval = interval
        self.next_attempt = 0
        self.connected = False
        self.failures = 0

    def tick(self, force=False):
        if not force and time.monotonic() < self.next_attempt:
            return None
        try:
            if not self.connected:
                self.broker.connect()
            previous = self.store.get('broker_health', {}).get('state')
            result = self.reconciler.run()
            self.connected = True
            self.failures = 0
            self.next_attempt = time.monotonic()+self.interval
            self.store.set('broker_health', {'state': 'observed', 'at': datetime.now(timezone.utc).isoformat()})
            if previous != 'observed':
                self.store.notify('broker_observation_restored',
                    'MT5 read-only observation available. DEMO only; entries remain BLOCKED. No positions were modified.')
            if any(result['changes'].values()):
                self.store.notify('broker_positions_changed',
                    f"Broker state change observed: {result['changes']}. Includes external positions/orders; ownership is not approved. Entries blocked.")
            return result
        except Exception as exc:
            self.connected = False
            self.failures += 1
            self.next_attempt = time.monotonic()+min(120, 5*2**min(self.failures, 5))
            previous = self.store.get('broker_health', {}).get('state')
            self.store.set('paused', True)
            self.store.set('reconciliation_session_valid', False)
            self.store.set('broker_health', {'state': 'unavailable', 'at': datetime.now(timezone.utc).isoformat(),
                                           'failure_class': type(exc).__name__})
            if previous != 'unavailable':
                self.store.event('broker_observation_unavailable', {'failure_class': type(exc).__name__})
                self.store.notify('broker_observation_unavailable',
                    'MT5 read-only observation unavailable. Entries BLOCKED; positions are unknown, not zero. Check the local terminal.')
            logging.warning('Broker observation failed (%s); entries blocked', type(exc).__name__)
            # Terminal reads may safely be retried; no order request exists here.
            return None
