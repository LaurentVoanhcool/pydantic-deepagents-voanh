"""Pool de cles Agnes AI avec RPM individuel par cle et rotation sur 429."""
import asyncio, json, time, os
from dataclasses import dataclass, field

KEYS_FILE = os.path.join(os.path.dirname(__file__), "..", ".voanh", "keys.json")

@dataclass
class KeyState:
    key: str
    account: str = ""          # nom du compte, 2 cles du meme compte partagent le quota
    rpm: int = 30              # RPM Agnes gratuit : 30 / compte
    model_default: str = "agnes-2.5-flash"
    enabled: bool = True
    # etat runtime
    window_start: float = field(default_factory=time.monotonic)
    used: int = 0
    cooldown_until: float = 0.0   # saturation 429
    total_calls: int = 0
    total_429: int = 0

class KeyPool:
    def __init__(self):
        self.keys: dict[str, KeyState] = {}
        self._lock = asyncio.Lock()
        self.load()

    def load(self):
        if os.path.exists(KEYS_FILE):
            with open(KEYS_FILE, encoding="utf-8") as f:
                for entry in json.load(f):
                    self.keys[entry["key"]] = KeyState(**entry)

    async def save(self):
        os.makedirs(os.path.dirname(KEYS_FILE), exist_ok=True)
        data = [ {k: v for k, v in s.__dict__.items()
                  if k not in ("window_start", "used", "cooldown_until")}
                 for s in self.keys.values() ]
        with open(KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def add_key(self, key: str, account: str = "", rpm: int = 30):
        self.keys[key] = KeyState(key=key, account=account or key[:8], rpm=rpm)

    def remove_key(self, key: str):
        self.keys.pop(key, None)

    def _refresh_window(self, s: KeyState):
        now = time.monotonic()
        if now - s.window_start >= 60.0:      # nouvelle minute -> reset du quota
            s.window_start, s.used = now, 0

    async def acquire(self, model: str = "agnes-2.5-flash") -> KeyState:
        """Reserve une requete sur la cle la moins chargee et dispo.
        Leve RuntimeError si toutes les cles sont saturees."""
        async with self._lock:
            now = time.monotonic()
            for s in self.keys.values():
                self._refresh_window(s)
            # deux cles du meme compte Agnes partagent le meme quota de RPM
            by_account: dict[str, int] = {}
            for s in self.keys.values():
                if s.enabled:
                    by_account[s.account] = by_account.get(s.account, 0) + s.used
            candidates = [s for s in self.keys.values()
                          if s.enabled and s.cooldown_until < now
                          and by_account[s.account] + 1 <= s.rpm]
            if not candidates:
                raise RuntimeError("Toutes les cles sont saturees (RPM/429). Reessaie dans quelques secondes.")
            best = min(candidates, key=lambda s: (s.used, s.total_calls))
            best.used += 1
            best.total_calls += 1
            return best

    async def report_429(self, s: KeyState):
        """Cle saturee : cooldown jusqu'a la fin de la minute glissante."""
        async with self._lock:
            s.total_429 += 1
            s.used = s.rpm          # sature le compte
            if s.window_start > time.monotonic() - 60:
                s.cooldown_until = s.window_start + 60.0
            else:
                s.cooldown_until = time.monotonic() + 60.0

    async def report_success(self, s: KeyState):
        pass  # le compteur a deja ete incremente dans acquire()

    def status(self) -> list[dict]:
        now = time.monotonic()
        return [ {
            "account": s.account, "rpm": s.rpm, "used": s.used,
            "enabled": s.enabled, "cooling": s.cooldown_until > now,
            "total_calls": s.total_calls, "total_429": s.total_429,
            "model": s.model_default,
        } for s in self.keys.values() ]

pool = KeyPool()
