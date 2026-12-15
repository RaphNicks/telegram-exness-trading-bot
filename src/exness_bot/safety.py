class SafetyGate:
    def __init__(self, store):
        self.store = store

    def pause(self):
        self.store.set("paused", True)
        self.store.event("pause", {})

    def emergency(self):
        self.store.set("emergency", True)
        self.pause()
        self.store.event("emergency_stop", {"positions_preserved": True})

    def resume(self):
        # No strategy has passed validation; neither chat nor configuration can bypass this.
        self.pause()
        return "Resume blocked: strategy approval, broker reconciliation and demo verification are incomplete."

    def submit(self, *args, **kwargs):
        raise RuntimeError("Execution disabled: no validated strategy or verified demo integration")
