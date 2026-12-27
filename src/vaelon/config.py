"""Configuration. Secrets are NEVER stored here - only read from environment variables."""
from __future__ import annotations

import json
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

LEGACY_NAME = "ultron"  # working title of the private builds made before the first public release


def _home() -> Path:
    """Where Vaelon keeps its data (VAELON_HOME overrides). Data written by a private pre-release build lives in the
    old folder: it is moved here once, as it is - nothing inside is changed or re-encrypted, so keys, memory and
    history keep working. If the old folder is in use right now, Vaelon keeps working there and tries again later."""
    explicit = os.environ.get("VAELON_HOME") or os.environ.get(LEGACY_NAME.upper() + "_HOME")
    if explicit:
        return Path(explicit)
    new, old = Path.home() / ".vaelon", Path.home() / ("." + LEGACY_NAME)
    if not new.exists() and old.is_dir():
        try:
            old.rename(new)
        except OSError:
            return old
    return new


HOME = _home()


# Settings that decide where your text goes and what may run without asking. config.json is a plain file: anything
# that can write it could send every prompt to its own server (base_url) or open all folders. Vaelon keeps a SEALED copy
# of these (vault) - written only by Vaelon's own save. A value changed in the file by something else is not used:
# the last trusted value is, and the owner is told (Settings banner; `vaelon config confirm` accepts the file).
GUARDED = ("provider", "base_url", "api_key_env", "allowed_roots", "auto_approve", "output_dir", "api_port", "fallbacks",
           "telegram_allowed_chats", "smtp_host", "smtp_port", "imap_host")  # the mail servers get the mail password
ALERTS: list[str] = []  # guarded fields that were changed outside Vaelon (shown to the owner)
# Settings that mean something only together: a save that changes one writes the whole group (never the model of one
# provider next to the address of another).
TOGETHER = (("provider", "base_url", "model", "api_key_env"), ("smtp_host", "smtp_port", "imap_host"))

LOCK_WAIT = 10.0  # seconds a save waits for another program; a save itself takes milliseconds
_lock = threading.RLock()
_depth = 0  # how many `changing` blocks this thread is in (only the thread that holds _lock looks at it)


@contextmanager
def changing(must: bool = True, wait: float | None = None):
    """Hold this while config.json and its seal are read or written together: they are two files, and between the two
    writes they do not match. It holds back the other threads and, through config.lock, the other programs (the app and
    `vaelon config`). When another program does not let go, a save fails; a load (`must=False`) goes on without it."""
    global _depth
    with _lock:
        f = _lock_programs(must, LOCK_WAIT if wait is None else min(wait, LOCK_WAIT)) if _depth == 0 else None
        _depth += 1
        try:
            yield
        finally:
            _depth -= 1
            if f:
                f.close()


def _lock_programs(must: bool, wait: float):
    from .security import vault

    f = None
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        f = (HOME / "config.lock").open("ab")
        vault.lock_file(f, wait)
    except TimeoutError:
        f.close()
        if must:
            raise TimeoutError("another program is changing the settings, so nothing was saved") from None
        return None
    except OSError:
        pass  # a folder that cannot be written: the lock between the threads still holds
    return f


def _patient(read):
    """On Windows a file cannot be read for a moment while something replaces it: that is not a missing file."""
    for _ in range(5):
        try:
            return read()
        except PermissionError:
            time.sleep(0.02)
    return read()


def _guard_read() -> dict | None:
    try:
        from .security import vault

        raw = _patient(lambda: vault.read_secret("config_guard"))
        return json.loads(raw) if raw else None
    except Exception:
        return None


def guard_seal(data: dict) -> bool:
    """Remember the security settings as Vaelon itself wrote them (or as the owner confirmed them). False: it failed."""
    try:
        from .security import vault

        vault.write_secret("config_guard", json.dumps({k: data.get(k) for k in GUARDED}, sort_keys=True).encode())
        return True
    except Exception:
        return False


@dataclass
class Config:
    provider: str = "ollama"  # ollama | openai | anthropic | mock
    model: str = "qwen3:4b-instruct"  # = providers.PRESETS["local"]["model"] (what the setup offers to download)
    base_url: str = ""
    address_as: str = "Boss"
    language: str = "auto"  # reply in the user's language
    allowed_roots: list = field(default_factory=lambda: [str(Path.home())])
    redact_outbound: bool = True  # scrub secrets before text leaves the machine
    auto_approve: list = field(default_factory=list)  # tools that skip confirmation (never when tainted)
    telegram_allowed_chats: list = field(default_factory=list)
    wake_word: str = "vaelon"
    whisper_model: str = "small"
    max_steps: int = 12
    smtp_host: str = ""
    smtp_port: int = 587
    imap_host: str = ""
    fallbacks: list = field(default_factory=list)  # e.g. [{"provider":"ollama","model":"llama3.2"}]
    max_context_chars: int = 60000
    num_ctx: int = 4096  # model context window; smaller = less RAM, faster on weak PCs
    max_tokens: int = 400  # hard cap on answer length (stops rambling, saves time)
    voice_en: str = "alan"  # English voice: alan (British, Jarvis-like) | ryan (American)
    auto_learn: bool = True  # after multi-step tasks, save reusable skills and lessons (never on tainted turns)
    study_topics: list = field(default_factory=lambda: [
        "fast local llm agent tool calling", "python windows desktop automation", "prompt injection defense"])
    vision_model: str = "gemma3:4b"  # local Ollama model used to see the screen / images
    voice_effect: float = 0.6  # 0 = clean voice, 1 = very metallic Vaelon
    api_port: int = 8765  # local API for the Orb UI / phone bridge (127.0.0.1 only)
    voice: dict = field(default_factory=dict)  # Voice Designer profile: {"preset": "vaelon", "pitch": 0.9, ...}
    tts_engine: str = "auto"  # auto (piper -> windows) | piper | sapi | elevenlabs (cloud, opt-in)
    elevenlabs_voice: str = ""  # ElevenLabs voice id (your own designed voice); empty = a stock voice
    elevenlabs_model: str = "eleven_flash_v2_5"  # cheaper (0.5-1 credit/char) and faster than eleven_multilingual_v2
    stt_engine: str = "auto"  # microphone: auto (local whisper, else Groq if it is your provider) | local | groq
    elevenlabs_monthly_chars: int = 8000  # Vaelon's own cap per calendar month; then it switches to the local voice
    api_key_env: str = ""  # name of the key for the cloud model, e.g. GROQ_API_KEY (stored with `vaelon key set`)
    live_model: str = "gemini-3.1-flash-live-preview"  # Gemini Live model for real-time voice (opt-in)
    live_voice: str = "Charon"  # one of Google's built-in Live voices
    vision_cloud_model: str = ""  # cloud model that looks at pictures; empty = the known one for your provider
    output_dir: str = ""  # where created files go; empty = ~/Documents/Vaelon
    update_check: bool = False  # ask GitHub once a day whether a newer Vaelon exists (off until the user turns it on)
    ui_lang: str = "en"  # the app's interface language (en | bg | de): notifications use it; answers follow the user
    setup_done: bool = False  # the first-run setup in the app was finished (or skipped)
    profiles: list = field(default_factory=list)  # optional focus: business, learning, coding, creator, life (focus.py)
    use_for: str = "personal"  # personal | business: which money tools the app shows (usefor.py); shows and hides only
    home_money: str = "auto"  # household money in personal use: auto (when there is such data) | on | off
    attachments_days: int = 0  # delete attached files older than this many days (attachments.KEEP_DAYS); 0 = never

    @property
    def is_local(self) -> bool:
        if self.provider in ("ollama", "mock") and not self.base_url:
            return True
        from urllib.parse import urlparse

        try:
            host = (urlparse(self.base_url or "").hostname or "").lower()
        except ValueError:
            return False
        return host in ("localhost", "127.0.0.1", "::1")  # "https://localhost.evil.com" is NOT local

    @staticmethod
    def path() -> Path:
        return HOME / "config.json"

    def __setattr__(self, name: str, value) -> None:
        """Remember which settings were chosen on this object since it was loaded or saved (see `save`). A new set every
        time: a copy.copy of the settings must not mark anything on the original."""
        object.__setattr__(self, name, value)
        self.__dict__["_chosen"] = self.__dict__.get("_chosen", frozenset()) | {name}

    @classmethod
    def _file(cls) -> dict:
        """What is in config.json now ({}: nothing, or it cannot be read)."""
        try:
            data = json.loads(_patient(lambda: cls.path().read_text("utf-8")))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @classmethod
    def _tidy(cls, data: dict) -> dict:
        """The settings of a file as this version understands them (not the guard: see `load` and `save`)."""
        data = dict(data)
        if data and "setup_done" not in data:
            data["setup_done"] = True  # settings from before the first-run setup existed: already set up
        if data.get("wake_word") == LEGACY_NAME:  # settings saved by a pre-release build
            data["wake_word"] = "vaelon"
        if isinstance(data.get("voice"), dict) and data["voice"].get("preset") == LEGACY_NAME:
            data["voice"] = {**data["voice"], "preset": "vaelon"}
        for f in fields(cls):  # an on/off setting is true/false (or 1/0); anything else ("no", "false") -> its default
            v = data.get(f.name)
            if f.type in ("bool", bool) and f.name in data and not isinstance(v, bool):
                data[f.name] = bool(v) if type(v) is int and v in (0, 1) else f.default
        return data

    @classmethod
    def load(cls) -> "Config":
        data = {}
        if cls.path().exists():
            with changing(must=False, wait=1.0):
                data = cls._trusted(cls._tidy(cls._file()))
        from . import usefor

        if data.get("use_for") not in usefor.USES:  # settings from before it existed: look at the data once
            data["use_for"] = cls._write_down(usefor.start())
        if data.get("home_money") not in usefor.HOME_MONEY:
            data["home_money"] = "auto"
        names = {f.name for f in fields(cls)}
        cfg = cls(**{k: v for k, v in data.items() if k in names})
        cfg.__dict__.update(_chosen=frozenset(), _known=asdict(cfg))  # a deep copy: shows a list changed in place
        return cfg

    @staticmethod
    def _trusted(data: dict) -> dict:
        """The guard: a security setting changed outside Vaelon is put back to its last trusted value and reported."""
        if Config.path().exists():
            sealed = _guard_read()
            if sealed is None:
                guard_seal(data)  # first time: what is there now is the baseline
            else:
                # a field added to GUARDED later is not in an older seal: trust what is there now ONCE (it was not
                # guarded before) - comparing it with "missing" would wipe the owner's mail settings on the update
                new = [k for k in GUARDED if k not in sealed]
                if new:
                    sealed = {**sealed, **{k: data.get(k) for k in new}}
                    guard_seal(sealed)
                changed = [k for k in GUARDED if data.get(k) != sealed.get(k)]
                for k in changed:
                    if sealed.get(k) is None:
                        data.pop(k, None)  # back to the default
                    else:
                        data[k] = sealed[k]
                ALERTS[:] = changed
        return data

    @classmethod
    def _write_down(cls, use_for: str) -> str:
        """Keep the decided `use_for` in the file, everything else exactly as it is there NOW, and return the value that
        counts: one saved while the data was looked at wins. Not `save`: that would seal guarded settings somebody
        changed outside Vaelon, and the owner would never see the warning."""
        from . import usefor

        if not cls.path().exists():
            return use_for  # a new installation: looking writes nothing
        try:
            with changing(wait=1.0):  # a start must not hang on it
                raw = cls._file()
                if raw.get("use_for") in usefor.USES:
                    return raw["use_for"]
                if raw:
                    cls._put({**raw, "use_for": use_for})
        except OSError:
            pass  # decided again at the next start
        return use_for

    @classmethod
    def _put(cls, data: dict) -> None:
        from .security import vault

        vault.atomic_write(cls.path(), json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))

    def save(self) -> None:
        """Write the settings. An object that came from `load` writes only what was changed on it; the rest stays as
        another part of Vaelon may have saved it meanwhile. No file (deleted to start again): everything is written."""
        HOME.mkdir(parents=True, exist_ok=True)
        with changing():
            chosen = self.__dict__["_chosen"]
            mine = asdict(self)
            data = dict(mine)
            known = self.__dict__.get("_known")
            if known is not None and self.path().exists():
                now = self._tidy(self._file())
                for k in GUARDED:  # never from the file, anything can write that: only from Vaelon's own seal
                    now.pop(k, None)
                now.update({k: v for k, v in (_guard_read() or {}).items() if k in GUARDED and v is not None})
                kept = {k for k in data if k not in chosen and data[k] == known[k]}
                for group in TOGETHER:
                    if not kept.issuperset(group):
                        kept -= set(group)
                data.update({k: now[k] for k in kept if k in now})
            self._put(data)
            if guard_seal(data):  # Vaelon's own change: the new trusted values (not sealed: the next save tries again)
                # something another thread chose since `mine` was taken still counts as not saved
                self.__dict__.update(_chosen=self.__dict__["_chosen"] - chosen, _known=mine)


def env(name: str) -> str:
    """A secret: environment variable first, then the encrypted vault (`vaelon key set NAME`). Never config.json."""
    val = os.environ.get(name, "")
    if val or not name:
        return val
    try:
        from .security import vault

        sealed = vault.read_secret("key_" + name)
        if sealed:
            return sealed.decode()
    except Exception:
        return ""
    if name.startswith("VAELON_"):  # a key stored under its pre-release name still works
        return env(LEGACY_NAME.upper() + name[len("VAELON"):])
    return ""
