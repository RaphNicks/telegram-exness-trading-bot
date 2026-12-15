"""Official Bot API long polling with authorization before command dispatch."""
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

from .broker import BrokerError
from .ledger import recent_deals
from .reporting import account_deal_cashflow
from .strategies import describe

COMMANDS = "/start /status /account /markets /symbols /signals /scan /positions /performance /history /risk /settings /pause /resume /closeall /emergency /reconcile /help"


class TelegramAPI:
    def __init__(self, token):
        self.base = "https://api.telegram.org/bot" + token + "/"

    def call(self, method, **payload):
        request = urllib.request.Request(self.base + method,
                    data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                result = json.load(response)
            if not result.get("ok"):
                raise RuntimeError("Telegram API rejected request")
            return result["result"]
        except (urllib.error.URLError, ValueError):
            # Do not surface exception URLs: these contain the bot token.
            raise RuntimeError("Telegram transport failure") from None


class Controller:
    def __init__(self, settings, store, gate, broker=None, monitor=None):
        self.settings, self.store, self.gate, self.broker = settings, store, gate, broker
        self.monitor = monitor

    def handle(self, update):
        message = update.get("message", {})
        sender, chat = message.get("from", {}), message.get("chat", {})
        if (self.settings.owner_id <= 0 or sender.get("id") != self.settings.owner_id or
                chat.get("id") != self.settings.owner_id or chat.get("type") != "private"):
            return None  # No response or sensitive data for unauthorized accounts.
        text = message.get("text", "").strip().split()
        if not text:
            return None
        command = text[0].split("@")[0].lower()
        if len(text) != 1:
            return "Arguments are not supported. Risk settings require a reviewed local configuration change."
        if command == "/pause":
            self.gate.pause()
            return "Paused. Existing broker-held stops are unchanged. Automated position management is not implemented."
        if command == "/emergency":
            self.gate.emergency()
            return "EMERGENCY STOP recorded. Entries disabled. Positions preserved."
        if command == "/resume":
            return self.gate.resume()
        if command == "/closeall":
            return "Close-all disabled in this read-only milestone. No positions have been closed. Use MT5 for emergency manual closure."
        if command == "/reconcile":
            if not self.monitor:
                return "Broker monitor unavailable. Entries blocked; no reconciliation performed."
            result = self.monitor.tick(force=True)
            return self.observation_text() if result is not None else "Observation failed; positions unknown. Entries blocked."
        if command == "/markets":
            return self.markets_text()
        if command == "/signals":
            return "Forex strategy research is not approved. No executable signal scanner is active; no orders submitted."
        if command == "/account":
            if not self.broker:
                return "Account unknown: MT5 unavailable."
            a = self.broker.account()
            return (f"DEMO account | {a.currency}\nBalance {a.balance}; equity {a.equity}\n"
                    f"Margin {a.margin}; free margin {a.margin_free}\nEntries blocked. Login/server omitted.")
        if command in ("/scan", "/symbols"):

            if not self.broker:
                return "MT5 unavailable. No scan performed."
            results = self.broker.discover()
            self.store.event("discovery", {"symbols": [vars(r) for r in results]})
            selected = [r for r in results if r.market == 'forex' or (r.market == 'crypto' and self.settings.crypto.enabled)]
            return ("FOREX-FIRST discovery (no execution eligibility):\n" +
                    "\n".join(f"[{r.market}] {r.symbol}: {r.reason}" for r in selected) +
                    f"\nUnclassified/excluded other instruments: {sum(r.market == 'unknown' for r in results)}")[:3500]
        if command in ("/status", "/start"):
            status = "not connected"
            if self.broker:
                try:
                    a = self.broker.account()
                    status = f"DEMO | balance {a.balance} | equity {a.equity} {a.currency}"
                except BrokerError:
                    status = "unavailable; account and positions unknown"
            return f"DEMO ONLY / READ ONLY\nMT5: {status}\nEntries: BLOCKED\nEmergency: {self.store.get('emergency', False)}\nStrategy: unvalidated\n" + self.markets_text() + '\n' + self.observation_text() + '\n' + self.risk_text()
        if command == "/positions":
            if not self.broker:
                return "MT5 unavailable; positions unknown (not zero)."
            positions = self.broker.positions()
            return ("\n".join(f"{p.ticket} {p.symbol} volume={p.volume} SL={p.sl} TP={p.tp}" for p in positions) or "No bot-tagged positions in this read. Magic/comment tags do not prove ownership.")[:3500]
        if command == "/history":
            deals = recent_deals(self.store)
            if not deals:
                return "No deals in the observed local ledger. This does not prove no past account activity."
            return ("PRIVATE account deal observations, not completed bot trades (may be stale):\n" +
                "\n".join(f"ticket={d['ticket']} {d.get('symbol', '')} profit={d.get('profit', 0)} commission={d.get('commission', 0)} swap={d.get('swap', 0)} fee={d.get('fee', 0)}" for d in deals))[:3500]
        if command == "/performance":
            data = account_deal_cashflow(self.store)
            if data is None:
                return "No broker ledger observation yet; strategy performance unknown."
            lines = ['Observed deal cash components — separated markets, NOT strategy returns:']
            for market, group in data['groups'].items():
                lines.append(f"{market}: deals={group['deals']}, components={group['components']}, sum={group['sum_components']:.2f}")
            return '\n'.join(lines) + '\n' + data['scope'] + '\n' + data['coverage']
        if command == "/settings":
            return (self.markets_text() + '\n' + self.risk_text() + '\nInspectable research defaults:\n' +
                    json.dumps(describe(), indent=2))[:3500]
        if command == "/risk":
            return self.risk_text() + "\nInitial risk is locked to 1%; additional Forex portfolio caps require review. No execution approval."
        return COMMANDS

    def markets_text(self):
        lines = ['Primary market: FOREX. Crypto is optional/secondary.']
        for name in ('forex', 'crypto'):
            market = getattr(self.settings, name)
            lines.append(f"{name}: {'enabled' if market.enabled else 'disabled'} | research strategy={market.strategy} | timeframes={','.join(market.timeframes)}")
        return '\n'.join(lines) + '\nStrategies unapproved; settings changes require reviewed configuration/restart.'

    def observation_text(self):
        observation = self.store.get('reconciliation', {})
        when = observation.get('observed_at_utc')
        fresh = False
        if when and self.store.get('reconciliation_session_valid', False):
            age = (datetime.now(timezone.utc)-datetime.fromisoformat(when)).total_seconds()
            fresh = 0 <= age <= 45 and observation.get('observation_complete', False)
        return (f"Ledger: {'recent read-only observation' if fresh else 'unavailable/stale/unreconciled'}\n"
                f"Last observed: {when or 'never'}\n"
                f"All-account positions/orders: {observation.get('positions_all', '?')}/{observation.get('pending_orders_all', '?')}\n"
                f"Blockers: {', '.join(observation.get('blockers', [])) or 'state unknown'}")

    def risk_text(self):
        s = self.settings
        return (f"Demo risk/trade {s.risk_per_trade:.1%}; daily loss {s.daily_loss_limit:.1%}; "
                f"open risk {s.max_open_risk:.1%}; max positions {s.max_positions}; "
                f"per instrument {s.max_per_symbol}. " +
                "Risk approval UNAVAILABLE: observed stop-price risk excludes unverified costs; daily midnight baseline not verified.")
