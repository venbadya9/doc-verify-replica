"""Settings. Demo mode needs nothing; Azure mode switches on when the keys in .env are set."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv is optional
    pass

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
APPS = DATA / "applications"
RULES_FILE = ROOT / "knowledge" / "service_rules.md"
AUDIT_DB = DATA / "audit.db"

DOCINTEL_ENDPOINT = os.getenv("AZURE_DOCINTEL_ENDPOINT", "").strip()
DOCINTEL_KEY = os.getenv("AZURE_DOCINTEL_KEY", "").strip()
OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY", "").strip()
OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21").strip()
CHAT_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "").strip()
EMBED_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBED_DEPLOYMENT", "").strip()

DEFAULT_THRESHOLD = float(os.getenv("AUTO_APPROVE_THRESHOLD", "0.92"))


def azure_ready() -> bool:
    return bool(DOCINTEL_ENDPOINT and DOCINTEL_KEY and OPENAI_ENDPOINT and OPENAI_KEY and CHAT_DEPLOYMENT)


def mode() -> str:
    """'azure' when every Azure setting is present, otherwise 'demo'."""
    forced = os.getenv("REPLICA_MODE", "").strip().lower()
    if forced in ("demo", "azure"):
        return forced if (forced == "demo" or azure_ready()) else "demo"
    return "azure" if azure_ready() else "demo"


def ensure_samples() -> None:
    """Generate the fictional sample applications if they are not on disk yet (e.g. a fresh clone or cloud deploy).

    Several sessions can start at once on a fresh deploy, so generation runs under a file lock and the
    generator writes to a temporary folder that is renamed into place only when complete.
    """
    if (APPS / ".complete").exists():
        return
    import fcntl
    import runpy
    DATA.mkdir(exist_ok=True)
    with open(DATA / ".samples.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (APPS / ".complete").exists():
            runpy.run_path(str(ROOT / "scripts" / "generate_samples.py"), run_name="__main__")
